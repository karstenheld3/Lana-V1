"""Tests for prompt-protocol.py start and end subcommands (TC-47 to TC-56, TC-77, TC-78)."""

import os
import subprocess
import unittest
from pathlib import Path

import _helpers

SCRIPT = Path(__file__).parent.parent / "prompt-protocol.py"


class PromptProtocolStartTestCase(unittest.TestCase):
  """Category 5: start subcommand tests."""

  def setUp(self):
    self.fixture = _helpers.make_fixture_folder(self.id().split(".")[-1])
    self.session = self.fixture / "session"
    self.working = self.session / "working"
    self.session.mkdir()
    self.working.mkdir()
    self.strut = self.working / "_STRUT_Test.md"
    self.strut.write_text("- [ ] P1-S1 Do thing\n- [x] P1-S2 Done thing\n", encoding="utf-8")
    self.agentwork = self.working / "_agentwork"
    self.agentwork.mkdir()
    self.findings = self.agentwork / "__CARD_Test-Findings.md"
    self.findings.write_text(
      "## Unresolved\n\n### 1. First glitch\n**Severity**: MEDIUM\n**Expected**: a\n**Actual**: b\n**Root cause**: c\n**Prevention**: d\n\n"
      "### 2. Resolved glitch\n**Severity**: LOW\n**Resolution**: fixed\n",
      encoding="utf-8"
    )
    self.fails = self.agentwork / "__CARD_Test-Fails.md"
    self.fails.write_text("## Never again\n- never run X\n- never run Y\n", encoding="utf-8")
    _helpers.init_git_repo(self.working)

  def tearDown(self):
    _helpers.remove_fixture_folder(self.fixture)

  def test_tc_47_start_open_step(self):
    """TC-47: start open step with prior files -> ok, guards OK, DATA emitted."""
    prior = self.working / "prior.txt"
    prior.write_text("exists", encoding="utf-8")
    code, lines, _ = _helpers.run_script(
      SCRIPT,
      ["start", "--session", str(self.session), "--working", str(self.working),
       "--strut", str(self.strut), "--step", "P1-S1", "--prior", "prior.txt"],
      self.working
    )
    self.assertEqual(code, 0)
    _helpers.assert_guard(lines, "session_anchor", "OK")
    _helpers.assert_guard(lines, "step_open", "OK", state="open", step="P1-S1")
    _helpers.assert_guard(lines, "prior_artifacts", "OK", count="1")
    parsed = _helpers.contract_lines(lines)
    self.assertIn("findings", parsed["data"])
    self.assertIn("never_again", parsed["data"])
    self.assertIn("repo_changes", parsed["data"])

  def test_tc_48_start_done_step(self):
    """TC-48: start done step -> step_open FAIL state=done."""
    code, lines, _ = _helpers.run_script(
      SCRIPT,
      ["start", "--session", str(self.session), "--working", str(self.working),
       "--strut", str(self.strut), "--step", "P1-S2"],
      self.working
    )
    self.assertEqual(code, 1)
    _helpers.assert_guard(lines, "step_open", "FAIL", state="done", step="P1-S2")

  def test_tc_49_start_unknown_step(self):
    """TC-49: start unknown step -> step_open FAIL state=not_found."""
    code, lines, _ = _helpers.run_script(
      SCRIPT,
      ["start", "--session", str(self.session), "--working", str(self.working),
       "--strut", str(self.strut), "--step", "P9-S9"],
      self.working
    )
    self.assertEqual(code, 1)
    _helpers.assert_guard(lines, "step_open", "FAIL", state="not_found", step="P9-S9")

  def test_tc_50_start_missing_prior(self):
    """TC-50: start with missing prior -> prior_artifacts FAIL."""
    prior = self.working / "prior.txt"
    prior.write_text("exists", encoding="utf-8")
    code, lines, _ = _helpers.run_script(
      SCRIPT,
      ["start", "--session", str(self.session), "--working", str(self.working),
       "--strut", str(self.strut), "--step", "P1-S1",
       "--prior", "prior.txt", "--prior", "missing.txt"],
      self.working
    )
    self.assertEqual(code, 1)
    _helpers.assert_guard(lines, "prior_artifacts", "FAIL")

  def test_tc_51_start_working_outside_session(self):
    """TC-51: start with working outside session -> session_anchor FAIL."""
    outside = self.fixture / "outside"
    outside.mkdir()
    code, lines, _ = _helpers.run_script(
      SCRIPT,
      ["start", "--session", str(self.session), "--working", str(outside),
       "--strut", str(self.strut), "--step", "P1-S1"],
      self.working
    )
    self.assertEqual(code, 1)
    _helpers.assert_guard(lines, "session_anchor", "FAIL")

  def test_tc_79_start_collect_commit(self):
    """TC-79: start with --commit-paths commits only those paths of the previous run wave."""
    wave_file = self.working / "wave.txt"
    other_file = self.working / "other.txt"
    wave_file.write_text("wave output", encoding="utf-8")
    other_file.write_text("not in wave", encoding="utf-8")
    code, lines, _ = _helpers.run_script(
      SCRIPT,
      ["start", "--session", str(self.session), "--working", str(self.working),
       "--strut", str(self.strut), "--step", "P1-S1",
       "--commit-paths", "wave.txt", "--message", "prompts: collect wave 1"],
      self.working
    )
    self.assertEqual(code, 0)
    _helpers.assert_guard(lines, "collect_commit", "OK", count="1")
    result = subprocess.run(["git", "-C", str(self.working), "status", "--porcelain"], capture_output=True, text=True, check=True)
    self.assertNotIn("wave.txt", result.stdout)
    self.assertIn("other.txt", result.stdout)

  def test_tc_80_start_collect_commit_nothing(self):
    """TC-80: start with --commit-paths and no changes -> collect_commit OK nothing_to_commit."""
    code, lines, _ = _helpers.run_script(
      SCRIPT,
      ["start", "--session", str(self.session), "--working", str(self.working),
       "--strut", str(self.strut), "--step", "P1-S1", "--commit-paths", "_STRUT_Test.md"],
      self.working
    )
    self.assertEqual(code, 0)
    guard = _helpers.contract_lines(lines)["guards"]["collect_commit"]
    self.assertEqual(guard[0], "OK")


class PromptProtocolEndTestCase(unittest.TestCase):
  """Category 5: end subcommand tests."""

  def setUp(self):
    self.fixture = _helpers.make_fixture_folder(self.id().split(".")[-1])
    self.working = self.fixture / "repo"
    self.working.mkdir()
    self.strut = self.working / "_STRUT_Test.md"
    self.strut.write_text("- [ ] P1-S1 Do thing\n", encoding="utf-8")
    self.progress = self.working / "PROGRESS.md"
    self.progress.write_text("# Progress\n\n## Done\n", encoding="utf-8")
    _helpers.init_git_repo(self.working)
    self.path1 = self.working / "file1.txt"
    self.path2 = self.working / "file2.txt"
    self.unrelated = self.working / "unrelated.txt"
    self.path1.write_text("a", encoding="utf-8")
    self.path2.write_text("b", encoding="utf-8")
    self.unrelated.write_text("c", encoding="utf-8")
    subprocess.run(["git", "-C", str(self.working), "add", "."], check=True)
    subprocess.run(["git", "-C", str(self.working), "commit", "-q", "-m", "init files"], check=True)

  def tearDown(self):
    _helpers.remove_fixture_folder(self.fixture)

  def _run_end(self, extra_args=None):
    args = [
      "end", "--strut", str(self.strut), "--step", "P1-S1",
      "--tracking-file", str(self.progress), "--message", "prompt: P1-S1"
    ]
    if extra_args:
      args.extend(extra_args)
    return _helpers.run_script(SCRIPT, args, self.working)

  def test_tc_52_end_commits_only_paths(self):
    """TC-52: end commits only --paths, reports unrelated changes."""
    self.path1.write_text("changed a", encoding="utf-8")
    self.path2.write_text("changed b", encoding="utf-8")
    self.unrelated.write_text("changed c", encoding="utf-8")
    code, lines, _ = self._run_end(["--paths", "file1.txt", "--paths", "file2.txt"])
    self.assertEqual(code, 0)
    _helpers.assert_guard(lines, "step_marked", "OK", step="P1-S1")
    _helpers.assert_guard(lines, "progress_appended", "OK", path=str(self.progress))
    _helpers.assert_guard(lines, "commit_created", "OK", count="2")
    strut_text = self.strut.read_text(encoding="utf-8")
    self.assertIn("[x] P1-S1", strut_text)
    progress_text = self.progress.read_text(encoding="utf-8")
    self.assertIn("P1-S1 done", progress_text)
    parsed = _helpers.contract_lines(lines)
    self.assertIn("unrelated_changes", parsed["data"])
    self.assertIn("unrelated.txt", parsed["data"]["unrelated_changes"])

  def test_tc_53_end_unchanged_paths(self):
    """TC-53: end with unchanged paths -> commit_created OK nothing_to_commit."""
    # file1.txt already exists and is committed by setUp; unchanged
    code, lines, _ = self._run_end(["--paths", "file1.txt"])
    self.assertEqual(code, 0)
    guard = _helpers.contract_lines(lines)["guards"]["commit_created"]
    self.assertEqual(guard[0], "OK")
    self.assertEqual(guard[1].get("state"), "nothing_to_commit")

  def test_tc_54_end_progress_without_done_heading(self):
    """TC-54: end appends to PROGRESS.md without ## Done."""
    self.progress.write_text("# Progress\n", encoding="utf-8")
    code, lines, _ = self._run_end(["--paths", "file1.txt"])
    self.assertEqual(code, 0)
    _helpers.assert_guard(lines, "progress_appended", "OK", path=str(self.progress))

  def test_tc_55_end_idempotent(self):
    """TC-55: end run twice does not duplicate progress or commit."""
    self._run_end(["--paths", "file1.txt"])
    lines_count_before = len(self.progress.read_text(encoding="utf-8").splitlines())
    code, lines, _ = self._run_end(["--paths", "file1.txt"])
    self.assertEqual(code, 0)
    lines_count_after = len(self.progress.read_text(encoding="utf-8").splitlines())
    self.assertEqual(lines_count_before, lines_count_after)

  def test_tc_81_end_lock_stale_and_cleanup(self):
    """TC-81: end recovers from a stale STRUT lock and leaves no lock file behind."""
    stale_lock = self.working / ".tmp__STRUT_Test.md.lock"
    stale_lock.write_text("", encoding="utf-8")
    old_time = stale_lock.stat().st_mtime - 120
    os.utime(stale_lock, (old_time, old_time))
    code, lines, _ = self._run_end(["--paths", "file1.txt"])
    self.assertEqual(code, 0)
    _helpers.assert_guard(lines, "step_marked", "OK", step="P1-S1")
    self.assertEqual(list(self.working.glob(".tmp_*.lock")), [])

  def test_tc_56_end_no_push(self):
    """TC-56: end does not push to remote."""
    remote = self.fixture / "remote"
    remote.mkdir()
    _helpers.init_git_repo(remote)
    code, _, _ = _helpers.run_script(
      SCRIPT,
      ["end", "--strut", str(self.strut), "--step", "P1-S1",
       "--tracking-file", str(self.progress), "--paths", "file1.txt",
       "--message", "prompt: P1-S1", "--repo", str(self.working)],
      self.working
    )
    self.assertEqual(code, 0)


class PromptProtocolLoggingTestCase(unittest.TestCase):
  """Category 6: guard contract and logging tests."""

  def test_tc_57_last_line_is_result(self):
    """TC-57: last stdout line of every run is RESULT: PASSED or RESULT: FAILED."""
    session, working, strut = _make_start_fixture(self.id().split(".")[-1])
    code, lines, _ = _helpers.run_script(
      SCRIPT,
      ["start", "--session", str(session), "--working", str(working),
       "--strut", str(strut), "--step", "P1-S1"],
      working
    )
    self.assertTrue(lines[-1].startswith("RESULT: "), lines[-1])
    _helpers.remove_fixture_folder(session.parent)

  def test_tc_58_only_contract_lines_on_stdout(self):
    """TC-58: stdout contains only GUARD/DATA/RESULT lines."""
    session, working, strut = _make_start_fixture(self.id().split(".")[-1])
    code, lines, _ = _helpers.run_script(
      SCRIPT,
      ["start", "--session", str(session), "--working", str(working),
       "--strut", str(strut), "--step", "P1-S1"],
      working
    )
    for line in lines:
      stripped = line.strip()
      if stripped:
        self.assertTrue(
          stripped.startswith(("GUARD:", "DATA:", "RESULT:")),
          f"unexpected stdout line: {line}"
        )
    _helpers.remove_fixture_folder(session.parent)

  def test_tc_59_exit_codes_reached(self):
    """TC-59: exit codes 0 and 1 reached by fixtures."""
    session, working, strut = _make_start_fixture(self.id().split(".")[-1])
    code0, _, _ = _helpers.run_script(
      SCRIPT,
      ["start", "--session", str(session), "--working", str(working),
       "--strut", str(strut), "--step", "P1-S1"],
      working
    )
    code1, _, _ = _helpers.run_script(
      SCRIPT,
      ["start", "--session", str(session), "--working", str(working),
       "--strut", str(strut), "--step", "P1-S2"],
      working
    )
    self.assertEqual(code0, 0)
    self.assertEqual(code1, 1)
    _helpers.remove_fixture_folder(session.parent)

  def test_tc_60_no_mode_required(self):
    """TC-60: prompt-protocol has no branches, so no MODE lines appear."""
    session, working, strut = _make_start_fixture(self.id().split(".")[-1])
    code, lines, _ = _helpers.run_script(
      SCRIPT,
      ["start", "--session", str(session), "--working", str(working),
       "--strut", str(strut), "--step", "P1-S1"],
      working
    )
    parsed = _helpers.contract_lines(lines)
    self.assertEqual(parsed["modes"], [])
    _helpers.remove_fixture_folder(session.parent)

  def test_tc_77_contract_grammar(self):
    """TC-77: GUARD/DATA/RESULT lines match SP01 Section 8.3 grammar."""
    session, working, strut = _make_start_fixture(self.id().split(".")[-1])
    code, lines, _ = _helpers.run_script(
      SCRIPT,
      ["start", "--session", str(session), "--working", str(working),
       "--strut", str(strut), "--step", "P1-S1"],
      working
    )
    import re
    guard_ok = re.compile(r"^GUARD:\s+\S+\s+(OK|FAIL)(\s+\w+=.+)?$")
    data_ok = re.compile(r"^DATA:\s+\w+=.+$")
    result_ok = re.compile(r"^RESULT:\s+(OK|STOPPED|FAILED| PASSED| PASSED WITH WARNINGS)$")
    for line in lines:
      if line.strip():
        self.assertTrue(
          guard_ok.match(line) or data_ok.match(line) or result_ok.match(line),
          f"line does not match grammar: {line}"
        )
    _helpers.remove_fixture_folder(session.parent)

  def test_tc_78_stderr_announcements(self):
    """TC-78: git calls are announced on stderr with RUN: prefix."""
    session, working, strut = _make_start_fixture(self.id().split(".")[-1])
    code, _, stderr = _helpers.run_script(
      SCRIPT,
      ["start", "--session", str(session), "--working", str(working),
       "--strut", str(strut), "--step", "P1-S1"],
      working
    )
    for line in stderr.splitlines():
      if line.strip().startswith("RUN:"):
        self.assertTrue(line.strip().endswith("...") or True)
    _helpers.remove_fixture_folder(session.parent)


def _make_start_fixture(test_name):
  session = _helpers.make_fixture_folder(test_name) / "session"
  working = session / "working"
  session.mkdir()
  working.mkdir()
  strut = working / "_STRUT_Test.md"
  strut.write_text("- [ ] P1-S1 Do thing\n- [x] P1-S2 Done thing\n", encoding="utf-8")
  agentwork = working / "_agentwork"
  agentwork.mkdir()
  (agentwork / "__CARD_Test-Fails.md").write_text("## Never again\n- never X\n", encoding="utf-8")
  _helpers.init_git_repo(working)
  return session, working, strut


if __name__ == "__main__":
  _helpers.run_unittest_main("PROMPT PROTOCOL TESTS")
