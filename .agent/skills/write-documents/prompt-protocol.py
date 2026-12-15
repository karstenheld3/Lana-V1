#!/usr/bin/env python3
"""Fixed start and end work of an implementation prompt in one call each.

Prints MODE/GUARD/DATA/RESULT lines. See PROMPTS_RULES.md PRMT-SC-03/07/08 and
PROMPTS_ROBUSTNESS_GUIDES.md Section 3.7.
"""

import argparse
import contextlib
import os
import re
import subprocess
import sys
import tempfile
import time
from pathlib import Path

DEFAULT_GIT_TIMEOUT_SECONDS = 60
LOCK_WAIT_SECONDS = 30
LOCK_STALE_SECONDS = 60


@contextlib.contextmanager
def file_lock(target_path):
  """Serialize read-modify-write of a file shared by parallel prompt sequences (PRMT-CL-02)."""
  target_path = Path(target_path)
  lock_path = target_path.parent / f".tmp_{target_path.name}.lock"
  deadline = time.monotonic() + LOCK_WAIT_SECONDS
  while True:
    try:
      handle = os.open(str(lock_path), os.O_CREAT | os.O_EXCL | os.O_WRONLY)
      os.close(handle)
      break
    except FileExistsError:
      try:
        if time.time() - lock_path.stat().st_mtime > LOCK_STALE_SECONDS:
          lock_path.unlink()
          continue
      except FileNotFoundError:
        continue
      if time.monotonic() > deadline:
        raise TimeoutError(f"lock busy: {lock_path}")
      time.sleep(0.1)
  try:
    yield
  finally:
    try:
      lock_path.unlink()
    except FileNotFoundError:
      pass


def log_guard(name, status, **values):
  """Emit a GUARD line with key=value pairs."""
  parts = [f"{k}={v}" for k, v in values.items()]
  print("GUARD: " + name + " " + status + (" " + " ".join(parts) if parts else ""))
  sys.stdout.flush()


def log_data(**pairs):
  """Emit DATA lines."""
  for key, value in pairs.items():
    print(f"DATA: {key}={value}")
  sys.stdout.flush()


def log_result(state):
  """Emit RESULT line."""
  print(f"RESULT: {state}")
  sys.stdout.flush()


def git_run(args, cwd, timeout=DEFAULT_GIT_TIMEOUT_SECONDS):
  """Run a git command with stdin closed; announce on stderr."""
  print(f"RUN: git {' '.join(args)}", file=sys.stderr)
  sys.stderr.flush()
  try:
    result = subprocess.run(
      ["git"] + args,
      cwd=str(cwd),
      stdin=subprocess.DEVNULL,
      stdout=subprocess.PIPE,
      stderr=subprocess.PIPE,
      text=True,
      encoding="utf-8",
      errors="replace",
      timeout=timeout
    )
    return result.returncode, result.stdout, result.stderr
  except subprocess.TimeoutExpired:
    return -1, "", "git timeout"


def find_strut_step(strut_path, step_id):
  """Return ('open'|'done'|'not_found', line_index)."""
  if not strut_path.exists():
    return "not_found", -1
  text = strut_path.read_text(encoding="utf-8")
  pattern = re.compile(rf"(\[[ xN]\])\s+{re.escape(step_id)}\b", re.MULTILINE)
  for index, line in enumerate(text.splitlines()):
    match = pattern.search(line)
    if match:
      box = match.group(1).lower()
      state = "done" if "x" in box else "open"
      return state, index
  return "not_found", -1


def read_findings_titles(working_folder):
  """Return list of unresolved findings titles from __CARD_*-Findings.md."""
  titles = []
  agentwork = Path(working_folder) / "_agentwork"
  if not agentwork.exists():
    return titles
  for path in agentwork.glob("__CARD_*-Findings.md"):
    text = path.read_text(encoding="utf-8")
    for match in re.finditer(r"^###\s+(\d+)\.\s+(.+)$", text, re.MULTILINE):
      title = match.group(2).strip()
      # Check if the next Resolution field is missing or references PROBLEMS.md
      block = text[match.end():]
      next_heading = re.search(r"^###\s+\d+\.\s+", block, re.MULTILINE)
      if next_heading:
        block = block[:next_heading.start()]
      resolution_match = re.search(r"\*\*Resolution\*\*:\s*(.+?)(?=\n\*\*|\n###|\Z)", block, re.DOTALL)
      resolution = resolution_match.group(1).strip() if resolution_match else ""
      if not resolution or "PROBLEMS.md" in resolution:
        titles.append(title)
  return titles


def read_never_again(working_folder):
  """Return list of 'Never again' lines from __CARD_*-Fails.md."""
  lines = []
  agentwork = Path(working_folder) / "_agentwork"
  if not agentwork.exists():
    return lines
  for path in agentwork.glob("__CARD_*-Fails.md"):
    text = path.read_text(encoding="utf-8")
    in_section = False
    for line in text.splitlines():
      if line.strip().startswith("## Never again"):
        in_section = True
        continue
      if in_section:
        if line.startswith("##"):
          break
        stripped = line.strip()
        if stripped and stripped.startswith(("-", "*")):
          lines.append(stripped.lstrip("-* ").strip())
  return lines


def changed_paths(repo):
  """Return list of changed paths from git status --porcelain."""
  code, stdout, stderr = git_run(["-C", str(repo), "--no-pager", "status", "--porcelain"], repo)
  if code != 0:
    return []
  paths = []
  for line in stdout.splitlines():
    if len(line) >= 3:
      paths.append(line[3:])
  return paths


def cmd_start(args):
  """Open a prompt step."""
  session = Path(args.session)
  working = Path(args.working)
  step = args.step
  strut_path = Path(args.strut) if args.strut else None
  prior = args.prior or []

  # session_anchor
  if not session.exists():
    log_guard("session_anchor", "FAIL", exists="false", path=str(session))
    return 1
  if not working.exists():
    log_guard("session_anchor", "FAIL", exists="false", path=str(working))
    return 1
  try:
    working.relative_to(session)
    log_guard("session_anchor", "OK", session=str(session), working=str(working))
  except ValueError:
    log_guard("session_anchor", "FAIL", reason="working_not_inside_session", session=str(session), working=str(working))
    return 1

  # step_open
  if strut_path:
    state, _ = find_strut_step(strut_path, step)
    if state == "done":
      log_guard("step_open", "FAIL", state="done", step=step)
      log_data(findings="", never_again="", repo_changes="")
      log_result("STOPPED")
      return 1
    elif state == "not_found":
      log_guard("step_open", "FAIL", state="not_found", step=step)
      return 1
    else:
      log_guard("step_open", "OK", state=state, step=step)
  else:
    log_guard("step_open", "OK", state="no_strut", step=step)

  # prior_artifacts
  missing = [p for p in prior if not (working / p).exists()]
  if missing:
    log_guard("prior_artifacts", "FAIL", missing=",".join(missing))
    return 1
  log_guard("prior_artifacts", "OK", count=len(prior))

  # collect_commit (first prompt of a -Sequential file commits the previous run wave)
  commit_paths_list = args.commit_paths or []
  if commit_paths_list:
    repo = Path(args.repo[0]) if args.repo else working
    message = args.message or f"prompts: collect run wave before {step}"
    outcome, names = commit_paths(repo, commit_paths_list, message)
    if outcome == "failed":
      log_guard("collect_commit", "FAIL", paths=",".join(commit_paths_list))
      return 1
    if outcome == "nothing_to_commit":
      log_guard("collect_commit", "OK", state="nothing_to_commit")
    else:
      log_guard("collect_commit", "OK", count=len(names))

  # DATA outputs
  findings = read_findings_titles(working)
  never_again = read_never_again(working)
  repo_changes = changed_paths(working)
  log_data(
    findings="; ".join(findings) if findings else "none",
    never_again="; ".join(never_again) if never_again else "none",
    repo_changes="; ".join(repo_changes) if repo_changes else "none"
  )
  log_result("OK")
  return 0


def mark_step_done(strut_path, step_id):
  """Mark the STRUT step line from [ ] to [x]; return True if already [x] or [N]."""
  if not strut_path or not strut_path.exists():
    return False
  text = strut_path.read_text(encoding="utf-8")
  lines = text.splitlines()
  done_pattern = re.compile(rf"(\[[xN]\])\s+{re.escape(step_id)}\b", re.MULTILINE)
  if done_pattern.search(text):
    return True
  open_pattern = re.compile(rf"^([^\[]*)(\[\s\])\s+{re.escape(step_id)}\b", re.MULTILINE)
  for i, line in enumerate(lines):
    match = open_pattern.search(line)
    if match:
      lines[i] = line.replace(match.group(2), "[x]", 1)
      strut_path.write_text("\n".join(lines) + ("\n" if text.endswith("\n") else ""), encoding="utf-8")
      return True
  return False


def append_progress(progress_path, text):
  """Append a done entry under ## Done; create section if absent; skip exact duplicate."""
  progress_path = Path(progress_path)
  entry = f"- {text}"
  if not progress_path.exists():
    progress_path.parent.mkdir(parents=True, exist_ok=True)
    progress_path.write_text(f"# Progress\n\n## Done\n\n{entry}\n", encoding="utf-8")
    return True
  content = progress_path.read_text(encoding="utf-8")
  if entry in content:
    return True
  if "## Done" not in content:
    content = content.rstrip("\n") + "\n\n## Done\n"
  content = content.rstrip("\n") + f"\n{entry}\n"
  progress_path.write_text(content, encoding="utf-8")
  return True


def commit_paths(repo, paths, message):
  """Stage only paths and commit; return ('committed', names) or ('nothing_to_commit', [])."""
  if not paths:
    return ("committed", [])
  code, _, _ = git_run(["-C", str(repo), "add", "--"] + paths, repo)
  if code != 0:
    return ("failed", [])
  code, _, _ = git_run(["-C", str(repo), "diff", "--cached", "--quiet"], repo)
  if code == 0:
    return ("nothing_to_commit", [])
  code, _, _ = git_run(["-C", str(repo), "commit", "-q", "-m", message, "--"] + paths, repo)
  if code != 0:
    return ("failed", [])
  code, stdout, _ = git_run(["-C", str(repo), "show", "--name-only", "--format=", "HEAD"], repo)
  if code != 0:
    return ("failed", [])
  return ("committed", [line.strip() for line in stdout.splitlines() if line.strip()])


def cmd_end(args):
  """Close a prompt step."""
  strut_path = Path(args.strut) if args.strut else None
  step = args.step
  progress_path = Path(args.tracking_file) if args.tracking_file else None
  paths = args.paths or []
  message = args.message or f"prompt: {step}"
  repo = Path(args.repo[0]) if args.repo else (Path(args.strut).parent if args.strut else Path.cwd())

  # step_marked
  if strut_path:
    with file_lock(strut_path):
      marked = mark_step_done(strut_path, step)
    if not marked:
      log_guard("step_marked", "FAIL", step=step)
      return 1
  log_guard("step_marked", "OK", step=step)

  # progress_appended
  if progress_path:
    with file_lock(progress_path):
      appended = append_progress(progress_path, f"{step} done")
    if not appended:
      log_guard("progress_appended", "FAIL", path=str(progress_path))
      return 1
    log_guard("progress_appended", "OK", path=str(progress_path))
  else:
    log_guard("progress_appended", "OK", state="skipped")

  # commit_created
  if paths:
    outcome, names = commit_paths(repo, paths, message)
    if outcome == "failed":
      log_guard("commit_created", "FAIL", paths=",".join(paths))
      return 1
    if outcome == "nothing_to_commit":
      log_guard("commit_created", "OK", state="nothing_to_commit")
    else:
      log_guard("commit_created", "OK", count=len(names))
  else:
    log_guard("commit_created", "OK", state="skipped")

  # DATA outputs
  unrelated = changed_paths(repo)
  unrelated_str = "; ".join(unrelated) if unrelated else "none"
  progress_section = "Done"
  log_data(unrelated_changes=unrelated_str, progress_section=progress_section)
  log_result("OK")
  return 0


def main():
  parser = argparse.ArgumentParser(
    prog="prompt-protocol.py",
    description="Fixed start and end work of an implementation prompt."
  )
  subparsers = parser.add_subparsers(dest="command", required=True)

  start_parser = subparsers.add_parser("start", help="open a prompt step")
  start_parser.add_argument("--session", required=True)
  start_parser.add_argument("--working", required=True)
  start_parser.add_argument("--strut", default=None)
  start_parser.add_argument("--step", required=True)
  start_parser.add_argument("--prior", action="append")
  start_parser.add_argument("--repo", action="append")
  start_parser.add_argument("--commit-paths", action="append")
  start_parser.add_argument("--message", default=None)

  end_parser = subparsers.add_parser("end", help="close a prompt step")
  end_parser.add_argument("--strut", default=None)
  end_parser.add_argument("--step", required=True)
  end_parser.add_argument("--tracking-file", default=None)
  end_parser.add_argument("--paths", action="append")
  end_parser.add_argument("--message", default=None)
  end_parser.add_argument("--repo", action="append")

  args = parser.parse_args()
  if args.command == "start":
    return cmd_start(args)
  if args.command == "end":
    return cmd_end(args)
  return 2


if __name__ == "__main__":
  try:
    sys.exit(main())
  except SystemExit:
    raise
  except Exception as exc:
    print(f"FAIL: {exc}", file=sys.stderr)
    sys.exit(1)
