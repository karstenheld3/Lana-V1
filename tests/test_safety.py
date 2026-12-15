"""TK-012: safety classifier (IP01 TC-26..31, IG-03)."""
import json
from pathlib import Path
import pytest
from lana.config import LanaConfig, create_default_config
from lana.safety import DEFAULT_COMMAND_DENYLIST, classify, first_token, is_wrapper_invocation, matches_denylist, protected_path_verdict, split_command_segments, write_needs_approval
from tests.conftest import collect_events

DENYLIST = ["rm", "del", "rmdir", "erase", "ri", "Remove-Item", "Move-Item", "format", "kill", "pkill", "Stop-Process", "shutdown", "git push --force"]


# TC-26: first-token denylist match -> ASK in auto even with SafeToAutoRun (IG-03)
def test_tc26_first_token_match_auto():
  assert classify("Remove-Item x", "auto", DENYLIST, safe_to_auto_run=True).action == "ASK"
  assert classify("remove-item x", "turbo", DENYLIST).action == "ASK"  # case-insensitive
  assert classify("C:\\tools\\rm.exe -rf y", "turbo", DENYLIST).action == "ASK"  # path + extension stripped


# TC-27: wrapper invocation -> ASK in auto and turbo (IG-03)
def test_tc27_wrapper_ask():
  wrapped = 'pwsh -Command "Remove-Item x"'
  assert classify(wrapped, "auto", DENYLIST, safe_to_auto_run=True).action == "ASK"
  assert classify(wrapped, "turbo", DENYLIST).action == "ASK"
  assert classify('cmd /c "del x"', "turbo", DENYLIST).action == "ASK"
  assert classify("bash -c 'rm -rf /'", "turbo", DENYLIST).action == "ASK"
  innocent_wrapped = 'pwsh -Command "echo hi"'
  assert classify(innocent_wrapped, "turbo", DENYLIST).action == "ASK"  # inner commands never parsed


# TC-28: multi-token entry prefix-matches the command line
def test_tc28_multi_token_prefix():
  assert classify("git push --force-with-lease", "turbo", DENYLIST).action == "ASK"
  assert classify("git push --force origin main", "auto", DENYLIST, safe_to_auto_run=True).action == "ASK"
  assert classify("git push origin main", "turbo", DENYLIST).action == "RUN"  # plain push not matched


# TC-29: safe command in auto with SafeToAutoRun -> RUN
def test_tc29_auto_safe_runs():
  assert classify("echo hi", "auto", DENYLIST, safe_to_auto_run=True).action == "RUN"
  assert classify("echo hi", "auto", DENYLIST, safe_to_auto_run=False).action == "ASK"


# TC-30: manual policy -> ASK for everything
def test_tc30_manual_always_asks():
  for command in ("echo hi", "git status", "Remove-Item x", "pwsh -Command 'echo y'"):
    assert classify(command, "manual", DENYLIST, safe_to_auto_run=True).action == "ASK"


def test_turbo_runs_unmatched():
  assert classify("python script.py", "turbo", DENYLIST).action == "RUN"


def test_first_token_normalization():
  assert first_token('"C:\\Program Files\\Git\\git.exe" status') == "git"
  assert first_token("  Remove-Item  x ") == "remove-item"
  assert first_token("") == ""


def test_wrapper_detection_negative():
  assert not is_wrapper_invocation("pwsh --version")  # no execution flag
  assert not is_wrapper_invocation("echo pwsh -Command x")  # wrapper not first token


# TC-44: wrapper detection edge cases (EC-33, FR-12)
def test_tc44_wrapper_detection_edge_cases():
  # Case variants
  assert is_wrapper_invocation('pwsh -Command "echo hi"')
  assert is_wrapper_invocation('pwsh -command "echo hi"')
  assert is_wrapper_invocation('pwsh -COMMAND "echo hi"')
  assert is_wrapper_invocation('powershell -Command "echo hi"')
  # No space after flag: flag immediately before quote
  assert is_wrapper_invocation('pwsh -c"echo hi"')
  assert is_wrapper_invocation("pwsh -c'echo hi'")
  assert is_wrapper_invocation('pwsh -Command"echo hi"')
  # Flag at end of line with no trailing content
  assert is_wrapper_invocation("pwsh -Command")
  assert is_wrapper_invocation("pwsh -c")
  assert is_wrapper_invocation("cmd /c")
  # cmd /c with no space variant
  assert is_wrapper_invocation('cmd /c"del x"')
  # Negative: -copy is not -c
  assert not is_wrapper_invocation("pwsh -copy file.txt")
  # Negative: --version is not an execution flag
  assert not is_wrapper_invocation("pwsh --version")


def test_denylist_single_token_not_prefix():
  assert not matches_denylist("rmdir2 x", ["rmdir"])  # exact token match, not prefix
  assert matches_denylist("ri x", ["ri"])  # pwsh Remove-Item alias


# TC-31: out-of-workspace write -> approval required
def test_tc31_out_of_workspace_write(tmp_path):
  workspace = tmp_path / "ws"
  workspace.mkdir()
  assert write_needs_approval(workspace / "inside.txt", workspace) is False
  assert write_needs_approval(workspace / "sub" / "deep.txt", workspace) is False
  assert write_needs_approval(tmp_path / "outside.txt", workspace) is True
  assert write_needs_approval(Path("C:/Windows/evil.txt"), workspace) is True


# TC-55: classify with empty command line
def test_tc55_classify_empty_command():
  assert classify("", "turbo", DENYLIST).action == "RUN"  # no denylist match, turbo runs
  assert classify("", "manual", DENYLIST).action == "ASK"
  assert classify("   ", "turbo", DENYLIST).action == "RUN"  # whitespace only


# TC-56: classify with unknown policy defaults to ASK
def test_tc56_classify_unknown_policy():
  assert classify("echo hi", "unknown_policy", DENYLIST, safe_to_auto_run=True).action == "ASK"
  assert classify("echo hi", "nonexistent", DENYLIST).action == "ASK"


# LANAAUDIT RV-002: the INFO test set (LANAAUDIT-SAFEGATE-IN01 section 8) - a denylisted command in any segment asks in every policy
SEGMENT_CASES = [
  ("echo hi", "RUN", "RUN"),
  ("git status", "RUN", "RUN"),
  ("python script.py", "RUN", "RUN"),
  ("rm -rf build", "ASK", "ASK"),
  ("Remove-Item x", "ASK", "ASK"),
  ("git push --force origin main", "ASK", "ASK"),
  ("git push origin main", "RUN", "RUN"),
  ("git status && rm -rf build", "ASK", "ASK"),
  ("cd src; Remove-Item -Recurse x", "ASK", "ASK"),
  ("npm test || rm -rf dist", "ASK", "ASK"),
  ("Get-ChildItem | Remove-Item", "ASK", "ASK"),
  ("git status & rm -rf build", "ASK", "ASK"),
  ("echo hi\nrm -rf build", "ASK", "ASK"),
  ("echo hi && git status", "RUN", "RUN"),
  ("cd src && npm test", "RUN", "RUN"),
  ("echo hi; git status", "RUN", "RUN"),
  ("dir | findstr x", "RUN", "RUN"),
  ('echo "a; rm x"', "RUN", "RUN"),
  ("echo 'a && rm x'", "RUN", "RUN"),
  ('Write-Host "done; rm -rf x"', "RUN", "RUN"),
  ('echo "unterminated', "ASK", "ASK"),
  ("git status &&", "ASK", "ASK"),
  ('pwsh -Command "Remove-Item x"', "ASK", "ASK"),
  ('pwsh -Command "echo hi"', "ASK", "ASK"),
  ('cmd /c "del x"', "ASK", "ASK"),
  ("bash -c 'rm -rf /'", "ASK", "ASK"),
  ("echo $(rm -rf x)", "ASK", "ASK"),
  ('Invoke-Expression "rm -rf x"', "ASK", "ASK"),
  ('iex "Remove-Item x"', "ASK", "ASK"),
  ("Start-Process rm -ArgumentList '-rf','x'", "ASK", "ASK"),
  ("& { rm -rf x }", "ASK", "ASK"),
  (". { Remove-Item x }", "ASK", "ASK"),
  ("if (1) { rm -rf x }", "ASK", "ASK"),
  ("X=1 rm -rf x", "ASK", "ASK"),
  ("pwsh --% rm -rf x", "ASK", "ASK"),
  ("pwsh -EncodedCommand cgBtACAALQByAGYA", "ASK", "ASK"),
  ("echo hi &", "RUN", "RUN"),
  ("2>&1 echo hi", "RUN", "RUN"),
  ("echo hi ^& rm -rf x", "ASK", "ASK"),
]


@pytest.mark.parametrize("command_line, auto_action, turbo_action", SEGMENT_CASES)
def test_segment_denylist_checks_every_segment(command_line, auto_action, turbo_action):
  assert classify(command_line, "auto", DENYLIST, safe_to_auto_run=True).action == auto_action
  assert classify(command_line, "turbo", DENYLIST).action == turbo_action


# LANAAUDIT RV-002: quoted separators stay inside one segment
def test_split_command_segments_keeps_quoted_separators():
  assert split_command_segments('echo "a; rm x"') == ['echo "a; rm x"']
  assert split_command_segments("echo 'a && rm x'") == ["echo 'a && rm x'"]


# LANAAUDIT RV-002: an open quote or a trailing hard separator is unparseable
def test_split_command_segments_unparseable_returns_empty():
  assert split_command_segments('echo "unterminated') == []
  assert split_command_segments("git status &&") == []
  assert split_command_segments("git status ||") == []


# LANAAUDIT RV-002: redirection is not a separator; a trailing & or ; is valid
def test_split_command_segments_redirection_and_trailing_operator():
  assert split_command_segments("2>&1 echo hi") == ["2>&1 echo hi"]
  assert split_command_segments("echo hi &") == ["echo hi"]
  assert split_command_segments("echo hi;") == ["echo hi"]
  assert split_command_segments("") == []


# LANAAUDIT NEW-01: the constant equals the shipped denylist
def test_default_command_denylist_is_the_shipped_list():
  assert DEFAULT_COMMAND_DENYLIST == DENYLIST


# LANAAUDIT NEW-01: a fresh zero-setup config carries the shipped denylist
def test_lana_config_default_denylist_is_a_copy():
  config = LanaConfig(roles={"generator": {"model_id": "glm-5.2", "effort": "high"}})
  assert config.command_denylist == DEFAULT_COMMAND_DENYLIST
  assert config.command_denylist is not DEFAULT_COMMAND_DENYLIST


def test_create_default_config_writes_the_denylist(tmp_path):
  target = tmp_path / "agent-config.json"
  create_default_config(target)
  written = json.loads(target.read_text(encoding="utf-8"))
  assert written["command_denylist"] == DEFAULT_COMMAND_DENYLIST


# LANAAUDIT RV-004: the key file is denied, config and agent folder paths ask for a write
def test_protected_path_verdict(tmp_path):
  config_dir = tmp_path / ".agent-data" / "config"
  agent_folder = tmp_path / ".agent"
  config_dir.mkdir(parents=True)
  agent_folder.mkdir()
  key_file = config_dir / ".api-keys.txt"
  key_file.write_text("OPENAI_API_KEY=sk-test\n", encoding="utf-8")
  assert protected_path_verdict(key_file, config_dir, agent_folder) == "deny_read"
  assert protected_path_verdict(config_dir / ".." / "config" / ".api-keys.txt", config_dir, agent_folder) == "deny_read"
  assert protected_path_verdict(config_dir / ".API-KEYS.TXT", config_dir, agent_folder) == "deny_read"
  assert protected_path_verdict(config_dir / "agent-config.json", config_dir, agent_folder) == "ask_write"
  assert protected_path_verdict(agent_folder / "rules" / "main.md", config_dir, agent_folder) == "ask_write"
  assert protected_path_verdict(tmp_path / "notes.md", config_dir, agent_folder) == "none"


# LANAAUDIT RV-004: read_file of the key file is blocked before dispatch
def test_read_file_of_key_file_is_blocked(agent_factory, tmp_path):
  key_file = tmp_path / "ws" / ".agent-data" / "config" / ".api-keys.txt"
  turns = [
    {"text": "Reading.", "tool_calls": [{"name": "read_file", "args": {"file_path": str(key_file)}}], "usage": {"input": 200, "output": 10}},
    {"text": "Done.", "usage": {"input": 300, "output": 10}},
  ]
  agent = agent_factory(turns)
  events = collect_events(agent, "read the key file")
  finished = [event for event in events if event.type == "tool_call_finished"]
  assert finished[0].status == "error"
  assert finished[0].result == "Access to the API key file is blocked (protected path)."


# LANAAUDIT RV-004: editing Lana's own config asks in every policy
def test_edit_of_config_asks_in_turbo(agent_factory, tmp_path):
  config_file = tmp_path / "ws" / ".agent-data" / "config" / "agent-config.json"
  turns = [
    {"text": "Editing.", "tool_calls": [{"name": "edit", "args": {"file_path": str(config_file), "old_string": "a", "new_string": "b"}}], "usage": {"input": 200, "output": 10}},
    {"text": "Done.", "usage": {"input": 300, "output": 10}},
  ]
  asked = []

  def fake_approval(action, detail):
    asked.append((action, detail))
    return False

  agent = agent_factory(turns, lana_overrides={"execution_policy": "turbo"}, approve_callback=fake_approval)
  events = collect_events(agent, "edit the config")
  approvals = [event for event in events if event.type == "approval_required"]
  assert len(approvals) == 1 and approvals[0].action == "write_protected_path"
  assert asked == [("write_protected_path", str(config_file))]
