"""LANAAUDIT RV-001/RV-011: every provider request carries exactly one tool result per tool call id.

Provider rules asserted here:
- Anthropic Messages API: every `tool_use` block needs a `tool_result` block with the same id in the next user message.
- OpenAI-compatible chat (OpenAI, Z.AI): every `tool_calls[].id` needs a `role: tool` message with the same `tool_call_id`.
"""
import pytest
from lana.providers.anthropic_adapter import build_messages as anthropic_build
from lana.providers.openai_adapter import build_input_items as openai_build
from lana.providers.zai_adapter import build_messages as zai_build
from lana.session import resume
from tests.conftest import collect_events, collect_until


# Tool call ids that do not have exactly one tool message after their assistant message
def unpaired_tool_call_ids(messages) -> list[str]:
  retVal = []
  for index in range(len(messages)):
    message = messages[index]
    if message.role != "assistant" or not message.tool_calls: continue
    counts = {}
    for later in messages[index + 1:]:
      if later.role != "tool": continue
      counts[later.tool_call_id] = counts.get(later.tool_call_id, 0) + 1
    for call in message.tool_calls:
      if counts.get(call.id, 0) != 1: retVal.append(call.id)
  return retVal


# RV-001: the limit exit pairs the calls it did not execute
def test_limit_exit_pairs_every_tool_call(agent_factory, tmp_path):
  target_dir = str(tmp_path / "ws")
  calls = [{"name": "list_dir", "args": {"DirectoryPath": target_dir}}] * 3
  turns = [{"text": "burst", "tool_calls": calls}, {"text": "never reached"}]
  agent = agent_factory(turns, lana_overrides={"max_tool_calls_per_prompt": 1})
  collect_events(agent, "go")
  assert agent.stop_reason == "limit"
  assert unpaired_tool_call_ids(agent.messages) == []


# RV-001: the next prompt of the same session sends a paired history
def test_second_prompt_after_limit_exit_is_paired(agent_factory, tmp_path):
  target_dir = str(tmp_path / "ws")
  calls = [{"name": "list_dir", "args": {"DirectoryPath": target_dir}}] * 3
  turns = [{"text": "burst", "tool_calls": calls}, {"text": "second reply"}]
  agent = agent_factory(turns, lana_overrides={"max_tool_calls_per_prompt": 1})
  collect_events(agent, "go")
  assert agent.stop_reason == "limit"
  collect_events(agent, "again")
  assert agent.stop_reason is None and agent.final_text == "second reply"
  assert unpaired_tool_call_ids(agent.messages) == []


# --- P2-S2: provider payload builders -------------------------------------------------

# Anthropic: one tool_result per tool_use id, opening the next user message.
# Source: _INFO_ANTAPI-23_TOOL_USE.md (Anthropic_API_2026-11-11) section "Agentic Tool Loop" (lines 109-120) -
# the loop appends one user message holding a tool_result block for every tool_use block of the assistant turn.
def anthropic_pairs(payload):
  call_ids, result_ids = [], []
  for item in payload:
    for block in item["content"]:
      if block.get("type") == "tool_use": call_ids.append(block["id"])
      elif block.get("type") == "tool_result": result_ids.append(block["tool_use_id"])
  return call_ids, result_ids


# OpenAI Responses: function_call_output per function_call call_id.
# Source: _INFO_OAIAPI-12_TOOLS_OVERVIEW.md (OpenAI_API_2026-11-20) line 19 "Tool results must be provided back
# to model for response continuation". The exact Responses item shape is not documented in the snapshot
# (findings entry 1, LANAAUDIT-PR-0008), so this extractor asserts id pairing only.
def openai_pairs(payload):
  call_ids, result_ids = [], []
  for item in payload:
    if item.get("type") == "function_call": call_ids.append(item["call_id"])
    elif item.get("type") == "function_call_output": result_ids.append(item["call_id"])
  return call_ids, result_ids


# Z.AI chat: role tool message per tool_calls[].id.
# Source: none - _INFO_ZAIAPI-IN10_TOOL_STREAMING.md (ZAI_API_2026-11-11) documents tool_stream only
# (findings entry 2, LANAAUDIT-PR-0008), so this extractor asserts id pairing only.
def zai_pairs(payload):
  call_ids, result_ids = [], []
  for item in payload:
    if item.get("role") == "assistant":
      for call in item.get("tool_calls") or []: call_ids.append(call["id"])
    elif item.get("role") == "tool": result_ids.append(item["tool_call_id"])
  return call_ids, result_ids


def build_anthropic(messages): return anthropic_build(messages)
def build_openai(messages): return openai_build(messages)
def build_zai(messages): return zai_build("system prompt", messages)


BUILDERS = {"anthropic": (build_anthropic, anthropic_pairs), "openai": (build_openai, openai_pairs), "zai": (build_zai, zai_pairs)}


def limit_exit_agent(agent_factory, tmp_path):
  target_dir = str(tmp_path / "ws")
  calls = [{"name": "list_dir", "args": {"DirectoryPath": target_dir}}] * 3
  turns = [{"text": "burst", "tool_calls": calls}, {"text": "never reached"}]
  agent = agent_factory(turns, lana_overrides={"max_tool_calls_per_prompt": 1})
  collect_events(agent, "go")
  return agent


def cancellation_agent(agent_factory, tmp_path):
  target_dir = str(tmp_path / "ws")
  calls = [{"name": "list_dir", "args": {"DirectoryPath": target_dir}}] * 3
  turns = [{"text": "burst", "tool_calls": calls}, {"text": "never reached"}]
  agent = agent_factory(turns)
  seen = {"count": 0}

  def after_first_result(event):
    if event.type == "tool_call_finished": seen["count"] += 1
    return seen["count"] == 1

  collect_until(agent, "go", after_first_result)
  agent.note_cancellation()
  return agent


def history_messages(kind, agent_factory, tmp_path):
  if kind == "cancel": return cancellation_agent(agent_factory, tmp_path).messages
  agent = limit_exit_agent(agent_factory, tmp_path)
  if kind == "resume": return resume(agent.session.path).messages
  return agent.messages


@pytest.mark.parametrize("kind", ["limit", "cancel", "resume"])
@pytest.mark.parametrize("builder", ["anthropic", "openai", "zai"])
def test_every_builder_pairs_every_tool_call(agent_factory, tmp_path, kind, builder):
  messages = history_messages(kind, agent_factory, tmp_path)
  build, pairs = BUILDERS[builder]
  call_ids, result_ids = pairs(build(messages))
  assert call_ids, f"{kind} history must contain tool calls"
  assert sorted(call_ids) == sorted(result_ids)


# Anthropic rule with a source: the tool_result blocks open the next user message
def test_anthropic_tool_results_open_the_next_user_message(agent_factory, tmp_path):
  payload = anthropic_build(limit_exit_agent(agent_factory, tmp_path).messages)
  for index in range(len(payload)):
    item = payload[index]
    if item["role"] != "assistant": continue
    call_ids = [block["id"] for block in item["content"] if block.get("type") == "tool_use"]
    if not call_ids: continue
    assert index + 1 < len(payload), "an assistant tool_use turn must be followed by a user turn"
    next_item = payload[index + 1]
    assert next_item["role"] == "user"
    leading = next_item["content"][:len(call_ids)]
    assert all(block.get("type") == "tool_result" for block in leading), "tool_result blocks must open the user message"
    result_ids = [block["tool_use_id"] for block in next_item["content"] if block.get("type") == "tool_result"]
    assert sorted(result_ids) == sorted(call_ids)
