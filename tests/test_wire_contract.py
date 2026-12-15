"""LANAAUDIT RV-001/RV-011: every provider request carries exactly one tool result per tool call id.

Provider rules asserted here:
- Anthropic Messages API: every `tool_use` block needs a `tool_result` block with the same id in the next user message.
- OpenAI-compatible chat (OpenAI, Z.AI): every `tool_calls[].id` needs a `role: tool` message with the same `tool_call_id`.
"""
from tests.conftest import collect_events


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
