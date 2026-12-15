"""TK-013: run_command and command_status executors (IS-09)."""
import ctypes, ctypes.wintypes, os, subprocess, time
import pytest
from lana.tools import ToolContext, ToolError
from lana.tools.shell_tools import execute_command_status, execute_run_command, terminate_tool_processes


@pytest.fixture
def context(tmp_path):
  return ToolContext(workspace=tmp_path)


def test_blocking_command_output_and_exit_code(context):
  result = execute_run_command({"CommandLine": "Write-Output hello", "Blocking": True}, context)
  assert "Exit code 0" in result and "hello" in result


def test_blocking_failure_exit_code(context):
  result = execute_run_command({"CommandLine": "exit 3", "Blocking": True}, context)
  assert "Exit code 3" in result


def test_cwd_respected(tmp_path, context):
  sub = tmp_path / "subdir"
  sub.mkdir()
  result = execute_run_command({"CommandLine": "(Get-Location).Path", "Blocking": True, "Cwd": str(sub)}, context)
  assert "subdir" in result


def test_background_and_command_status(context):
  result = execute_run_command({"CommandLine": "Start-Sleep -Milliseconds 500; Write-Output done-marker", "Blocking": False}, context)
  assert "background" in result and "cmd_" in result
  command_id = result.split("ID ")[1].split(".")[0].split()[0]
  status = execute_command_status({"CommandId": command_id, "OutputCharacterCount": 1000, "WaitDurationSeconds": 5}, context)
  assert "Status: done" in status and "done-marker" in status and "Exit code 0" in status


def test_wait_ms_before_async_fast_command(context):
  result = execute_run_command({"CommandLine": "Write-Output quick", "Blocking": False, "WaitMsBeforeAsync": 4000}, context)
  assert "Exit code 0" in result and "quick" in result  # finished within the wait window


def test_command_status_unknown_id(context):
  with pytest.raises(ToolError) as error: execute_command_status({"CommandId": "cmd_nope", "OutputCharacterCount": 100}, context)
  assert "cmd_nope" in str(error.value)


def test_command_status_output_character_count(context):
  execute_run_command({"CommandLine": "Write-Output ('X' * 500)", "Blocking": True}, context)  # blocking result not stored
  start = execute_run_command({"CommandLine": "Start-Sleep -Milliseconds 100; Write-Output ('Y' * 500)", "Blocking": False}, context)
  command_id = start.split("ID ")[1].split(".")[0].split()[0]
  status = execute_command_status({"CommandId": command_id, "OutputCharacterCount": 50, "WaitDurationSeconds": 5}, context)
  output_part = status.split("Output:\n", 1)[1]
  assert len(output_part) <= 50


# ------------------------------------------- process-tree termination (RV-008) --------------------------------------

WINDOWS_ONLY = pytest.mark.skipif(os.name != "nt", reason="Windows process trees")
GRANDCHILD = "$p = Start-Process pwsh -ArgumentList '-NoProfile','-Command','Start-Sleep 60' -PassThru; Write-Output $p.Id"
STILL_ACTIVE = 259
PROCESS_QUERY_LIMITED_INFORMATION = 0x1000
kernel32 = ctypes.WinDLL("kernel32", use_last_error=True) if os.name == "nt" else None


def process_alive(pid: int) -> bool:
  handle = kernel32.OpenProcess(PROCESS_QUERY_LIMITED_INFORMATION, False, pid)
  if not handle: return False
  try:
    code = ctypes.wintypes.DWORD()
    return bool(kernel32.GetExitCodeProcess(handle, ctypes.byref(code))) and code.value == STILL_ACTIVE
  finally:
    kernel32.CloseHandle(handle)


def wait_gone(pids: list[int], timeout: float = 10.0) -> bool:
  deadline = time.monotonic() + timeout
  while time.monotonic() < deadline:
    if not any(process_alive(pid) for pid in pids): return True
    time.sleep(0.1)
  return False


def kill_tree(pid: int) -> None:
  subprocess.run(["taskkill", "/PID", str(pid), "/T", "/F"], capture_output=True)


def wait_for_pid(process, timeout: float = 15.0) -> int:
  deadline = time.monotonic() + timeout
  while time.monotonic() < deadline:
    for line in process.output_text().splitlines():
      if line.strip().isdigit(): return int(line.strip())
    time.sleep(0.1)
  raise AssertionError(f"no grandchild PID in output: {process.output_text()!r}")


# RV-008: terminate_tool_processes ends the pwsh child and the process it started
@WINDOWS_ONLY
def test_terminate_ends_grandchild(context):
  execute_run_command({"CommandLine": f"{GRANDCHILD}; Start-Sleep 60", "Blocking": False, "WaitMsBeforeAsync": 5000}, context)
  process = next(iter(context.background_processes.values()))
  child_pid, grandchild_pid = process.popen.pid, wait_for_pid(process)
  try:
    terminated, survivors = terminate_tool_processes(context)
    assert len(terminated) == 1 and survivors == []  # reporting unchanged
    assert wait_gone([child_pid, grandchild_pid], 10), f"still alive, survivors={survivors}"
  finally:
    kill_tree(child_pid)
    kill_tree(grandchild_pid)


# RV-008: a grandchild whose parent already exited is still ended
@WINDOWS_ONLY
def test_terminate_ends_orphaned_grandchild(context):
  execute_run_command({"CommandLine": f"{GRANDCHILD}; Start-Sleep 2", "Blocking": False, "WaitMsBeforeAsync": 1000}, context)
  process = next(iter(context.background_processes.values()))
  grandchild_pid = wait_for_pid(process)
  try:
    process.popen.wait(timeout=10)  # the direct child exits, the grandchild is re-parented
    _, survivors = terminate_tool_processes(context)
    assert survivors == []
    assert wait_gone([grandchild_pid], 10), f"orphan survived, survivors={survivors}"
  finally:
    kill_tree(process.popen.pid)
    kill_tree(grandchild_pid)
