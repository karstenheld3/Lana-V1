"""Test helpers and LOG-SC reporter for transcription tests."""

import os
import re
import shutil
import subprocess
import sys
import time
import unittest
from pathlib import Path

VENV_PYTHON = Path(r"e:\dev\.tools\llm-venv\Scripts\python.exe")
TESTS_FOLDER = Path(__file__).parent
AGENTWORK_FOLDER = TESTS_FOLDER / "_agentwork"


def run_script(script, args, cwd):
  """Run a Python script through the venv and return parsed output."""
  cmd = [str(VENV_PYTHON), str(script)] + args
  proc = subprocess.run(
    cmd,
    cwd=str(cwd),
    stdin=subprocess.DEVNULL,
    stdout=subprocess.PIPE,
    stderr=subprocess.PIPE,
    text=True,
    encoding="utf-8",
    errors="replace"
  )
  return proc.returncode, proc.stdout.splitlines(), proc.stderr


def parse_value(value_str):
  """Parse a contract property value (unquote and unescape)."""
  value_str = value_str.strip()
  if value_str.startswith("'") and value_str.endswith("'"):
    return value_str[1:-1].replace("''", "'")
  if value_str == "true":
    return True
  if value_str == "false":
    return False
  try:
    if "." in value_str:
      return float(value_str)
    return int(value_str)
  except ValueError:
    return value_str


def contract_lines(stdout_lines):
  """Parse stdout into guard results, data and mode/result lines."""
  guards = {}
  data = {}
  modes = []
  result = None
  for line in stdout_lines:
    stripped = line.strip()
    if stripped.startswith("GUARD: "):
      rest = stripped[7:].strip()
      parts = rest.split(" ", 1)
      name = parts[0]
      rest = parts[1] if len(parts) > 1 else ""
      status_parts = rest.split(" ", 1)
      status = status_parts[0].rstrip(".:")
      values = {}
      value_text = status_parts[1] if len(status_parts) > 1 else ""
      for match in re.finditer(r"(\w+)=('(?:[^']|'')*'|[^\s']+)", value_text):
        values[match.group(1)] = parse_value(match.group(2))
      guards[name] = (status, values)
    elif stripped.startswith("DATA: "):
      rest = stripped[6:].strip()
      if "=" in rest:
        key, value = rest.split("=", 1)
        data[key.strip()] = parse_value(value)
    elif stripped.startswith("MODE: "):
      modes.append(stripped[6:].strip())
    elif stripped.startswith("RESULT: "):
      result = stripped[8:].strip()
  return {"guards": guards, "data": data, "modes": modes, "result": result}


def assert_guard(lines, name, status, **values):
  """Assert a guard line exists with the expected status and values."""
  parsed = contract_lines(lines)
  guard = parsed["guards"].get(name)
  if guard is None:
    raise AssertionError(f"Guard '{name}' not found in output")
  actual_status, actual_values = guard
  if actual_status != status:
    raise AssertionError(f"Guard '{name}' status expected {status!r}, got {actual_status!r}")
  for key, expected in values.items():
    actual = actual_values.get(key)
    if actual != expected:
      raise AssertionError(f"Guard '{name}' value '{key}' expected {expected!r}, got {actual!r}")


def assert_result(lines, passed=True, output=None):
  """Assert a RESULT line exists with expected state."""
  parsed = contract_lines(lines)
  result = parsed["result"]
  if result is None:
    raise AssertionError("RESULT line not found")
  if passed and not result.startswith("PASSED"):
    raise AssertionError(f"RESULT expected PASSED, got {result!r}")
  if not passed and not result.startswith("FAILED"):
    raise AssertionError(f"RESULT expected FAILED, got {result!r}")
  if output is not None:
    if f"output={format_value(output)}" not in result:
      raise AssertionError(f"RESULT missing output={output!r}; got {result!r}")


def format_value(value):
  if isinstance(value, bool):
    return "true" if value else "false"
  if isinstance(value, (int, float)):
    return str(value)
  if value is None:
    return "[UNKNOWN]"
  text = str(value).replace("'", "''")
  return f"'{text}'"


def _remove_read_only(path):
  for root, dirs, files in os.walk(path):
    for d in dirs:
      os.chmod(os.path.join(root, d), 0o777)
    for f in files:
      os.chmod(os.path.join(root, f), 0o777)


def make_fixture_folder(test_name):
  """Create and return a temp fixture folder for the test."""
  folder = AGENTWORK_FOLDER / f".tmp_fixtures_{test_name}"
  if folder.exists():
    _remove_read_only(folder)
    shutil.rmtree(folder)
  folder.mkdir(parents=True)
  return folder


def remove_fixture_folder(folder):
  """Remove a fixture folder, including read-only git objects."""
  if folder.exists():
    _remove_read_only(folder)
    shutil.rmtree(folder, ignore_errors=True)


class ScriptTestResult(unittest.TestResult):
  """unittest result that prints LOG-SC formatted lines."""

  def __init__(self, stream, title, total):
    super().__init__(stream)
    self.stream = stream
    self.title = title
    self.total = total
    self.start_time = None
    self.ok_count = 0
    self.fail_count = 0
    self.skip_count = 0

  def startTest(self, test):
    super().startTest(test)
    tc_id = getattr(test, "tc_id", None)
    if tc_id is None:
      tc_id = test.id().split(".")[-1]
    desc = self._test_description(test)
    self.stream.write(f"[ {self.testsRun} / {self.total} ] {tc_id}: {desc}...\n")
    self.stream.flush()
    self.start_time = time.time()

  def _test_description(self, test):
    doc = test.shortDescription()
    return doc if doc else test.id().split(".")[-1]

  def addSuccess(self, test):
    super().addSuccess(test)
    self.ok_count += 1
    self.stream.write("  OK.\n")
    self.stream.flush()

  def addFailure(self, test, err):
    super().addFailure(test, err)
    self.fail_count += 1
    msg = self._exc_message(err)
    self.stream.write(f"  FAIL: {msg}\n")
    self.stream.flush()

  def addError(self, test, err):
    super().addError(test, err)
    self.fail_count += 1
    msg = self._exc_message(err)
    self.stream.write(f"  FAIL: {msg}\n")
    self.stream.flush()

  def addSkip(self, test, reason):
    super().addSkip(test, reason)
    self.skip_count += 1
    self.stream.write(f"  SKIP: {reason}\n")
    self.stream.flush()

  def addExpectedFailure(self, test, err):
    super().addExpectedFailure(test, err)
    self.ok_count += 1
    msg = self._exc_message(err)
    self.stream.write(f"  EXPECTED FAIL: {msg}\n")
    self.stream.flush()

  def addUnexpectedSuccess(self, test):
    super().addUnexpectedSuccess(test)
    self.fail_count += 1
    self.stream.write("  FAIL: Test passed unexpectedly\n")
    self.stream.flush()

  def _exc_message(self, err):
    import traceback
    exctype, value, tb = err
    lines = traceback.format_exception(exctype, value, tb)
    return str(value) if value else lines[-1].strip()

  def print_summary(self):
    duration = time.time() - (self.start_time or time.time())
    self.stream.write(f"\n{self.total} tests: {self.ok_count} passed, {self.skip_count} skipped, {self.fail_count} failed. Duration: {duration:.1f}s\n")
    self.stream.write(f"OK: {self.ok_count}, SKIP: {self.skip_count}, FAIL: {self.fail_count}\n")
    result = "FAILED" if self.fail_count else "PASSED"
    self.stream.write(f"RESULT: {result}\n")
    self.stream.flush()


def _pad_header(text, width=100):
  prefix = "START: " if "START" not in text else ""
  if text.startswith("START: "):
    label = text[7:]
    left = "=" * (50 - 7 - len(label) // 2)
    right = "=" * (100 - len(left) - 7 - len(label))
    return f"{left}START: {label}{right}"
  if text.startswith("END: "):
    label = text[5:]
    left = "=" * (50 - 5 - len(label) // 2)
    right = "=" * (100 - len(left) - 5 - len(label))
    return f"{left}END: {label}{right}"
  return text.center(width, "=")


class ScriptTestRunner:
  """Runner that prints LOG-SC formatted headers and summary."""

  def __init__(self, title, stream=sys.stdout):
    self.title = title
    self.stream = stream

  def run(self, suite):
    self.stream.write(_pad_header(f"START: {self.title}") + "\n\n")
    self.stream.flush()
    total = suite.countTestCases()
    result = ScriptTestResult(self.stream, self.title, total)
    result.start_time = time.time()
    suite.run(result)
    result.print_summary()
    self.stream.write("\n" + _pad_header(f"END: {self.title}") + "\n")
    self.stream.flush()
    return result


def run_unittest_main(title):
  """Drop-in replacement for unittest.main() using ScriptTestRunner."""
  loader = unittest.TestLoader()
  suite = loader.loadTestsFromModule(sys.modules["__main__"])
  runner = ScriptTestRunner(title)
  result = runner.run(suite)
  sys.exit(0 if result.wasSuccessful() else 1)
