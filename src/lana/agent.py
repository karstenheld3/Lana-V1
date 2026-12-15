"""Agent turn loop: slash expansion, sequential tool dispatch through safety, limits, cancellation (LANAAGNT-FR-04/05, IS-13).

The loop is a pure async generator over AgentEvents - frontends only consume events (DD-06).
Every event is appended to the session JSONL at occurrence, user events before the turn starts (IG-02).
Per-turn variability (date, cwd) lives in the user message metadata block, never in the system prompt (IG-01).
"""
import asyncio, datetime, difflib, inspect, time
from typing import AsyncIterator, Callable, Optional
from lana.compaction import fits_window
from lana.config import AppConfig
from lana.debuglog import args_summary, dlog
from lana.events import ApprovalRequired, ErrorEvent, TextDelta, ThinkingDelta, ToolCallFinished, ToolCallRequested, TurnFinished, TurnStarted, UserMessage
from lana.loader import PromptSystem
from lana.models import Message, ToolCall
from lana.providers import get_adapter
from lana.safety import classify, matches_denylist, protected_path_verdict, write_needs_approval
from lana.session import SessionStore
from lana.tools import ToolContext, ToolError, ToolRegistry

APPROVAL_DENIED_NON_INTERACTIVE = "approval denied (non-interactive session)"
APPROVAL_DENIED_BY_USER = "approval denied by user"
PROTECTED_READ_BLOCKED = "Access to the API key file is blocked (protected path)."
WRITE_TOOLS = ("edit", "multi_edit", "write_to_file")
FILE_READ_TOOLS = ("read_file",)  # LANAAUDIT RV-004: registry tools whose path argument names one file whose content is returned
CONTEXT_OVERFLOW_MARKERS = ("context_length_exceeded", "maximum context length", "prompt is too long", "too many tokens", "context window", "input length exceeds")


# Awaitable seam (LANAACPB-IP01 IS-06): async frontend callbacks are awaited, sync values pass through untouched
async def _maybe_await(value):
  return await value if inspect.isawaitable(value) else value


# Provider 400 "too long" detection (EC-20) - message-based, both providers covered
def is_context_overflow(error_text: str) -> bool:
  lowered = error_text.casefold()
  return any(marker in lowered for marker in CONTEXT_OVERFLOW_MARKERS)


class UnknownWorkflowError(Exception):
  def __init__(self, name: str, suggestions: list[str]):
    self.name, self.suggestions = name, suggestions
    hint = f" Closest matches: {', '.join('/' + item for item in suggestions)}" if suggestions else ""
    super().__init__(f"Unknown workflow '/{name}'.{hint}")


# Expand /name input into slash-command workflow wrapping (FR-05, OQ-22); returns (content, workflow_name)
def expand_slash_command(user_input: str, prompt_system: PromptSystem) -> tuple[str, Optional[str]]:
  stripped = user_input.strip()
  if not stripped.startswith("/"): return user_input, None
  name = stripped.split()[0][1:]
  workflow = prompt_system.find_workflow(name)
  if workflow is None:
    names = [item.name for item in prompt_system.workflows]
    prefixed = [candidate for candidate in names if candidate.startswith(name)]
    suggestions = (prefixed + [item for item in difflib.get_close_matches(name, names, n=3) if item not in prefixed])[:3]
    raise UnknownWorkflowError(name, suggestions)
  content = (f"{stripped}\n<workflows>\n@[/{workflow.name}] is a [Workflow]:\n<workflow>\n"
             f"Workflow /{workflow.name}:\n{workflow.content}\n</workflow>\n</workflows>")
  return content, workflow.name


class Agent:
  def __init__(self, app: AppConfig, prompt_system: PromptSystem, system_prompt: str, registry: ToolRegistry, tool_context: ToolContext, session: SessionStore,
               messages: Optional[list[Message]] = None, approve_callback: Optional[Callable] = None,
               continue_callback: Optional[Callable[[int], bool]] = None, cost_fn: Optional[Callable] = None, compactor: Optional[Callable] = None,
               tool_definitions: Optional[list[dict]] = None):
    self.app = app
    self.prompt_system = prompt_system
    self.system_prompt = system_prompt
    self.registry = registry
    self.tool_context = tool_context
    self.session = session
    self.messages: list[Message] = messages or []
    self.approve_callback = approve_callback    # (action, detail) -> bool | str; None = non-interactive auto-deny (FR-14); str "all" = approve-all
    self._approve_all = False                    # FR-12: set by "a" answer, persists for the entire session
    self.continue_callback = continue_callback  # (calls_done) -> bool; None = stop at limit (EC-11)
    self.cost_fn = cost_fn                      # (role_name, usage) -> float | None (FR-09; EC-24 -> None)
    self.compactor = compactor                  # post-turn compaction hook (FR-07, wired in Phase G)
    self.tool_definitions = tool_definitions    # recorded definitions override on resume (FR-08 full recall, IS-24)
    self.executor_dispatch = False              # ACP mode: sync tool executors run off-loop (LANAACPB-IP01 EC-22)
    self.stop_reason: Optional[str] = None      # None | "limit" | "cancelled" | "provider_error"
    self.current_turn_completed_calls = 0
    self.final_text = ""
    self._skip_pre_call_check = False            # EC-30: skip pre-call check when post-turn compaction just fired

  def emit(self, event):
    self.session.append(event)
    return event

  # Metadata block: per-turn variability lives HERE, not in the system prompt (IG-01)
  def build_user_message(self, content: str) -> Message:
    now = datetime.datetime.now().strftime("%Y-%m-%d %H:%M")
    metadata = f"<user_metadata>\ndate: {now}\ncwd: {self.tool_context.workspace}\n</user_metadata>"
    return Message(role="user", content=f"<user_request>\n{content}\n</user_request>\n\n{metadata}")

  # Approval gate (FR-12/13): returns (needs_approval, action, detail)
  def approval_needed(self, call: ToolCall, args: dict) -> tuple[bool, str, str]:
    if call.name == "run_command":
      decision = classify(args.get("CommandLine", ""), self.app.lana.execution_policy, self.app.lana.command_denylist, args.get("SafeToAutoRun", False))
      detail = f"{args.get('CommandLine', '')} (cwd: {args.get('Cwd') or self.tool_context.workspace})"
      return decision.action == "ASK", "run_command", detail
    if call.name in WRITE_TOOLS:
      target = args.get("file_path") or args.get("TargetFile") or ""
      if target and write_needs_approval(target, self.tool_context.workspace): return True, "write_outside_workspace", str(target)
      if target and protected_path_verdict(target, self.app.config_dir, self.app.agent_folder) == "ask_write": return True, "write_protected_path", str(target)
      return False, "", ""
    if call.name == "read_url_content": return True, "read_url_content", args.get("Url", "")
    return False, "", ""

  # LANAAUDIT RV-004: the key file is never readable through a file tool
  def protected_read_blocked(self, call: ToolCall, args: dict) -> Optional[str]:
    if call.name not in FILE_READ_TOOLS: return None
    target = args.get("file_path") or ""
    if not target: return None
    if protected_path_verdict(target, self.app.config_dir, self.app.agent_folder) != "deny_read": return None
    return PROTECTED_READ_BLOCKED

  # Resolve the approval gate; returns the ApprovalRequired event to yield (or None) and applies denial to the call (BG-0001)
  async def resolve_approval(self, call: ToolCall, args: dict) -> Optional[ApprovalRequired]:
    needs_approval, action, detail = self.approval_needed(call, args)
    if not needs_approval: return None
    # LANAAUDIT RV-002: approve-all never covers a denylisted command
    denylisted = call.name == "run_command" and matches_denylist(args.get("CommandLine", ""), self.app.lana.command_denylist)
    if self._approve_all and not denylisted:  # FR-12: approve-all active for the session - skip the interactive prompt
      dlog("tool", "approval", action=action, dur_ms=0, approved=True)
      return ApprovalRequired(action=action, detail=detail, approved=True)
    waited_at = time.perf_counter()
    if self.approve_callback:
      result = await _maybe_await(self.approve_callback(action, detail))
      if result == "all":  # FR-12 [y/n/a]: "a" approves current + all remaining in this session
        self._approve_all = True
        approved = True
      else:
        approved = bool(result)  # backward compat: ACP PermissionBroker returns bool
    else:
      approved = False
    dlog("tool", "approval", action=action, dur_ms=int((time.perf_counter() - waited_at) * 1000), approved=approved)
    if not approved:
      call.status = "error"
      call.result = APPROVAL_DENIED_BY_USER if self.approve_callback else APPROVAL_DENIED_NON_INTERACTIVE
    return ApprovalRequired(action=action, detail=detail, approved=approved)

  async def dispatch_call(self, call: ToolCall, args: dict) -> ToolCall:
    try:
      if self.executor_dispatch:  # ACP: blocking executors run in the default executor so the read loop stays responsive (EC-22)
        result = await asyncio.get_running_loop().run_in_executor(None, lambda: self.registry.dispatch(call.name, args, self.tool_context))
      else:
        result = self.registry.dispatch(call.name, args, self.tool_context)
      call.result = await _maybe_await(result)  # ask_user callback may hand back a coroutine (elicitation round-trip)
      call.status = "ok"
    except ToolError as error:
      call.status, call.result = "error", str(error)
    except Exception as error:  # executor crash must not kill the loop (EC-22 spirit)
      call.status, call.result = "error", f"Tool execution failed: {type(error).__name__}: {error}"
    return call

  async def run_prompt(self, user_input: str) -> AsyncIterator:
    """One user message -> Generator/tool loop until no tool calls, limit, cancellation, or provider error (FR-04)."""
    self.stop_reason = None
    self.current_turn_completed_calls = 0
    self.final_text = ""
    # _approve_all is session-scoped: once the user answers "a", it stays active for the entire session
    content, workflow_name = expand_slash_command(user_input, self.prompt_system)  # UnknownWorkflowError propagates (EC-05)
    user_message = self.build_user_message(content)
    yield self.emit(UserMessage(content=user_input, expanded_workflow=workflow_name, wire_content=user_message.content))  # RV-003: persist what the provider receives
    self.messages.append(user_message)
    role = self.app.roles["generator"]
    adapter = get_adapter(role, self.app)
    tool_definitions = self.tool_definitions or self.registry.definition_list()
    calls_this_prompt = 0
    first_iteration = True
    while True:
      # Pre-call context fit check (EC-30): compact before API call if projected + batch would exceed max_input
      # Skip on first iteration - no tool results yet, compaction can't help
      if self.compactor is not None and not first_iteration:
        if self._skip_pre_call_check:
          self._skip_pre_call_check = False
        else:
          batch_estimate = self.app.lana.max_tool_calls_per_prompt * self.app.lana.tool_result_max_chars // 4
          if not fits_window(self.messages, role.max_input, batch_estimate):
            async for event in self.maybe_compact(): yield event
      first_iteration = False
      yield self.emit(TurnStarted(role="generator"))
      dlog("llm", "request", role="generator", provider=role.provider, model=role.model_id, msgs=len(self.messages), tools=len(tool_definitions))
      turn_started_at = time.perf_counter()
      first_delta_logged = False
      text_parts, thinking_blocks, tool_calls, usage = [], [], [], None
      self._patch_orphaned_tool_results()  # RV-001: defensive invariant - no request leaves with an unpaired tool call
      try:
        async for delta in adapter.stream_turn(self.system_prompt, tool_definitions, self.messages, role):
          if not first_delta_logged and delta.kind in ("text", "thinking", "tool_call"):  # TTFT = first content delta (LANADEBG-FR-02)
            first_delta_logged = True
            dlog("llm", "first_token", dur_ms=int((time.perf_counter() - turn_started_at) * 1000))
          if delta.kind == "text": text_parts.append(delta.text); yield self.emit(TextDelta(text=delta.text))
          elif delta.kind == "thinking":
            if delta.thinking: thinking_blocks.append(delta.thinking)
            yield self.emit(ThinkingDelta(text=delta.text))
          elif delta.kind == "tool_call": tool_calls.append(delta.tool_call)
          elif delta.kind == "usage": usage = delta.usage
          elif delta.kind == "notice":
            dlog("llm", "retry", err=delta.text[:300])
            yield self.emit(ErrorEvent(message=f"WARNING: {delta.text}"))  # FR-16 UX-03: visible provider retries (DD-24)
      except Exception as error:
        self.stop_reason = "provider_error"
        dlog("llm", "error", dur_ms=int((time.perf_counter() - turn_started_at) * 1000), err=str(error)[:300])
        message = f"Provider error: {error}"
        if is_context_overflow(str(error)): message += " - the conversation exceeds the model's context window. Switch the generator to a larger-window model or start a new session; the request was not retried (EC-20)."
        yield self.emit(ErrorEvent(message=message))
        return
      assistant = Message(role="assistant", content="".join(text_parts), tool_calls=tool_calls, thinking=thinking_blocks, usage=usage)
      self.messages.append(assistant)
      self.final_text = assistant.content or self.final_text
      cost = self.cost_fn("generator", usage) if (self.cost_fn and usage) else None
      dlog("llm", "response", dur_ms=int((time.perf_counter() - turn_started_at) * 1000),
           in_tok=usage.input_tokens if usage else 0, cache_read=usage.cache_read_tokens if usage else 0,
           cache_write=usage.cache_write_tokens if usage else 0, out_tok=usage.output_tokens if usage else 0,
           cost_usd=cost, tool_calls=len(tool_calls))
      payloads = [{"provider": block.provider, "payload": block.payload} for block in thinking_blocks] or None  # FR-08 full recall
      finished = TurnFinished(role="generator", input_tokens=usage.input_tokens if usage else 0, output_tokens=usage.output_tokens if usage else 0,
                              cache_read_tokens=usage.cache_read_tokens if usage else 0, cache_write_tokens=usage.cache_write_tokens if usage else 0,
                              cost_usd=cost, thinking_payloads=payloads)
      if not tool_calls:
        yield self.emit(finished)
        async for event in self.maybe_compact():
          if event.type == "checkpoint_created": self._skip_pre_call_check = True
          yield event
        break
      for call in tool_calls:
        yield self.emit(ToolCallRequested(id=call.id, tool=call.name, args=self.safe_args(call), args_json=call.args_json))
        dlog("tool", "start", tool=call.name, args=args_summary(self.safe_args(call)))
        call_started_at = time.perf_counter()
        try:
          args = call.args()
        except ValueError as error:
          args, call.status, call.result = None, "error", f"Invalid tool arguments: {error}"
        if args is not None:
          blocked = self.protected_read_blocked(call, args)  # LANAAUDIT RV-004: no dispatch, no file access
          if blocked is not None:
            call.status, call.result = "error", blocked
          else:
            approval_event = await self.resolve_approval(call, args)
            if approval_event is not None: yield self.emit(approval_event)
            if call.status != "error": await self.dispatch_call(call, args)
        error_field = {"err": (call.result or "")[:300]} if call.status != "ok" else {}  # FR-03: error text on failed calls (IG-05: 300-char cap)
        dlog("tool", "end", tool=call.name, dur_ms=int((time.perf_counter() - call_started_at) * 1000), status=call.status, chars=len(call.result or ""), **error_field)
        self.messages.append(Message(role="tool", content=call.result or "", tool_call_id=call.id))
        self.current_turn_completed_calls += 1
        calls_this_prompt += 1
        yield self.emit(ToolCallFinished(id=call.id, status=call.status, result=call.result or "", result_chars=len(call.result or "")))
        if calls_this_prompt >= self.app.lana.max_tool_calls_per_prompt:
          if self.app.lana.auto_continue: calls_this_prompt = 0  # EC-11: auto_continue skips the pause
          elif self.continue_callback and await _maybe_await(self.continue_callback(calls_this_prompt)): calls_this_prompt = 0
          else:
            self.stop_reason = "limit"
            self._patch_orphaned_tool_results("Not executed: tool call limit reached.")  # RV-001: the rest of this batch never runs
            yield self.emit(finished)
            yield self.emit(ErrorEvent(message=f"tool call limit reached ({self.app.lana.max_tool_calls_per_prompt} calls) - continue by sending a new prompt or set auto_continue"))
            return
      yield self.emit(finished)
      async for event in self.maybe_compact():
        if event.type == "checkpoint_created": self._skip_pre_call_check = True
        yield event  # FR-07: checked after EACH turn, not only post-prompt

  # Post-turn compaction hook (FR-07); events emitted and persisted like all others
  async def maybe_compact(self):
    if self.compactor is None: return
    async for event in self.compactor(self):
      if event.type == "checkpoint_created": dlog("app", "compaction", truncated=event.truncated_messages, kept=event.kept_messages, checkpoint_chars=len(event.text))
      yield self.emit(event)

  @staticmethod
  def safe_args(call: ToolCall) -> dict:
    try:
      return call.args()
    except ValueError:
      return {}

  # Ctrl+C handling (EC-10): completed calls kept, synthetic note appended, prompt returns
  def note_cancellation(self):
    self.stop_reason = "cancelled"
    count = self.current_turn_completed_calls
    note = f"turn cancelled after {count} tool call" + ("s" if count != 1 else "")
    self.emit(ErrorEvent(message=note))
    self._patch_orphaned_tool_results()  # BG-0001: provider APIs require every tool_use to have a matching tool_result
    self.messages.append(Message(role="user", content=f"<cancellation_note>{note}</cancellation_note>"))
    return note

  # BG-0001: synthesize error tool_results for tool_use IDs that never got a result (cancellation mid-dispatch, limit exit)
  def _patch_orphaned_tool_results(self, content: str = "Tool execution cancelled."):
    for i in range(len(self.messages) - 1, -1, -1):
      msg = self.messages[i]
      if msg.role == "assistant" and msg.tool_calls:
        present = {self.messages[j].tool_call_id for j in range(i + 1, len(self.messages)) if self.messages[j].role == "tool"}
        for call in msg.tool_calls:
          if call.id not in present:
            self.messages.append(Message(role="tool", content=content, tool_call_id=call.id))
        break
