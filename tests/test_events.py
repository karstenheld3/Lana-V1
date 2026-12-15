"""TK-003: all 10 AgentEvent types serialize and deserialize (IS-02)."""
import pytest
from lana import events
from lana.events import from_jsonl
from tests.conftest import collect_events

ALL_EVENTS = [
  events.UserMessage(content="/prime", expanded_workflow="prime"),
  events.TurnStarted(role="generator"),
  events.TextDelta(text="Hello"),
  events.ThinkingDelta(text="considering..."),
  events.ToolCallRequested(id="tc_1", tool="read_file", args={"file_path": "x.md"}),
  events.ToolCallFinished(id="tc_1", status="ok", result="line 1", result_chars=6),
  events.ApprovalRequired(action="run_command", detail="git status (cwd: e:/tmp)", approved=True),
  events.CheckpointCreated(text="The following is a summary...", truncated_messages=42),
  events.TurnFinished(input_tokens=21050, output_tokens=412, cache_read_tokens=18200, cache_write_tokens=500, cost_usd=0.0164),
  events.ErrorEvent(message="provider unavailable"),
]


def test_all_10_types_round_trip():
  assert len({event.type for event in ALL_EVENTS}) == 10
  for event in ALL_EVENTS:
    line = event.to_jsonl()
    assert "\n" not in line
    restored = from_jsonl(line)
    assert restored == event


def test_checkpoint_created_carries_payload():
  line = events.CheckpointCreated(text="FULL CHECKPOINT BODY", truncated_messages=7).to_jsonl()
  assert "FULL CHECKPOINT BODY" in line
  assert from_jsonl(line).text == "FULL CHECKPOINT BODY"


def test_user_message_carries_expanded_workflow():
  restored = from_jsonl(events.UserMessage(content="/prime", expanded_workflow="prime").to_jsonl())
  assert restored.expanded_workflow == "prime"


def test_timestamp_format():
  event = events.TextDelta(text="x")
  assert len(event.ts) == 23 and event.ts[4] == "-" and event.ts[10] == " " and event.ts[13] == ":" and event.ts[19] == "."


# FR-08: cache_write_tokens field on TurnFinished (default 0 for backward compat)
def test_turn_finished_cache_write_tokens_round_trip():
  event = events.TurnFinished(input_tokens=100, output_tokens=20, cache_read_tokens=50, cache_write_tokens=500)
  restored = from_jsonl(event.to_jsonl())
  assert restored.cache_write_tokens == 500


def test_turn_finished_cache_write_tokens_default_zero():
  event = events.TurnFinished(input_tokens=100, output_tokens=20)
  assert event.cache_write_tokens == 0  # default on the model
  restored = from_jsonl(event.to_jsonl())
  assert restored.cache_write_tokens == 0  # default fills in on deserialization


# RV-003: the persisted user_message carries the exact content sent to the provider, content keeps the raw input
@pytest.mark.parametrize("prompt_text, workflow_name", [("hello there", None), ("/prime with extra args", "prime")])
def test_user_message_persists_wire_content(agent_factory, prompt_text, workflow_name):
  agent = agent_factory([{"text": "ok"}])
  collected = collect_events(agent, prompt_text)
  user_event = [event for event in collected if event.type == "user_message"][0]
  assert user_event.content == prompt_text  # raw input stays for display
  assert user_event.expanded_workflow == workflow_name
  assert user_event.wire_content == agent.messages[0].content  # what the provider receives
