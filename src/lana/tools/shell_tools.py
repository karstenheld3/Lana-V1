"""Shell tool executors: run_command (pwsh, Blocking/WaitMsBeforeAsync) and command_status (IS-09)."""
import os, subprocess, threading, time, uuid
from dataclasses import dataclass, field
from lana.tools import ToolContext, ToolError

DEFAULT_BLOCKING_TIMEOUT_SECONDS = 600
MAX_STATUS_WAIT_SECONDS = 60  # FR-16 BL-03: the bound the command_status description promises
TERMINATE_WAIT_SECONDS = 3

# LANAAUDIT RV-008: a Windows Job Object ends the whole tree, including grandchildren whose parent already exited
if os.name == "nt":
  import ctypes, ctypes.wintypes
  kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
  JOB_OBJECT_EXTENDED_LIMIT_INFORMATION_CLASS = 9
  JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE = 0x2000

  class IO_COUNTERS(ctypes.Structure):
    _fields_ = [("ReadOperationCount", ctypes.c_ulonglong), ("WriteOperationCount", ctypes.c_ulonglong),
                ("OtherOperationCount", ctypes.c_ulonglong), ("ReadTransferCount", ctypes.c_ulonglong),
                ("WriteTransferCount", ctypes.c_ulonglong), ("OtherTransferCount", ctypes.c_ulonglong)]

  class JOBOBJECT_BASIC_LIMIT_INFORMATION(ctypes.Structure):
    _fields_ = [("PerProcessUserTimeLimit", ctypes.c_longlong), ("PerJobUserTimeLimit", ctypes.c_longlong),
                ("LimitFlags", ctypes.c_uint32), ("MinimumWorkingSetSize", ctypes.c_size_t),
                ("MaximumWorkingSetSize", ctypes.c_size_t), ("ActiveProcessLimit", ctypes.c_uint32),
                ("Affinity", ctypes.c_size_t), ("PriorityClass", ctypes.c_uint32), ("SchedulingClass", ctypes.c_uint32)]

  class JOBOBJECT_EXTENDED_LIMIT_INFORMATION(ctypes.Structure):
    _fields_ = [("BasicLimitInformation", JOBOBJECT_BASIC_LIMIT_INFORMATION), ("IoInfo", IO_COUNTERS),
                ("ProcessMemoryLimit", ctypes.c_size_t), ("JobMemoryLimit", ctypes.c_size_t),
                ("PeakProcessMemoryUsed", ctypes.c_size_t), ("PeakJobMemoryUsed", ctypes.c_size_t)]


@dataclass
class BackgroundProcess:
  command_id: str
  command_line: str
  popen: subprocess.Popen
  output_lines: list[str] = field(default_factory=list)
  done: bool = False
  exit_code: int | None = None
  job_handle: int | None = None  # LANAAUDIT RV-008: Windows job that owns the whole process tree

  def output_text(self) -> str:
    return "\n".join(self.output_lines)


def drain_output(process: BackgroundProcess) -> None:
  for line in process.popen.stdout: process.output_lines.append(line.rstrip("\r\n"))
  process.popen.wait()
  process.exit_code = process.popen.returncode
  process.done = True


def create_kill_on_close_job() -> int | None:
  if os.name != "nt": return None
  job = kernel32.CreateJobObjectW(None, None)
  if not job: return None
  info = JOBOBJECT_EXTENDED_LIMIT_INFORMATION()
  info.BasicLimitInformation.LimitFlags = JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE
  if kernel32.SetInformationJobObject(job, JOB_OBJECT_EXTENDED_LIMIT_INFORMATION_CLASS, ctypes.byref(info), ctypes.sizeof(info)): return job
  kernel32.CloseHandle(job)
  return None


def start_process(command_line: str, cwd: str) -> tuple[subprocess.Popen, int | None]:
  environment = dict(os.environ, PAGER="cat")  # commands run with PAGER=cat (run_command description)
  job = create_kill_on_close_job()  # LANAAUDIT RV-008: exists before the child can start anything
  popen = subprocess.Popen(["pwsh", "-NoProfile", "-Command", command_line], cwd=cwd, env=environment, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, encoding="utf-8", errors="replace")
  if job and not kernel32.AssignProcessToJobObject(job, int(popen._handle)):  # immediate: existing children are never adopted
    kernel32.CloseHandle(job)
    job = None
  return popen, job


def execute_run_command(args: dict, context: ToolContext) -> str:
  command_line = args["CommandLine"]
  cwd = args.get("Cwd") or str(context.workspace)
  try:
    popen, job = start_process(command_line, cwd)
  except FileNotFoundError:
    raise ToolError("Cannot start 'pwsh' - PowerShell 7 is required on PATH.") from None
  except OSError as error:
    raise ToolError(f"Cannot run command: {error}") from None
  process = BackgroundProcess(command_id=f"cmd_{uuid.uuid4().hex[:8]}", command_line=command_line, popen=popen, job_handle=job)
  reader = threading.Thread(target=drain_output, args=(process,), daemon=True)
  reader.start()
  context.foreground_process = process  # FR-16 BL-02: cancellation/exit can terminate the live foreground child
  try:
    if args.get("Blocking", False):
      reader.join(timeout=DEFAULT_BLOCKING_TIMEOUT_SECONDS)
      if not process.done:
        context.background_processes[process.command_id] = process
        return f"Command still running after {DEFAULT_BLOCKING_TIMEOUT_SECONDS} s - moved to background with ID {process.command_id}. Check it with command_status."
      return f"Exit code {process.exit_code}\nOutput:\n{process.output_text()}"
    wait_ms = args.get("WaitMsBeforeAsync", 0)
    if wait_ms > 0: reader.join(timeout=wait_ms / 1000)
    if process.done: return f"Exit code {process.exit_code}\nOutput:\n{process.output_text()}"
  finally:
    context.foreground_process = None
  context.background_processes[process.command_id] = process
  preview = process.output_text()
  suffix = f"\nOutput so far:\n{preview}" if preview else ""
  return f"Command running in background with ID {process.command_id}. Check it with command_status.{suffix}"


def execute_command_status(args: dict, context: ToolContext) -> str:
  command_id = args["CommandId"]
  process = context.background_processes.get(command_id)
  if process is None: raise ToolError(f"Unknown command ID '{command_id}'. Known background IDs: {', '.join(context.background_processes) or '(none)'}")
  wait_requested = args.get("WaitDurationSeconds", 0)
  wait_seconds = min(wait_requested, MAX_STATUS_WAIT_SECONDS)  # FR-16 BL-03: clamp to the promised bound
  deadline = time.monotonic() + wait_seconds
  while not process.done and time.monotonic() < deadline: time.sleep(0.05)
  status = "done" if process.done else "running"
  output = process.output_text()
  max_chars = args["OutputCharacterCount"]
  if len(output) > max_chars: output = output[-max_chars:]
  exit_line = f"\nExit code {process.exit_code}" if process.done else ""
  clamp_note = f"\nNOTE: WaitDurationSeconds {wait_requested} clamped to {MAX_STATUS_WAIT_SECONDS} s (tool contract maximum)." if wait_requested > MAX_STATUS_WAIT_SECONDS else ""
  return f"Status: {status}{exit_line}{clamp_note}\nOutput:\n{output}"


# FR-16 BL-02/BL-06: terminate live tool child processes (foreground always; background on exit/EOF).
# Returns (terminated labels, survivor labels) - the caller reports them in one line each.
def terminate_tool_processes(context, include_background: bool = True) -> tuple[list[str], list[str]]:
  candidates: list[BackgroundProcess] = []
  foreground = getattr(context, "foreground_process", None)
  if foreground is not None: candidates.append(foreground)
  if include_background: candidates.extend(context.background_processes.values())
  terminated, survivors = [], []
  for process in candidates:
    finished = process.popen.poll() is not None
    if finished and process.job_handle is None: continue  # already finished, nothing to end
    label = f"{process.command_id} ({process.command_line[:60]})"
    try:
      if process.job_handle is not None:  # LANAAUDIT RV-008: whole tree, including orphaned grandchildren
        kernel32.TerminateJobObject(process.job_handle, 1)
        kernel32.CloseHandle(process.job_handle)  # kill-on-close ends anything TerminateJobObject missed
        process.job_handle = None
      elif os.name == "nt" and getattr(process.popen, "pid", None) is not None:  # no job: taskkill still ends a live tree
        subprocess.run(["taskkill", "/PID", str(process.popen.pid), "/T", "/F"], capture_output=True)
      else:
        process.popen.terminate()
      process.popen.wait(timeout=TERMINATE_WAIT_SECONDS)
      terminated.append(label)
    except Exception:
      survivors.append(label)
  context.foreground_process = None
  return terminated, survivors
