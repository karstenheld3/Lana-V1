"""Transcription PDF phase and image-splitting tests."""

import importlib.util
import sys
import threading
import time
import types
import unittest
from pathlib import Path
from types import SimpleNamespace

from PIL import Image

from _helpers import (
  assert_guard,
  assert_result,
  contract_lines,
  make_fixture_folder,
  remove_fixture_folder,
  run_script,
  run_unittest_main,
)

SCRIPT = Path(__file__).resolve().parent.parent / "transcribe-image-to-markdown.py"
SPLIT_SCRIPT = Path(__file__).resolve().parent.parent / "split-image-into-parts.py"


def load_script():
  """Load the transcription script as a module without executing main()."""
  spec = importlib.util.spec_from_file_location("transcribe_script", str(SCRIPT))
  module = importlib.util.module_from_spec(spec)
  sys.modules["transcribe_script"] = module
  spec.loader.exec_module(module)
  return module


class ConcurrencyProbe:
  """Records overlapping fake page calls; each call waits until target_active calls overlap or wait_seconds pass."""

  def __init__(self, target_active, wait_seconds):
    self.lock = threading.Lock()
    self.all_started = threading.Event()
    self.target_active = target_active
    self.wait_seconds = wait_seconds
    self.active = 0
    self.max_active = 0
    self.worker_ids = []
    self.file_indexes = []

  def enter(self, worker_id, file_idx):
    with self.lock:
      self.active += 1
      self.worker_ids.append(worker_id)
      self.file_indexes.append(file_idx)
      if self.active > self.max_active:
        self.max_active = self.active
      if self.active >= self.target_active:
        self.all_started.set()
    self.all_started.wait(timeout=self.wait_seconds)

  def leave(self):
    with self.lock:
      self.active -= 1


class TestPdfPhases(unittest.TestCase):
  """Stub-based tests for PDF prepare/run/finish phases."""

  tc_id = "TC-17"

  def setUp(self):
    self.script = load_script()
    self.fixture = make_fixture_folder(self._testMethodName)
    self.pdf_file = self.fixture / "report.pdf"
    self.pdf_file.write_text("fake pdf content", encoding="utf-8")
    self.working = self.fixture / "work"
    self.keys_file = self.fixture / ".api-keys.txt"
    self.keys_file.write_text("OPENAI_API_KEY=test\n", encoding="utf-8")
    self.poppler_folder = self.fixture / "poppler" / "Library" / "bin"
    self.poppler_folder.mkdir(parents=True)
    self.script.get_poppler_folder = lambda keys_file: self.poppler_folder

  def tearDown(self):
    remove_fixture_folder(self.fixture)

  def _args(self, phase="run", extra=None):
    values = {
      "input_pdf": self.pdf_file,
      "phase": phase,
      "working_folder": self.working,
      "output_folder": None,
      "keys_file": self.keys_file,
      "config_folder": None,
      "temp_folder": self.working / ".tmp",
      "model": "gpt-6-luna",
      "judge_model": "gpt-6-luna",
      "transcribe_prompt_file": None,
      "judge_prompt_file": None,
      "initial_candidates": 1,
      "min_score": 4.8,
      "max_refinements": 1,
      "workers": 48,
      "temperature": "medium",
      "reasoning_effort": "medium",
      "output_length": "medium",
      "force": False,
      "keep_temp": False,
    }
    if extra:
      values.update(extra)
    return SimpleNamespace(**values)

  def test_prepare_passes(self):
    """TC-17: prepare phase converts PDF and reports pages_converted OK."""
    self.tc_id = "TC-17"
    jpg_folder = self.working / "_agentwork" / ".tmp_jpg_report"

    def fake_page_count(pdf_path, poppler_folder):
      return 3

    def fake_convert(pdf_path, output_folder, poppler_folder):
      output_folder.mkdir(parents=True, exist_ok=True)
      for i in range(1, 4):
        (output_folder / f"report_page{i:03d}.jpg").write_text("jpg", encoding="utf-8")
      return 3

    self.script.pdf_page_count = fake_page_count
    self.script.convert_pdf = fake_convert

    exit_code = self.script.run_pdf_phase(self._args("prepare"))
    self.assertEqual(exit_code, 0)
    stdout = sys.stdout.getvalue() if hasattr(sys.stdout, "getvalue") else ""
    # Capturing stdout inside unittest is awkward; call directly with captured stdout
    import io
    old_stdout = sys.stdout
    sys.stdout = io.StringIO()
    try:
      exit_code = self.script.run_pdf_phase(self._args("prepare"))
    finally:
      captured = sys.stdout.getvalue()
      sys.stdout = old_stdout
    self.assertEqual(exit_code, 0)
    lines = captured.splitlines()
    assert_guard(lines, "input_found", "OK", pages=3)
    assert_guard(lines, "pages_converted", "OK", expected=3, actual=3)
    assert_result(lines, passed=True, output=str(jpg_folder))

  def test_prepare_missing_pdf_fails(self):
    """TC-18: prepare phase fails input_found when PDF is missing."""
    self.tc_id = "TC-18"
    self.pdf_file.unlink()
    import io
    old_stdout = sys.stdout
    sys.stdout = io.StringIO()
    try:
      exit_code = self.script.run_pdf_phase(self._args("prepare"))
    finally:
      captured = sys.stdout.getvalue()
      sys.stdout = old_stdout
    self.assertEqual(exit_code, 1)
    lines = captured.splitlines()
    assert_guard(lines, "input_found", "FAIL", reason="file_not_found")
    assert_result(lines, passed=False)

  def test_prepare_zero_pages_fails(self):
    """TC-19: prepare phase fails input_found when PDF reports 0 pages."""
    self.tc_id = "TC-19"
    self.script.pdf_page_count = lambda pdf_path, poppler_folder: 0
    import io
    old_stdout = sys.stdout
    sys.stdout = io.StringIO()
    try:
      exit_code = self.script.run_pdf_phase(self._args("prepare"))
    finally:
      captured = sys.stdout.getvalue()
      sys.stdout = old_stdout
    self.assertEqual(exit_code, 1)
    lines = captured.splitlines()
    assert_guard(lines, "input_found", "FAIL", reason="no_pages_or_encrypted")
    assert_result(lines, passed=False)

  def test_run_passes(self):
    """TC-20: run phase transcribes all pages and reports quality_scored OK."""
    self.tc_id = "TC-20"
    jpg_folder = self.working / "_agentwork" / ".tmp_jpg_report"
    page_md_folder = self.working / "_agentwork" / "transcribe_report"

    self.script.pdf_page_count = lambda pdf_path, poppler_folder: 2

    def fake_convert(pdf_path, output_folder, poppler_folder):
      output_folder.mkdir(parents=True, exist_ok=True)
      for i in range(1, 3):
        (output_folder / f"report_page{i:03d}.jpg").write_text("jpg", encoding="utf-8")
      return 2
    self.script.convert_pdf = fake_convert

    def fake_process(worker_id, file_idx, total_files, image_path, output_path, args, api_keys, api_params, judge_api_params, provider, judge_provider, method, judge_method, transcribe_prompt, judge_prompt, pricing, results_lock, temp_dir, keep_temp):
      output_path.parent.mkdir(parents=True, exist_ok=True)
      output_path.write_text("page text", encoding="utf-8")
      return {
        "final_score": 4.9,
        "total_input_tokens": 100,
        "total_output_tokens": 50,
        "total_cost_usd": 0.0,
      }
    self.script.process_single_image = fake_process

    import io
    old_stdout = sys.stdout
    sys.stdout = io.StringIO()
    try:
      exit_code = self.script.run_pdf_phase(self._args("run"))
    finally:
      captured = sys.stdout.getvalue()
      sys.stdout = old_stdout
    self.assertEqual(exit_code, 0)
    lines = captured.splitlines()
    assert_guard(lines, "pages_transcribed", "OK", expected=2, actual=2)
    assert_guard(lines, "quality_scored", "OK", min_score=4.8, failed_pages=0)
    assert_result(lines, passed=True, output=str(page_md_folder))

  def test_run_low_score_fails(self):
    """TC-21: run phase fails quality_scored when a page scores below threshold."""
    self.tc_id = "TC-21"
    self.script.pdf_page_count = lambda pdf_path, poppler_folder: 2

    def fake_convert(pdf_path, output_folder, poppler_folder):
      output_folder.mkdir(parents=True, exist_ok=True)
      for i in range(1, 3):
        (output_folder / f"report_page{i:03d}.jpg").write_text("jpg", encoding="utf-8")
      return 2
    self.script.convert_pdf = fake_convert

    def fake_process(worker_id, file_idx, total_files, image_path, output_path, args, api_keys, api_params, judge_api_params, provider, judge_provider, method, judge_method, transcribe_prompt, judge_prompt, pricing, results_lock, temp_dir, keep_temp):
      output_path.parent.mkdir(parents=True, exist_ok=True)
      output_path.write_text("page text", encoding="utf-8")
      score = 4.5 if file_idx == 2 else 4.9
      return {"final_score": score}
    self.script.process_single_image = fake_process

    import io
    old_stdout = sys.stdout
    sys.stdout = io.StringIO()
    try:
      exit_code = self.script.run_pdf_phase(self._args("run"))
    finally:
      captured = sys.stdout.getvalue()
      sys.stdout = old_stdout
    self.assertEqual(exit_code, 1)
    lines = captured.splitlines()
    assert_guard(lines, "quality_scored", "FAIL", failed_pages=1)
    assert_result(lines, passed=False)

  def test_finish_passes(self):
    """TC-22: finish phase stitches pages, byte-checks, and removes temps."""
    self.tc_id = "TC-22"
    page_md_folder = self.working / "_agentwork" / "transcribe_report"
    page_md_folder.mkdir(parents=True)
    for i in range(1, 3):
      (page_md_folder / f"page_{i:03d}.md").write_text(f"Page {i} content", encoding="utf-8")
    jpg_folder = self.working / "_agentwork" / ".tmp_jpg_report"
    jpg_folder.mkdir(parents=True)

    self.script.pdf_page_count = lambda pdf_path, poppler_folder: 2
    import io
    old_stdout = sys.stdout
    sys.stdout = io.StringIO()
    try:
      exit_code = self.script.run_pdf_phase(self._args("finish"))
    finally:
      captured = sys.stdout.getvalue()
      sys.stdout = old_stdout
    self.assertEqual(exit_code, 0, f"captured stdout:\n{captured}")
    lines = captured.splitlines()
    assert_guard(lines, "pages_transcribed", "OK", expected=2, actual=2)
    assert_guard(lines, "stitch_complete", "OK")
    assert_guard(lines, "temp_removed", "OK")
    assert_result(lines, passed=True, output=str(self.pdf_file.parent / "_markdown" / "report.md"))
    self.assertFalse(jpg_folder.exists())
    self.assertFalse(page_md_folder.exists())

  def test_run_resume_skips_existing(self):
    """TC-23: run phase skips existing non-empty page files."""
    self.tc_id = "TC-23"
    page_md_folder = self.working / "_agentwork" / "transcribe_report"
    page_md_folder.mkdir(parents=True)
    (page_md_folder / "page_001.md").write_text("existing page 1", encoding="utf-8")

    jpg_folder = self.working / "_agentwork" / ".tmp_jpg_report"
    self.script.pdf_page_count = lambda pdf_path, poppler_folder: 2

    def fake_convert(pdf_path, output_folder, poppler_folder):
      output_folder.mkdir(parents=True, exist_ok=True)
      for i in range(1, 3):
        (output_folder / f"report_page{i:03d}.jpg").write_text("jpg", encoding="utf-8")
      return 2
    self.script.convert_pdf = fake_convert

    processed = []
    def fake_process(worker_id, file_idx, total_files, image_path, output_path, args, api_keys, api_params, judge_api_params, provider, judge_provider, method, judge_method, transcribe_prompt, judge_prompt, pricing, results_lock, temp_dir, keep_temp):
      processed.append(file_idx)
      output_path.parent.mkdir(parents=True, exist_ok=True)
      output_path.write_text("new page", encoding="utf-8")
      return {"final_score": 4.9}
    self.script.process_single_image = fake_process

    import io
    old_stdout = sys.stdout
    sys.stdout = io.StringIO()
    try:
      exit_code = self.script.run_pdf_phase(self._args("run"))
    finally:
      captured = sys.stdout.getvalue()
      sys.stdout = old_stdout
    self.assertEqual(exit_code, 0, captured)
    self.assertEqual(processed, [2])
    self.assertEqual((page_md_folder / "page_001.md").read_text(encoding="utf-8"), "existing page 1")

  def test_run_force_reprocesses(self):
    """TC-24: run phase with --force reprocesses existing page files."""
    self.tc_id = "TC-24"
    page_md_folder = self.working / "_agentwork" / "transcribe_report"
    page_md_folder.mkdir(parents=True)
    (page_md_folder / "page_001.md").write_text("existing page 1", encoding="utf-8")

    jpg_folder = self.working / "_agentwork" / ".tmp_jpg_report"
    self.script.pdf_page_count = lambda pdf_path, poppler_folder: 1

    def fake_convert(pdf_path, output_folder, poppler_folder):
      output_folder.mkdir(parents=True, exist_ok=True)
      (output_folder / "report_page001.jpg").write_text("jpg", encoding="utf-8")
      return 1
    self.script.convert_pdf = fake_convert

    def fake_process(worker_id, file_idx, total_files, image_path, output_path, args, api_keys, api_params, judge_api_params, provider, judge_provider, method, judge_method, transcribe_prompt, judge_prompt, pricing, results_lock, temp_dir, keep_temp):
      output_path.parent.mkdir(parents=True, exist_ok=True)
      output_path.write_text("reprocessed page", encoding="utf-8")
      return {"final_score": 4.9}
    self.script.process_single_image = fake_process

    import io
    old_stdout = sys.stdout
    sys.stdout = io.StringIO()
    try:
      exit_code = self.script.run_pdf_phase(self._args("run", {"force": True}))
    finally:
      captured = sys.stdout.getvalue()
      sys.stdout = old_stdout
    self.assertEqual(exit_code, 0, captured)
    self.assertEqual((page_md_folder / "page_001.md").read_text(encoding="utf-8"), "reprocessed page")

  def test_prepare_conversion_count_mismatch_fails(self):
    """TC-25: prepare phase fails pages_converted when JPG count mismatches."""
    self.tc_id = "TC-25"
    self.script.pdf_page_count = lambda pdf_path, poppler_folder: 3

    def fake_convert(pdf_path, output_folder, poppler_folder):
      output_folder.mkdir(parents=True, exist_ok=True)
      for i in range(1, 3):
        (output_folder / f"report_page{i:03d}.jpg").write_text("jpg", encoding="utf-8")
      return 2
    self.script.convert_pdf = fake_convert

    import io
    old_stdout = sys.stdout
    sys.stdout = io.StringIO()
    try:
      exit_code = self.script.run_pdf_phase(self._args("prepare"))
    finally:
      captured = sys.stdout.getvalue()
      sys.stdout = old_stdout
    self.assertEqual(exit_code, 1, captured)
    lines = captured.splitlines()
    assert_guard(lines, "pages_converted", "FAIL", expected=3, actual=2)

  def test_run_missing_jpgs_fails(self):
    """TC-26: run phase fails when JPG folder does not match page count."""
    self.tc_id = "TC-26"
    self.script.pdf_page_count = lambda pdf_path, poppler_folder: 3

    def fake_convert(pdf_path, output_folder, poppler_folder):
      output_folder.mkdir(parents=True, exist_ok=True)
      for i in range(1, 3):
        (output_folder / f"report_page{i:03d}.jpg").write_text("jpg", encoding="utf-8")
      return 2
    self.script.convert_pdf = fake_convert

    import io
    old_stdout = sys.stdout
    sys.stdout = io.StringIO()
    try:
      exit_code = self.script.run_pdf_phase(self._args("run"))
    finally:
      captured = sys.stdout.getvalue()
      sys.stdout = old_stdout
    self.assertEqual(exit_code, 1, captured)
    lines = captured.splitlines()
    assert_guard(lines, "pages_converted", "FAIL", expected=3, actual=2)

  def test_finish_stitch_mismatch_keeps_temps(self):
    """TC-27: finish phase keeps intermediates when stitch byte check fails."""
    self.tc_id = "TC-27"
    page_md_folder = self.working / "_agentwork" / "transcribe_report"
    page_md_folder.mkdir(parents=True)
    (page_md_folder / "page_001.md").write_text("Page 1 content", encoding="utf-8")
    jpg_folder = self.working / "_agentwork" / ".tmp_jpg_report"
    jpg_folder.mkdir(parents=True)

    self.script.pdf_page_count = lambda pdf_path, poppler_folder: 1
    # Corrupt the byte check by writing a different file size behind the scenes
    original_stitch = self.script.stitch_pages
    def corrupt_stitch(page_folder, output_path):
      output_path.parent.mkdir(parents=True, exist_ok=True)
      output_path.write_text("corrupt output\nextra bytes", encoding="utf-8", newline="")
      return "corrupt output\nextra bytes", 1
    self.script.stitch_pages = corrupt_stitch

    import io
    old_stdout = sys.stdout
    sys.stdout = io.StringIO()
    try:
      exit_code = self.script.run_pdf_phase(self._args("finish"))
    finally:
      captured = sys.stdout.getvalue()
      sys.stdout = old_stdout
    self.assertEqual(exit_code, 1, captured)
    lines = captured.splitlines()
    assert_guard(lines, "stitch_complete", "FAIL")
    self.assertTrue(jpg_folder.exists())
    self.assertTrue(page_md_folder.exists())

  def test_finish_missing_page_files_fails(self):
    """TC-28: finish phase fails pages_transcribed when page files are missing."""
    self.tc_id = "TC-28"
    page_md_folder = self.working / "_agentwork" / "transcribe_report"
    page_md_folder.mkdir(parents=True)
    (page_md_folder / "page_001.md").write_text("Page 1 content", encoding="utf-8")
    jpg_folder = self.working / "_agentwork" / ".tmp_jpg_report"
    jpg_folder.mkdir(parents=True)

    self.script.pdf_page_count = lambda pdf_path, poppler_folder: 2
    import io
    old_stdout = sys.stdout
    sys.stdout = io.StringIO()
    try:
      exit_code = self.script.run_pdf_phase(self._args("finish"))
    finally:
      captured = sys.stdout.getvalue()
      sys.stdout = old_stdout
    self.assertEqual(exit_code, 1, captured)
    lines = captured.splitlines()
    assert_guard(lines, "pages_transcribed", "FAIL", expected=2, actual=1)

  def test_contract_line_format(self):
    """TC-77/TC-78: contract lines follow expected format."""
    self.tc_id = "TC-77"
    self.script.pdf_page_count = lambda pdf_path, poppler_folder: 0
    import io
    old_stdout = sys.stdout
    sys.stdout = io.StringIO()
    try:
      self.script.run_pdf_phase(self._args("prepare"))
    finally:
      captured = sys.stdout.getvalue()
      sys.stdout = old_stdout
    lines = captured.splitlines()
    self.assertTrue(any(line.startswith("GUARD: ") for line in lines))
    self.assertTrue(any(line.startswith("RESULT: ") for line in lines))
    parsed = contract_lines(lines)
    self.assertIn("input_found", parsed["guards"])

  def _prepare_pages(self, page_total):
    """Stub page count and conversion so the run phase sees page_total JPG pages."""
    self.script.pdf_page_count = lambda pdf_path, poppler_folder: page_total

    def fake_convert(pdf_path, output_folder, poppler_folder):
      output_folder.mkdir(parents=True, exist_ok=True)
      for i in range(1, page_total + 1):
        (output_folder / f"report_page{i:03d}.jpg").write_text("jpg", encoding="utf-8")
      return page_total
    self.script.convert_pdf = fake_convert

  def _probe_process(self, probe, scores=None, crash_pages=None, delays=None):
    """Return a fake process_single_image that reports to probe and writes 'text of <jpg name>' as page text."""
    def fake_process(worker_id, file_idx, total_files, image_path, output_path, *other_args):
      probe.enter(worker_id, file_idx)
      try:
        if delays:
          time.sleep(delays.get(file_idx, 0.0))
        if crash_pages and file_idx in crash_pages:
          raise RuntimeError(f"simulated worker crash on page {file_idx}")
        output_path.parent.mkdir(parents=True, exist_ok=True)
        output_path.write_text(f"text of {image_path.name}", encoding="utf-8")
        score = scores.get(file_idx, 4.9) if scores else 4.9
        return {"final_score": score}
      finally:
        probe.leave()
    return fake_process

  def _run_captured(self, extra=None):
    """Run the run phase with captured stdout; return exit code and captured stdout text."""
    import io
    old_stdout = sys.stdout
    sys.stdout = io.StringIO()
    try:
      exit_code = self.script.run_pdf_phase(self._args("run", extra))
    finally:
      captured = sys.stdout.getvalue()
      sys.stdout = old_stdout
    return exit_code, captured

  def test_run_parallel_uses_workers(self):
    """LLMTOOLS-BG-0001-TC-01: run phase processes pages concurrently up to --workers."""
    self.tc_id = "LLMTOOLS-BG-0001-TC-01"
    self._prepare_pages(4)
    probe = ConcurrencyProbe(target_active=4, wait_seconds=2.0)
    self.script.process_single_image = self._probe_process(probe)

    exit_code, captured = self._run_captured({"workers": 4})
    self.assertEqual(exit_code, 0, captured)
    self.assertEqual(probe.max_active, 4, f"max overlapping pages: {probe.max_active}")
    self.assertEqual(sorted(set(probe.worker_ids)), [0, 1, 2, 3])
    assert_guard(captured.splitlines(), "pages_transcribed", "OK", expected=4, actual=4)

  def test_run_parallel_respects_worker_limit(self):
    """LLMTOOLS-BG-0001-TC-02: run phase never runs more pages at once than --workers."""
    self.tc_id = "LLMTOOLS-BG-0001-TC-02"
    self._prepare_pages(6)
    probe = ConcurrencyProbe(target_active=2, wait_seconds=1.0)
    self.script.process_single_image = self._probe_process(probe)

    exit_code, captured = self._run_captured({"workers": 2})
    self.assertEqual(exit_code, 0, captured)
    self.assertEqual(probe.max_active, 2, f"max overlapping pages: {probe.max_active}")
    self.assertEqual(sorted(probe.file_indexes), [1, 2, 3, 4, 5, 6])

  def test_run_parallel_keeps_page_mapping(self):
    """LLMTOOLS-BG-0001-TC-03: page_NNN.md holds the transcription of page NNN when pages finish out of order."""
    self.tc_id = "LLMTOOLS-BG-0001-TC-03"
    page_md_folder = self.working / "_agentwork" / "transcribe_report"
    self._prepare_pages(5)
    probe = ConcurrencyProbe(target_active=5, wait_seconds=2.0)
    delays = {1: 0.25, 2: 0.2, 3: 0.15, 4: 0.1, 5: 0.05}
    self.script.process_single_image = self._probe_process(probe, delays=delays)

    exit_code, captured = self._run_captured({"workers": 5})
    self.assertEqual(exit_code, 0, captured)
    for i in range(1, 6):
      page_text = (page_md_folder / f"page_{i:03d}.md").read_text(encoding="utf-8")
      self.assertEqual(page_text, f"text of report_page{i:03d}.jpg")

  def test_run_parallel_worker_exception_marks_page_failed(self):
    """LLMTOOLS-BG-0001-TC-04: an exception in one page worker fails that page only; other pages are written."""
    self.tc_id = "LLMTOOLS-BG-0001-TC-04"
    page_md_folder = self.working / "_agentwork" / "transcribe_report"
    self._prepare_pages(3)
    probe = ConcurrencyProbe(target_active=3, wait_seconds=2.0)
    self.script.process_single_image = self._probe_process(probe, crash_pages={2})

    exit_code, captured = self._run_captured({"workers": 3})
    self.assertEqual(exit_code, 1, captured)
    lines = captured.splitlines()
    assert_guard(lines, "pages_transcribed", "FAIL", expected=3, actual=2)
    assert_guard(lines, "quality_scored", "FAIL", failed_pages=1, pages="page_002")
    assert_result(lines, passed=False)
    self.assertTrue((page_md_folder / "page_001.md").exists())
    self.assertTrue((page_md_folder / "page_003.md").exists())

  def test_run_parallel_failed_pages_sorted(self):
    """LLMTOOLS-BG-0001-TC-05: quality_scored lists failed pages in page order, not completion order."""
    self.tc_id = "LLMTOOLS-BG-0001-TC-05"
    self._prepare_pages(4)
    probe = ConcurrencyProbe(target_active=4, wait_seconds=2.0)
    scores = {1: 4.0, 3: 4.0}
    delays = {1: 0.3, 3: 0.05}
    self.script.process_single_image = self._probe_process(probe, scores=scores, delays=delays)

    exit_code, captured = self._run_captured({"workers": 4})
    self.assertEqual(exit_code, 1, captured)
    assert_guard(captured.splitlines(), "quality_scored", "FAIL", failed_pages=2, pages="page_001,page_003")

  def test_run_parallel_all_pages_skipped(self):
    """LLMTOOLS-BG-0001-TC-06: run phase passes without starting workers when all pages already exist."""
    self.tc_id = "LLMTOOLS-BG-0001-TC-06"
    page_md_folder = self.working / "_agentwork" / "transcribe_report"
    page_md_folder.mkdir(parents=True)
    for i in range(1, 3):
      (page_md_folder / f"page_{i:03d}.md").write_text(f"existing page {i}", encoding="utf-8")
    self._prepare_pages(2)
    probe = ConcurrencyProbe(target_active=1, wait_seconds=0.0)
    self.script.process_single_image = self._probe_process(probe)

    exit_code, captured = self._run_captured({"workers": 48})
    self.assertEqual(exit_code, 0, captured)
    self.assertEqual(probe.file_indexes, [])
    assert_guard(captured.splitlines(), "pages_transcribed", "OK", expected=2, actual=2)


class TestImageSplitting(unittest.TestCase):

  def setUp(self):
    self.fixture = make_fixture_folder(self._testMethodName)
    self.input_file = self.fixture / "sample.png"
    self.parts_folder = self.fixture / "parts"

  def tearDown(self):
    remove_fixture_folder(self.fixture)

  def run_splitter(self, extra_args=None):
    args = ["--input-file", str(self.input_file), "--output-folder", str(self.parts_folder)]
    if extra_args:
      args.extend(extra_args)
    return run_script(SPLIT_SCRIPT, args, self.fixture)

  def test_tc_029_split_leaves_image_at_threshold_unchanged(self):
    """TC-29: an image exactly 6000 px high is returned unchanged."""
    self.tc_id = "TC-29"
    self.input_file = self.fixture / "sample.jpg"
    Image.new("RGB", (12, 6000), "white").save(self.input_file)
    original_bytes = self.input_file.read_bytes()

    return_code, lines, stderr = self.run_splitter()

    self.assertEqual(return_code, 0, stderr)
    self.assertEqual(self.input_file.read_bytes(), original_bytes)
    self.assertFalse(self.parts_folder.exists())
    assert_guard(lines, "input_found", "OK", width=12, height=6000)
    assert_guard(lines, "parts_created", "OK", expected=1, actual=1, split=False)
    assert_result(lines, passed=True, output=str(self.input_file))

  def test_tc_030_split_creates_ordered_overlapping_parts(self):
    """TC-30: a tall image produces ordered 6000 px parts with 200 px overlap."""
    self.tc_id = "TC-30"
    Image.new("RGB", (12, 12001), "white").save(self.input_file)

    return_code, lines, stderr = self.run_splitter()

    self.assertEqual(return_code, 0, stderr)
    part_files = sorted(self.parts_folder.glob("sample_part_*.png"))
    self.assertEqual([path.name for path in part_files], ["sample_part_001.png", "sample_part_002.png", "sample_part_003.png"])
    with Image.open(self.input_file) as source:
      with Image.open(part_files[0]) as first, Image.open(part_files[1]) as second, Image.open(part_files[2]) as third:
        self.assertEqual([first.height, second.height, third.height], [6000, 6000, 401])
        self.assertEqual(first.crop((0, 5800, 12, 6000)).tobytes(), second.crop((0, 0, 12, 200)).tobytes())
        self.assertEqual(source.crop((0, 5800, 12, 11800)).tobytes(), second.tobytes())
        self.assertEqual(source.crop((0, 11600, 12, 12001)).tobytes(), third.tobytes())
    assert_guard(lines, "parts_created", "OK", expected=3, actual=3, split=True)
    assert_result(lines, passed=True, output=str(self.parts_folder))

  def test_tc_031_split_removes_stale_parts_on_retry(self):
    """TC-31: regeneration removes only stale numbered parts from the same source image."""
    self.tc_id = "TC-31"
    self.input_file = self.fixture / "sample.jpg"
    Image.new("RGB", (12, 6001), "white").save(self.input_file)
    self.parts_folder.mkdir()
    stale_part = self.parts_folder / "sample_part_999.jpg"
    unrelated_file = self.parts_folder / "sample_part_notes.jpg"
    Image.new("RGB", (12, 10), "white").save(stale_part)
    Image.new("RGB", (12, 10), "white").save(unrelated_file)

    return_code, lines, stderr = self.run_splitter()

    self.assertEqual(return_code, 0, stderr)
    self.assertFalse(stale_part.exists())
    self.assertTrue(unrelated_file.exists())
    self.assertEqual(len(list(self.parts_folder.glob("sample_part_[0-9][0-9][0-9].jpg"))), 2)
    assert_guard(lines, "parts_created", "OK", expected=2, actual=2, split=True)

  def test_tc_032_split_rejects_invalid_overlap(self):
    """TC-32: overlap equal to part height fails before image processing."""
    self.tc_id = "TC-32"
    Image.new("RGB", (12, 6001), "white").save(self.input_file)

    return_code, lines, stderr = self.run_splitter(["--overlap", "6000"])

    self.assertEqual(return_code, 1, stderr)
    assert_guard(lines, "parameters_valid", "FAIL", reason="overlap_must_be_less_than_part_height")
    assert_result(lines, passed=False)

  def test_tc_033_split_reports_missing_input(self):
    """TC-33: a missing input file fails input_found without creating parts."""
    self.tc_id = "TC-33"

    return_code, lines, stderr = self.run_splitter()

    self.assertEqual(return_code, 1, stderr)
    self.assertFalse(self.parts_folder.exists())
    assert_guard(lines, "input_found", "FAIL", reason="file_not_found", path=str(self.input_file))
    assert_result(lines, passed=False)


if __name__ == "__main__":
  run_unittest_main("Transcription Tests")
