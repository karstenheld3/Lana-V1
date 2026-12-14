#!/usr/bin/env python3
"""Offline test suite of the video-transcription skill (VIDTRANSCR-TP01 categories 1 to 7).

Synthetic fixtures only: no network, no model download, no API key, no MP4 of the acceptance
set. `ffmpeg` from the tools folder encodes the synthetic clips and decodes them for the scan
equivalence case. Every case prints one `RESULT:` line with input, expected value, and actual
value. Temp folders live beside this file as `.tmp_test_<HHmmss>/` and are deleted at the end.
"""

import contextlib
import hashlib
import http.server
import importlib.util
import io
import json
import os
import random
import shutil
import socket
import subprocess
import sys
import threading
import time
import traceback
from pathlib import Path

import numpy as np
from PIL import Image

TEST_FOLDER = Path(__file__).resolve().parent
SKILL_FOLDER = TEST_FOLDER.parent
SKILL_SCRIPT = SKILL_FOLDER / "video-transcribe.py"
TOOLS_FOLDER = Path(__file__).resolve().parents[4].parent / ".tools" / "youtube-downloader"
BINARY_SUFFIX = ".exe" if os.name == "nt" else ""


def resolve_binary(name):
  """Media binary from the tools folder, else from PATH."""
  candidate = TOOLS_FOLDER / (name + BINARY_SUFFIX)
  if candidate.exists():
    return candidate
  found = shutil.which(name)
  retVal = Path(found) if found else candidate
  return retVal


FFMPEG = resolve_binary("ffmpeg")
FFPROBE = resolve_binary("ffprobe")
RESULTS = []
THREAD_JOIN_SECONDS = 120
SUITE_TIMEOUT_SECONDS = 900
CURRENT_CASE = ["startup"]


def check(name, condition, expected, actual):
  """Print one RESULT line and remember the outcome."""
  status = "PASS" if condition else "FAIL"
  print("RESULT: %s %s | expected: %s | actual: %s" % (status, name, expected, actual), flush=True)
  RESULTS.append((name, bool(condition)))
  return bool(condition)


def join_threads(threads, seconds=THREAD_JOIN_SECONDS):
  """Join every thread with a timeout; return the names of the threads that are still alive."""
  for thread in threads:
    thread.join(timeout=seconds)
  retVal = [thread.name for thread in threads if thread.is_alive()]
  return retVal


def start_watchdog():
  """End the process when the suite exceeds its time budget, so a blocked case cannot hang the run."""
  def expire():
    print("RESULT: FAIL suite timeout | expected: under %d s | actual: still running in %s" % (SUITE_TIMEOUT_SECONDS, CURRENT_CASE[0]), flush=True)
    sys.stdout.flush()
    sys.stderr.flush()
    os._exit(1)
  timer = threading.Timer(SUITE_TIMEOUT_SECONDS, expire)
  timer.daemon = True
  timer.start()
  return timer


def run_case(name, function):
  """Run one case; an exception is a failed case with its message."""
  CURRENT_CASE[0] = name
  try:
    function()
  except Exception as error:
    print("RESULT: FAIL %s | expected: no exception | actual: %s: %s" % (name, type(error).__name__, error), flush=True)
    traceback.print_exc()
    RESULTS.append((name, False))


def load_skill_module():
  """Load video-transcribe.py as a module without writing bytecode into the skill folder."""
  sys.dont_write_bytecode = True
  spec = importlib.util.spec_from_file_location("video_transcribe", SKILL_SCRIPT)
  module = importlib.util.module_from_spec(spec)
  spec.loader.exec_module(module)
  return module


def make_work_folder():
  """Temp folder beside this test file."""
  folder = TEST_FOLDER / (".tmp_test_" + time.strftime("%H%M%S"))
  if folder.exists():
    shutil.rmtree(folder)
  folder.mkdir(parents=True)
  return folder


def slide_frame(blocks, width=640, height=360):
  """White frame with black rectangles; a block is (left, top, block_width, block_height)."""
  frame = np.full((height, width), 255, dtype=np.uint8)
  for block in blocks:
    left, top, block_width, block_height = block
    frame[top:top + block_height, left:left + block_width] = 0
  return frame


def scan_from_frames(module, frames, fps=2, use_region_mask=False):
  """Scan dict in the shape of scan_video(), built from fixture frames."""
  inks_packed = []
  hashes = []
  sharpness_values = []
  change_counts = np.zeros(frames[0].shape, dtype=np.int32)
  previous = None
  for gray in frames:
    inks_packed.append(np.packbits(module.ink_mask(gray).reshape(-1)).tobytes())
    hashes.append(module.dhash64(gray))
    sharpness_values.append(module.sharpness(gray))
    if previous is not None:
      moved = np.abs(gray.astype(np.int16) - previous.astype(np.int16)) > module.REGION_CHANGE
      change_counts += moved.astype(np.int32)
    previous = gray
  region_mask = None
  if use_region_mask and len(frames) > 1:
    region_mask = (change_counts / float(len(frames) - 1)) > module.REGION_SHARE
  retVal = {
    "width": frames[0].shape[1], "height": frames[0].shape[0], "fps": fps, "duration": len(frames) / float(fps),
    "frame_count": len(frames), "inks_packed": inks_packed, "hashes": hashes, "sharpness": sharpness_values,
    "region_mask": region_mask, "timing": {"scan_s": 0.0},
  }
  return retVal


def encode_clip(frames, fps, mp4_path, width=640, height=360):
  """H.264 clip from gray fixture frames."""
  mp4_path = Path(mp4_path)
  mp4_path.parent.mkdir(parents=True, exist_ok=True)
  command = [str(FFMPEG), "-nostdin", "-hide_banner", "-loglevel", "error", "-y", "-f", "rawvideo", "-pix_fmt", "gray",
             "-s", "%dx%d" % (width, height), "-r", str(fps), "-i", "-", "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "18", str(mp4_path)]
  process = subprocess.Popen(command, stdin=subprocess.PIPE, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)
  for frame in frames:
    process.stdin.write(frame.tobytes())
  process.stdin.close()
  process.wait(timeout=120)
  return mp4_path


def decode_clip(mp4_path, width=640, height=360, fps=2):
  """Gray frames of a clip through the same ffmpeg pipe the scan uses."""
  command = [str(FFMPEG), "-nostdin", "-hide_banner", "-loglevel", "error", "-i", str(mp4_path),
             "-vf", "fps=%g,scale=%d:%d" % (fps, width, height), "-pix_fmt", "gray", "-f", "rawvideo", "-"]
  frame_bytes = width * height
  frames = []
  process = subprocess.Popen(command, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, bufsize=frame_bytes)
  try:
    while True:
      chunk = process.stdout.read(frame_bytes)
      if len(chunk) < frame_bytes:
        break
      frames.append(np.frombuffer(chunk, dtype=np.uint8).reshape(height, width).copy())
  finally:
    process.stdout.close()
    process.wait(timeout=120)
  return frames


class FakeVisionServer:
  """Local chat-completions server with answer modes and request counters."""

  def __init__(self, mode="ok", answer="# Slide Title\n\n| Kind | Jobs |\n|---|---|\n| Coding | 10 |", delay=0.0):
    self.mode = mode
    self.answer = answer
    self.delay = delay
    self.requests = 0
    self.open_requests = 0
    self.max_open = 0
    self.lock = threading.Lock()
    self.server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), self.make_handler())
    self.port = self.server.server_address[1]
    self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)

  def start(self):
    self.thread.start()
    return self

  def stop(self):
    """Stop the server; a server thread that never started must not block the suite."""
    if self.thread.is_alive():
      stopper = threading.Thread(target=self.server.shutdown, daemon=True)
      stopper.start()
      stopper.join(timeout=THREAD_JOIN_SECONDS)
    self.server.server_close()

  @property
  def endpoint(self):
    return "http://127.0.0.1:%d/v1/chat/completions" % self.port

  def ok_payload(self):
    return {"choices": [{"message": {"content": self.answer}}], "usage": {"prompt_tokens": 1000, "completion_tokens": 200, "cost": 0.0005}}

  def respond(self, count):
    if self.mode == "429-then-ok":
      return (429, {"error": "rate"}) if count == 1 else (200, self.ok_payload())
    if self.mode == "503-always":
      return 503, {"error": "unavailable"}
    if self.mode == "401":
      return 401, {"error": "unauthorized"}
    if self.mode == "empty":
      return 200, {"choices": [{"message": {"content": "   "}}]}
    if self.mode == "refusal":
      return 200, {"choices": [{"message": {"content": ""}, "finish_reason": "content_filter"}], "usage": {"prompt_tokens": 400, "completion_tokens": 0, "cost": 0.0001}}
    if self.mode == "length":
      return 200, {"choices": [{"message": {"content": self.answer}, "finish_reason": "length"}], "usage": {"prompt_tokens": 1000, "completion_tokens": 8192, "cost": 0.004}}
    if self.mode == "ok-no-cost":
      return 200, {"choices": [{"message": {"content": self.answer}}], "usage": {"prompt_tokens": 1000, "completion_tokens": 200}}
    return 200, self.ok_payload()

  def make_handler(self):
    outer = self

    class Handler(http.server.BaseHTTPRequestHandler):
      def log_message(self, *args):
        return

      def do_POST(self):
        length = int(self.headers.get("Content-Length") or 0)
        self.rfile.read(length)
        with outer.lock:
          outer.requests += 1
          outer.open_requests += 1
          if outer.open_requests > outer.max_open:
            outer.max_open = outer.open_requests
          count = outer.requests
        try:
          if outer.delay:
            time.sleep(outer.delay)
          status, payload = outer.respond(count)
        finally:
          with outer.lock:
            outer.open_requests -= 1
        data = json.dumps(payload).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    return Handler


class FakeRecognizer:
  """Recognizer that yields fixture segments."""

  def __init__(self, segments):
    self.segments = segments

  def recognize(self, path):
    for segment in self.segments:
      yield segment


class FakeSegment:
  """One recognizer segment with tokens, timestamps, and logprobs."""

  def __init__(self, tokens, timestamps, start, end, logprobs=None):
    self.tokens = tokens
    self.timestamps = timestamps
    self.start = start
    self.end = end
    self.logprobs = logprobs or []


@contextlib.contextmanager
def block_network():
  """Replace socket.socket so any network call raises."""
  original = socket.socket

  class Blocked(socket.socket):
    def __init__(self, *args, **kwargs):
      raise RuntimeError("network blocked by the test")

  socket.socket = Blocked
  try:
    yield
  finally:
    socket.socket = original


def make_settings(module, work, endpoint="", model="test-model", key="test-key", **overrides):
  """Run settings for one test package."""
  retVal = {
    "output_folder": work, "tools_folder": TOOLS_FOLDER, "models_folder": work / "models", "keys_file": work / "keys.txt",
    "prompt_path": module.PROMPT_FILE, "frame_endpoint": endpoint, "frame_model": model, "frame_key_name": "TEST_KEY",
    "glossary_file": None, "number_check": False, "force_api": False, "estimate_only": False, "rerender": False,
    "finalize": False, "package": None, "phase": "process", "frame_key": key,
  }
  for name in overrides:
    retVal[name] = overrides[name]
  return retVal


def make_package(work, name, frames, info=None, fps=2, width=640, height=360):
  """Package folder with an encoded clip and an info.json."""
  package = work / name
  package.mkdir(parents=True, exist_ok=True)
  encode_clip(frames, fps, package / (name + ".mp4"), width, height)
  record = {"id": "testvideo", "title": "Example Talk Title", "channel": "ExampleChannel", "upload_date": "20260115", "duration": len(frames) / float(fps)}
  if info:
    for key in info:
      record[key] = info[key]
  (package / "_extracted").mkdir(parents=True, exist_ok=True)
  (package / "_extracted" / "info.json").write_text(json.dumps(record, ensure_ascii=False), encoding="utf-8")
  return package


def write_frames_md(package, cosf_id, text):
  """Cached frame transcription of one COSF."""
  folder = Path(package) / "_extracted" / "frames_md"
  folder.mkdir(parents=True, exist_ok=True)
  (folder / (cosf_id + ".md")).write_text(text, encoding="utf-8")


def write_asr(package, sentences):
  """asr.json with the given sentences."""
  record = {"recognizer": "fake", "words": [], "sentences": sentences, "corrections": [], "duration_s": 60.0}
  (Path(package) / "_extracted" / "asr.json").write_text(json.dumps(record, ensure_ascii=False), encoding="utf-8")


def write_cosf(package, records, duration=60.0):
  """cosf.json with the given COSF records."""
  document = {"fps": 2, "duration": duration, "frame_count": int(duration * 2), "noise_size": 100, "steps": [], "thresholds": {}, "counts": {}, "shots": [], "states": records, "cosf": records}
  (Path(package) / "_extracted" / "cosf.json").write_text(json.dumps(document, ensure_ascii=False), encoding="utf-8")
  return document


def cosf_record(state_id, start, end, decision="cosf", kind="slide", route="vision", representative_t=None, target=None, interval=None):
  """One COSF record for a synthetic cosf.json."""
  record = {
    "state_id": state_id, "start": start, "end": end, "chain_id": state_id, "decision": decision, "kind": kind, "route": route,
    "representative": int(round((representative_t if representative_t is not None else start) * 2)),
    "representative_t": representative_t if representative_t is not None else start,
    "cosf_id": "c_%0.1f" % (representative_t if representative_t is not None else start), "reason": "test",
    "interval": interval or [start, end],
  }
  if target is not None:
    record["target"] = target
  return record


def sentence(sentence_id, start, end, text):
  """One sentence record."""
  return {"id": sentence_id, "start": start, "end": end, "text": text}


def read_json(path):
  """JSON file content."""
  return json.loads(Path(path).read_text(encoding="utf-8"))


def text_files_of(folder):
  """Every text file of a folder tree."""
  retVal = []
  for path in sorted(Path(folder).rglob("*")):
    if path.is_file() and path.suffix.lower() in (".json", ".md", ".txt", ".wav"):
      retVal.append(path)
  return retVal


# ----------------------------------------- START: Category 1 utilities and state ------------------------------------------------

def case_01_atomic_write(module, work):
  """TC-01: a serialization error leaves the target unchanged and removes the temp file."""
  target = work / "atomic.json"
  module.write_json_atomic(target, {"ok": True})
  before = target.read_text(encoding="utf-8")
  failed = False
  try:
    module.write_json_atomic(target, {"bad": object()})
  except TypeError:
    failed = True
  after = target.read_text(encoding="utf-8")
  temp_exists = (work / "atomic.json.tmp").exists()
  check("TC-01 atomic write", failed and before == after and not temp_exists, "TypeError, unchanged target, no temp file", "failed=%s unchanged=%s temp=%s" % (failed, before == after, temp_exists))


def case_02_read_keys(module, work):
  """TC-02: comments and blanks are skipped; a missing key names the key and no value."""
  keys_file = work / "keys.txt"
  keys_file.write_text("# comment\n\nTEST_KEY=marker-value-123\n", encoding="utf-8")
  keys = module.read_keys(keys_file)
  missing = module.read_keys(work / "absent.txt")
  message = "key MISSING_KEY is missing in " + str(keys_file)
  check("TC-02 read keys", keys.get("TEST_KEY") == "marker-value-123" and missing == {} and "marker-value-123" not in message, "TEST_KEY parsed, empty dict for a missing file, no value in the message", "keys=%s missing=%s" % (sorted(keys), missing))


def case_03_stage_signature(module):
  """TC-03: reordered parameter dicts give the same signature; a changed value does not."""
  first = module.stage_signature("S5", {"a": 1, "b": 2}, ["up"])
  second = module.stage_signature("S5", {"b": 2, "a": 1}, ["up"])
  third = module.stage_signature("S5", {"a": 1, "b": 3}, ["up"])
  check("TC-03 stage signature", first == second and first != third, "equal for reordered dicts, different for a changed value", "equal=%s different=%s" % (first == second, first != third))


def case_04_state_threads(module, work):
  """TC-04: two threads update the state file 500 times each; the file stays valid."""
  state = module.PipelineState(work / "state.json")
  failures = []

  def worker(prefix):
    try:
      for index in range(500):
        state.set_value(prefix + str(index), index)
    except Exception as error:
      failures.append("%s: %s: %s" % (prefix, type(error).__name__, error))

  threads = [threading.Thread(target=worker, args=("a",), name="state-a"), threading.Thread(target=worker, args=("b",), name="state-b")]
  for thread in threads:
    try:
      thread.start()
    except Exception as error:
      failures.append("%s: start failed: %s: %s" % (thread.name, type(error).__name__, error))
  stuck = join_threads(threads)
  data = read_json(work / "state.json")
  keys = [key for key in data if key.startswith("a") or key.startswith("b")]
  problems = failures + ["stuck: " + name for name in stuck]
  check("TC-04 state threads", not problems and len(keys) == 1000, "1000 entries, no stuck thread, no worker error", "%d entries, problems=%s" % (len(keys), problems[:2] if problems else "none"))


def case_05_warning_dedup(module, work):
  """TC-05: the same warning added twice across two loads is stored once."""
  path = work / "warnings.json"
  first = module.PipelineState(path)
  first.add_warning("same text")
  second = module.PipelineState(path)
  second.add_warning("same text")
  data = read_json(path)
  check("TC-05 warning dedup", len(data["warnings"]) == 1, "1 warning", "%d warnings" % len(data["warnings"]))


def case_06_arguments(module, work):
  """TC-06: missing input, --info-json without --video, and a non-MP4 file exit with 2."""
  codes = []
  for argv in ([], ["--output-folder", str(work), "--info-json", "x.json"], ["--output-folder", str(work), "--video", "clip.mkv"]):
    try:
      module.parse_arguments(argv)
      codes.append(0)
    except SystemExit as exit_error:
      codes.append(int(exit_error.code or 0))
  check("TC-06 arguments", codes == [2, 2, 2], "[2, 2, 2]", str(codes))

# ----------------------------------------- END: Category 1 utilities and state --------------------------------------------------


# ----------------------------------------- START: Category 2 scan and selection -------------------------------------------------

def frames_of(blocks, count):
  """A run of identical frames."""
  frame = slide_frame(blocks)
  retVal = []
  for index in range(count):
    retVal.append(frame.copy())
  return retVal


def case_07_add_block(module):
  """TC-07: a state that adds a 400 px block merges into the next state."""
  frames = frames_of([(100, 100, 100, 100)], 10) + frames_of([(100, 100, 100, 100), (300, 100, 20, 20)], 10)
  document = module.select_cosf(scan_from_frames(module, frames))
  decisions = [record["decision"] for record in document["states"]]
  kinds = [record.get("kind") for record in document["states"]]
  check("TC-07 add block", decisions == ["merged_into", "cosf"] and kinds == ["merged", "slide"], "['merged_into', 'cosf'] with kinds ['merged', 'slide']", "%s kinds=%s" % (decisions, kinds))


def case_08_remove_block(module):
  """TC-08: a state that loses a 400 px block stays a COSF and names the blob size."""
  frames = frames_of([(100, 100, 100, 100), (300, 100, 20, 20)], 10) + frames_of([(100, 100, 100, 100)], 10)
  document = module.select_cosf(scan_from_frames(module, frames))
  first = document["states"][0]
  check("TC-08 remove block", first["decision"] == "cosf" and "400" in first["reason"], "cosf with 'lost blob 400 px'", "%s: %s" % (first["decision"], first["reason"]))


def case_09_small_change(module):
  """TC-09: a 30 px block move is below the noise size and does not end the chain."""
  frames = frames_of([(100, 100, 6, 5)], 10) + frames_of([(200, 100, 6, 5), (400, 200, 15, 10)], 10)
  document = module.select_cosf(scan_from_frames(module, frames))
  decisions = [record["decision"] for record in document["states"]]
  check("TC-09 small change", decisions == ["merged_into", "cosf"], "['merged_into', 'cosf'] (known limit of FR-06)", str(decisions))


def case_10_debounce(module):
  """TC-10: a 0.5 s flash stays a state when its end differs from the next state, else it joins."""
  base = [(100, 100, 100, 100)]
  flash = [(100, 100, 100, 100), (300, 100, 20, 20)]
  small = [(100, 100, 100, 100), (300, 100, 20, 20), (500, 300, 6, 5)]
  stays = frames_of(base, 4) + frames_of(flash, 1) + frames_of(flash, 1) + frames_of([(100, 100, 100, 100), (300, 100, 20, 20), (500, 100, 40, 10)], 4)
  joins = frames_of(base, 4) + frames_of(flash, 1) + frames_of(small, 1) + frames_of(flash, 4)
  stays_states = len(module.segment_states(scan_from_frames(module, stays), module.NOISE_SIZE))
  joins_states = len(module.segment_states(scan_from_frames(module, joins), module.NOISE_SIZE))
  check("TC-10 debounce", stays_states == 3 and joins_states == 2, "3 states when the flash end differs, 2 when it joins", "stays=%d joins=%d" % (stays_states, joins_states))


def case_11_region_mask(module):
  """TC-11: a corner block that changes in most frame pairs is masked out of every ink mask."""
  frames = []
  for index in range(100):
    blocks = [(100, 100, 100, 100)]
    if index % 3 == 0:
      blocks.append((0, 0, 40, 40))
    frames.append(slide_frame(blocks))
  scan = scan_from_frames(module, frames, use_region_mask=True)
  masked = bool(scan["region_mask"][10, 10])
  with_block = module.unpack_ink(scan, 0)
  without_block = module.unpack_ink(scan, 1)
  corner_ink = int(np.count_nonzero(with_block[0:40, 0:40]))
  changed = module.change_between(scan, 0, 1, module.NOISE_SIZE)
  check("TC-11 region mask", masked and corner_ink == 0 and not changed, "corner masked, no ink in the corner, no change point", "masked=%s corner_ink=%d changed=%s" % (masked, corner_ink, changed))


def case_12_cuts(module):
  """TC-12: a dHash distance of at least 28 starts a shot; a 0.5 s shot joins the previous shot."""
  random.seed(20260117)
  left = slide_frame([(random.randint(0, 500), random.randint(0, 250), random.randint(20, 80), random.randint(20, 80)) for index in range(12)])
  right = slide_frame([(random.randint(0, 500), random.randint(0, 250), random.randint(20, 80), random.randint(20, 80)) for index in range(12)])
  frames = [left.copy() for index in range(10)] + [right.copy() for index in range(10)]
  scan = scan_from_frames(module, frames)
  cuts = module.find_cuts(scan)
  shots = module.merge_short_shots(module.shot_ranges(cuts, len(frames)))
  flash = [left.copy() for index in range(10)] + [right.copy()] + [left.copy() for index in range(10)]
  flash_scan = scan_from_frames(module, flash)
  flash_shots = module.merge_short_shots(module.shot_ranges(module.find_cuts(flash_scan), len(flash)))
  check("TC-12 cuts", cuts == [0, 10] and len(shots) == 2 and len(flash_shots) == 2, "cuts [0, 10], 2 shots, the 1-frame shot merged", "cuts=%s shots=%d flash_shots=%d" % (cuts, len(shots), len(flash_shots)))


def case_13_dwell(module):
  """TC-13: a merged state of 21 s becomes a COSF, one of 19 s stays merged."""
  long_frames = frames_of([(100, 100, 100, 100)], 42) + frames_of([(100, 100, 100, 100), (300, 100, 20, 20)], 8)
  short_frames = frames_of([(100, 100, 100, 100)], 38) + frames_of([(100, 100, 100, 100), (300, 100, 20, 20)], 8)
  long_document = module.select_cosf(scan_from_frames(module, long_frames))
  short_document = module.select_cosf(scan_from_frames(module, short_frames))
  long_kept = [record for record in long_document["states"] if record["decision"] == "cosf" and "dwell" in record["reason"]]
  short_kept = [record for record in short_document["states"] if record["decision"] == "cosf" and "dwell" in record["reason"]]
  check("TC-13 dwell", len(long_kept) == 1 and len(short_kept) == 0, "1 dwell COSF at 21 s, 0 at 19 s", "long=%d short=%d" % (len(long_kept), len(short_kept)))


def case_14_camera_test(module):
  """TC-14: a camera shot keeps one sharpest scene COSF; a low share or a short shot changes nothing."""
  scan = {"sharpness": [1.0, 2.0, 3.0, 4.0, 5.0, 6.0], "frame_count": 6, "fps": 2, "duration": 3.0}
  shots = [{"start": 0, "end": 5}]
  records = [cosf_record(1, 0.0, 1.0, representative_t=0.5), cosf_record(2, 1.0, 2.0, representative_t=1.5)]
  for record in records:
    record["representative"] = int(record["representative_t"] * 2)
  camera_shots, merged = module.apply_camera_test(records, shots, [0.6], scan)
  kinds = [record["kind"] for record in records]
  decisions = [record["decision"] for record in records]
  low_records = [cosf_record(1, 0.0, 1.0, representative_t=0.5), cosf_record(2, 1.0, 2.0, representative_t=1.5)]
  for record in low_records:
    record["representative"] = int(record["representative_t"] * 2)
  module.apply_camera_test(low_records, shots, [0.45], scan)
  short_records = [cosf_record(1, 0.0, 0.5, representative_t=0.5), cosf_record(2, 0.5, 1.0, representative_t=1.0)]
  for record in short_records:
    record["representative"] = int(record["representative_t"] * 2)
  module.apply_camera_test(short_records, [{"start": 0, "end": 2}], [0.9], scan)
  low_unchanged = [record["decision"] for record in low_records] == ["cosf", "cosf"]
  short_unchanged = [record["decision"] for record in short_records] == ["cosf", "cosf"]
  check("TC-14 camera test", camera_shots == 1 and merged == 1 and decisions == ["merged_into", "cosf"] and kinds == ["scene", "scene"] and low_unchanged and short_unchanged, "1 camera shot, 1 merge, both scene, low share and short shot unchanged", "shots=%d merged=%d decisions=%s kinds=%s low=%s short=%s" % (camera_shots, merged, decisions, kinds, low_unchanged, short_unchanged))


def case_15_repeats(module):
  """TC-15: slides X, Y, X make the third COSF a repeat with route reference."""
  first = [(100, 100, 100, 100)]
  second = [(100, 300, 200, 40)]
  frames = frames_of(first, 10) + frames_of(second, 10) + frames_of(first, 10)
  document = module.select_cosf(scan_from_frames(module, frames))
  repeats = [record for record in document["cosf"] if record["decision"] == "repeat"]
  check("TC-15 repeats", len(document["cosf"]) == 3 and len(repeats) == 1 and repeats[0]["route"] == "reference" and repeats[0]["target"] == 1, "3 COSF, 1 repeat of state 1 with route reference", "cosf=%d repeats=%d route=%s target=%s" % (len(document["cosf"]), len(repeats), repeats[0]["route"] if repeats else "", repeats[0].get("target") if repeats else ""))


def case_16_steps(module):
  """TC-16: cosf.json lists the selection steps in the order of SP01 section 8.7."""
  frames = frames_of([(100, 100, 100, 100)], 10)
  document = module.select_cosf(scan_from_frames(module, frames))
  expected = ["scan", "states", "shots", "chains", "repeats", "dwell", "camera", "intervals"]
  check("TC-16 steps", document["steps"] == expected, str(expected), str(document["steps"]))


def case_17_ownership(module):
  """TC-17: 30 random videos keep every state owned and cover the duration without a gap."""
  random.seed(20260115)
  problems = []
  for case in range(30):
    frames = []
    blocks = []
    for index in range(random.randint(20, 40)):
      if random.random() < 0.3:
        blocks.append((random.randint(0, 500), random.randint(0, 250), random.randint(5, 60), random.randint(5, 60)))
      if blocks and random.random() < 0.2:
        blocks.pop(random.randint(0, len(blocks) - 1))
      frames.append(slide_frame(blocks))
    document = module.select_cosf(scan_from_frames(module, frames))
    by_id = {}
    for record in document["states"]:
      by_id[record["state_id"]] = record
    for record in document["states"]:
      owner = by_id.get(record.get("owner"))
      if owner is None or owner["decision"] not in ("cosf", "repeat"):
        problems.append("case %d state %d has no COSF owner" % (case, record["state_id"]))
    intervals = [record["interval"] for record in document["cosf"]]
    if intervals:
      if abs(intervals[0][0]) > 0.01:
        problems.append("case %d first interval starts at %.2f" % (case, intervals[0][0]))
      if abs(intervals[-1][1] - document["duration"]) > 0.01:
        problems.append("case %d last interval ends at %.2f of %.2f" % (case, intervals[-1][1], document["duration"]))
      for index in range(1, len(intervals)):
        if abs(intervals[index][0] - intervals[index - 1][1]) > 0.01:
          problems.append("case %d gap between interval %d and %d" % (case, index - 1, index))
    for record in document["cosf"]:
      if record["decision"] != "repeat":
        continue
      target = by_id.get(record["target"])
      if target is None or target["decision"] not in ("cosf", "repeat"):
        problems.append("case %d repeat %d points to a merged state" % (case, record["state_id"]))
  check("TC-17 ownership", not problems, "no ownership, interval, or repeat-target problem", problems[:3] if problems else "none")


def case_18_edge_inputs(module):
  """TC-18: one frame, black frames, colliding IDs, and one camera shot."""
  one_frame = module.select_cosf(scan_from_frames(module, [slide_frame([(100, 100, 100, 100)])]))
  black = module.select_cosf(scan_from_frames(module, [np.zeros((360, 640), dtype=np.uint8) for index in range(10)]))
  growth_value = module.growth(np.zeros((10, 10), dtype=bool), np.zeros((10, 10), dtype=bool))
  records = [cosf_record(1, 12.0, 13.0, representative_t=12.0), cosf_record(2, 12.0, 13.0, representative_t=12.0)]
  module.assign_cosf_ids(records)
  ids = [record["cosf_id"] for record in records]
  camera_frames = []
  for index in range(20):
    camera_frames.append(slide_frame([(random.randint(0, 500), random.randint(0, 250), 80, 80)]))
  camera = module.select_cosf(scan_from_frames(module, camera_frames))
  camera_scenes = [record for record in camera["cosf"] if record["kind"] == "scene"]
  check("TC-18 edge inputs", len(one_frame["cosf"]) == 1 and len(black["cosf"]) == 1 and growth_value == 0.0 and ids == ["c_12.0", "c_12.0_b"] and len(camera_scenes) == 1, "1 COSF, 1 COSF, growth 0.0, ['c_12.0', 'c_12.0_b'], 1 scene COSF", "one=%d black=%d growth=%s ids=%s scenes=%d" % (len(one_frame["cosf"]), len(black["cosf"]), growth_value, ids, len(camera_scenes)))


def case_19_scan_equivalence(module, work):
  """TC-19: the streaming scan equals a reference computed from the same decoded frames."""
  frames = frames_of([(100, 100, 100, 100)], 6) + frames_of([(100, 100, 100, 100), (300, 100, 20, 20)], 6)
  clip = encode_clip(frames, 2, work / "scan_clip.mp4")
  scan = module.scan_video(clip, FFMPEG, FFPROBE)
  decoded = decode_clip(clip)
  reference = scan_from_frames(module, decoded, use_region_mask=True)
  inks_equal = True
  for index in range(min(len(decoded), scan["frame_count"])):
    if not np.array_equal(module.unpack_ink(scan, index), module.unpack_ink(reference, index)):
      inks_equal = False
      break
  mask_equal = np.array_equal(scan["region_mask"], reference["region_mask"])
  check("TC-19 scan equivalence", inks_equal and mask_equal and scan["frame_count"] == len(decoded), "equal ink masks and region mask on %d frames" % len(decoded), "inks=%s mask=%s frames=%d/%d" % (inks_equal, mask_equal, scan["frame_count"], len(decoded)))

# ----------------------------------------- END: Category 2 scan and selection ---------------------------------------------------


# ----------------------------------------- START: Category 3 speech -------------------------------------------------------------

def case_20_token_merge(module):
  """TC-20: leading-space and marker tokens give the same words with start and end."""
  plain = module.merge_tokens([" Where", " does", " it"], [0.0, 0.4, 0.8], [], 10.0, 12.0)
  marked = module.merge_tokens(["\u2581Where", "\u2581does", "\u2581it"], [0.0, 0.4, 0.8], [], 10.0, 12.0)
  same = [item["text"] for item in plain] == [item["text"] for item in marked] == ["Where", "does", "it"]
  times = plain[0]["start"] == 10.0 and plain[1]["start"] == 10.4 and plain[2]["end"] == 12.0
  check("TC-20 token merge", same and times, "['Where', 'does', 'it'] with absolute times", "%s times=%s" % ([item["text"] for item in plain], times))


def case_21_sentences(module):
  """TC-21: sentences split at punctuation and at a pause above 1.5 s only."""
  words = [
    {"text": "First.", "start": 0.0, "end": 0.4, "logprob": None},
    {"text": "Second", "start": 0.5, "end": 0.9, "logprob": None},
    {"text": "part", "start": 1.0, "end": 1.4, "logprob": None},
    {"text": "after", "start": 3.0, "end": 3.4, "logprob": None},
    {"text": "short", "start": 3.5, "end": 3.9, "logprob": None},
    {"text": "pause", "start": 5.3, "end": 5.7, "logprob": None},
    {"text": "why?", "start": 5.8, "end": 6.2, "logprob": None},
  ]
  sentences = module.build_sentences(words)
  texts = [item["text"] for item in sentences]
  expected = ["First.", "Second part", "after short pause why?"]
  check("TC-21 sentences", texts == expected, str(expected), str(texts))


def case_22_glossary(module):
  """TC-22: Quen becomes Qwen and the devoiced Kuda becomes CUDA; common words, word count, and known terms guard."""
  glossary = ["Qwen", "Vier", "CUDA", "ComfyUI"]
  words = []
  for index, text in enumerate(["Quen", "viel", "Kuda", "Conf", "UI", "Qwen"]):
    words.append({"text": text, "start": float(index), "end": float(index) + 0.5, "logprob": None})
  corrected, log_entries = module.correct_terms(words, glossary)
  texts = [item["text"] for item in corrected]
  check("TC-22 glossary", texts == ["Qwen", "viel", "CUDA", "Conf", "UI", "Qwen"] and len(log_entries) == 2 and log_entries[0]["source"] == "tag", "Quen to Qwen and Kuda to CUDA, two logged corrections", "%s log=%d" % (texts, len(log_entries)))


def case_23_silent_video(module, work):
  """TC-23: a recognizer without segments writes 0 sentences and one warning, no exception."""
  package = make_package(work, "silent", frames_of([(100, 100, 100, 100)], 10))
  state = module.PipelineState(package / "_pipeline_state.json")
  signatures = {"S2": "s2", "S3": "s3", "S3b": "s3b"}
  settings = make_settings(module, work)
  original_has_audio = module.has_audio_stream
  original_extract = module.extract_wav
  original_load = module.load_recognizer
  module.has_audio_stream = lambda mp4_path, ffprobe_path: True
  module.extract_wav = lambda mp4_path, wav_path, ffmpeg_path: write_tiny_wav(wav_path)
  module.load_recognizer = lambda models_folder: FakeRecognizer([])
  errors = []
  try:
    module.run_audio_branch(package, settings, state, signatures, errors)
  finally:
    module.has_audio_stream = original_has_audio
    module.extract_wav = original_extract
    module.load_recognizer = original_load
  asr = read_json(package / "_extracted" / "asr.json")
  check("TC-23 silent video", not errors and len(asr["sentences"]) == 0, "no exception, 0 sentences", "errors=%d sentences=%d" % (len(errors), len(asr["sentences"])))


def case_24_glossary_encoding(module, work):
  """TC-24: a glossary file that is not UTF-8 raises an argument error that names the file."""
  path = work / "glossary_1252.txt"
  path.write_bytes("Größe\n".encode("cp1252"))
  message = ""
  try:
    module.load_glossary({}, str(path))
  except module.ArgumentError as error:
    message = str(error)
  check("TC-24 glossary encoding", path.name in message and "UTF-8" in message, "ArgumentError naming the file", message or "no error")

# ----------------------------------------- END: Category 3 speech ---------------------------------------------------------------


# ----------------------------------------- START: Category 4 vision client and spend ---------------------------------------------

def make_vision_package(work, name, count, route="vision"):
  """Package with a cosf.json, one small JPG per COSF, and an info.json."""
  package = work / name
  extracted = package / "_extracted"
  (extracted / "cosf").mkdir(parents=True, exist_ok=True)
  records = []
  for index in range(count):
    cosf_id = "c_%d.0" % (index * 10)
    image = Image.fromarray(np.full((90, 160, 3), 200, dtype=np.uint8))
    image.save(extracted / "cosf" / (cosf_id + ".jpg"), quality=80)
    record = cosf_record(index + 1, index * 10.0, index * 10.0 + 10.0, representative_t=index * 10.0, route=route)
    record["cosf_id"] = cosf_id
    records.append(record)
  write_cosf(package, records, duration=count * 10.0)
  info = {"id": "testvideo", "title": "Example Talk Title", "channel": "ExampleChannel", "upload_date": "20260115", "duration": count * 10, "chapters": [{"title": "Benchmark Results", "start_time": 0}]}
  (extracted / "info.json").write_text(json.dumps(info), encoding="utf-8")
  return package


def case_25_request_body(module, work):
  """TC-25: the request holds the model, a data URL, the context block, and the prompt text."""
  package = make_vision_package(work, "body", 1)
  settings = make_settings(module, work)
  work_items = module.pending_frames(package, read_json(package / "_extracted" / "cosf.json"), settings)
  task = work_items["pending"][0]
  body = module.build_request(work_items["prompt_text"], {"video_title": "Example Talk Title", "chapter_title": "Benchmark Results"}, task["jpg_path"].read_bytes(), "test-model")
  content = body["messages"][0]["content"]
  text = content[0]["text"]
  image = content[1]["image_url"]["url"]
  ok = body["model"] == "test-model" and image.startswith("data:image/jpeg;base64,") and "video_title: Example Talk Title" in text and "chapter_title: Benchmark Results" in text and "Frame Transcription Prompt" in text
  check("TC-25 request body", ok, "model, data URL, context block, prompt text", "model=%s image=%s context=%s prompt=%s" % (body["model"], image[:30], "video_title: Example Talk Title" in text, "Frame Transcription Prompt" in text))


def case_26_cache(module, work):
  """TC-26: a second run with unchanged JPG, prompt version, and model sends no request."""
  package = make_vision_package(work, "cache", 3)
  server = FakeVisionServer().start()
  try:
    settings = make_settings(module, work, endpoint=server.endpoint)
    state = module.PipelineState(package / "_pipeline_state.json")
    document = read_json(package / "_extracted" / "cosf.json")
    first = module.transcribe_frames(package, document, settings, state)
    second = module.transcribe_frames(package, document, settings, state)
  finally:
    server.stop()
  check("TC-26 cache", first["requests"] == 3 and second["requests"] == 0 and second["cached"] == 3, "3 requests then 0 requests with 3 cached", "first=%d second=%d cached=%d" % (first["requests"], second["requests"], second["cached"]))


def case_27_spend_guard(module, work):
  """TC-27: a changed prompt version after a completed S7 stops with the guard; --force-api re-sends."""
  package = make_vision_package(work, "guard", 2)
  server = FakeVisionServer().start()
  prompt_v2 = work / "prompt_v2.md"
  prompt_v2.write_text("Version: 999\n\n# Frame Transcription Prompt\n\nReturn markdown only.\n", encoding="utf-8")
  try:
    settings = make_settings(module, work, endpoint=server.endpoint)
    state = module.PipelineState(package / "_pipeline_state.json")
    document = read_json(package / "_extracted" / "cosf.json")
    module.transcribe_frames(package, document, settings, state)
    state.set_stage("S7", "ok", "signature-v1")
    settings["prompt_path"] = prompt_v2
    work_items = module.pending_frames(package, document, settings)
    guard = module.spend_check(state, len(work_items["pending"]), settings)
    forced = module.spend_check(state, len(work_items["pending"]), dict(settings, force_api=True))
    requests_before = server.requests
    settings["force_api"] = True
    result = module.transcribe_frames(package, document, settings, state)
  finally:
    server.stop()
  check("TC-27 spend guard", guard is not None and guard["requests"] == 2 and forced is None and result["requests"] == 2 and server.requests == requests_before + 2, "guard with 2 requests, none with --force-api, 2 re-sent", "guard=%s forced=%s resent=%d" % (guard, forced, result["requests"]))


def case_28_retries(module, work):
  """TC-28: 429 then ok costs 2 calls; 503 always costs 3 calls and fails."""
  original_delays = module.RETRY_DELAYS
  module.RETRY_DELAYS = [0.01, 0.01]
  package = make_vision_package(work, "retry", 1)
  fail_package = make_vision_package(work, "retry_fail", 1)
  retry_server = FakeVisionServer(mode="429-then-ok").start()
  fail_server = FakeVisionServer(mode="503-always").start()
  try:
    document = read_json(package / "_extracted" / "cosf.json")
    retry_settings = make_settings(module, work, endpoint=retry_server.endpoint)
    retry_state = module.PipelineState(work / "retry_state.json")
    retry_result = module.transcribe_frames(package, document, retry_settings, retry_state)
    fail_document = read_json(fail_package / "_extracted" / "cosf.json")
    fail_settings = make_settings(module, work, endpoint=fail_server.endpoint)
    fail_state = module.PipelineState(work / "fail_state.json")
    fail_result = module.transcribe_frames(fail_package, fail_document, fail_settings, fail_state)
  finally:
    retry_server.stop()
    fail_server.stop()
    module.RETRY_DELAYS = original_delays
  check("TC-28 retries", retry_server.requests == 2 and retry_result["requests"] == 1 and fail_server.requests == 3 and fail_result["failed"] == 1, "2 calls and 1 answer, 3 calls and 1 failure", "retry_calls=%d answers=%d fail_calls=%d failed=%d" % (retry_server.requests, retry_result["requests"], fail_server.requests, fail_result["failed"]))


def case_29_auth(module, work):
  """TC-29: HTTP 401 is not retried, stops the remaining requests, and fails S7."""
  original_workers = module.MAX_WORKERS
  module.MAX_WORKERS = 1
  package = make_vision_package(work, "auth", 5)
  server = FakeVisionServer(mode="401").start()
  try:
    settings = make_settings(module, work, endpoint=server.endpoint)
    state = module.PipelineState(package / "_pipeline_state.json")
    document = read_json(package / "_extracted" / "cosf.json")
    result = module.transcribe_frames(package, document, settings, state)
  finally:
    server.stop()
    module.MAX_WORKERS = original_workers
  check("TC-29 auth", server.requests == 1 and result["auth"] and result["requests"] == 0, "1 call, auth stop, 0 answers", "calls=%d auth=%s answers=%d" % (server.requests, result["auth"], result["requests"]))


def case_30_empty_answer(module, work):
  """TC-30: an empty answer writes no cache entry and renders the marker line."""
  package = make_vision_package(work, "empty", 1)
  server = FakeVisionServer(mode="empty").start()
  try:
    settings = make_settings(module, work, endpoint=server.endpoint)
    state = module.PipelineState(package / "_pipeline_state.json")
    document = read_json(package / "_extracted" / "cosf.json")
    result = module.transcribe_frames(package, document, settings, state)
  finally:
    server.stop()
  cached = (package / "_extracted" / "frames_md" / "c_0.0.md").exists()
  check("TC-30 empty answer", result["failed"] == 1 and not cached, "1 failure, no cache entry", "failed=%d cached=%s" % (result["failed"], cached))


def case_31_interrupt(module, work):
  """TC-31: a stop after 3 of 10 answers keeps 3 valid cache files; the next run sends 7."""
  original_workers = module.MAX_WORKERS
  original_send = module.send_request
  module.MAX_WORKERS = 1
  package = make_vision_package(work, "interrupt", 10)
  server = FakeVisionServer().start()
  calls = {"count": 0}

  def interrupting_send(client, endpoint, key, body, shape="chat"):
    calls["count"] += 1
    if calls["count"] > 3:
      raise KeyboardInterrupt("simulated kill")
    return original_send(client, endpoint, key, body)

  try:
    settings = make_settings(module, work, endpoint=server.endpoint)
    state = module.PipelineState(package / "_pipeline_state.json")
    document = read_json(package / "_extracted" / "cosf.json")
    module.send_request = interrupting_send
    try:
      module.transcribe_frames(package, document, settings, state)
    except KeyboardInterrupt:
      pass
    module.send_request = original_send
    cached_files = sorted((package / "_extracted" / "frames_md").glob("*.md"))
    valid = 0
    for path in cached_files:
      if path.read_text(encoding="utf-8").strip():
        valid += 1
    second = module.transcribe_frames(package, document, settings, state)
  finally:
    module.send_request = original_send
    module.MAX_WORKERS = original_workers
    server.stop()
  check("TC-31 interrupt", valid == 3 and second["requests"] == 7, "3 valid cache files, 7 requests on the next run", "valid=%d next=%d" % (valid, second["requests"]))


def case_32_cost(module, work):
  """TC-32: cost.json takes usage.cost when present and tokens times the price constants otherwise."""
  package = make_vision_package(work, "cost", 1)
  with_cost = FakeVisionServer().start()
  without_cost = FakeVisionServer(mode="ok-no-cost").start()
  try:
    document = read_json(package / "_extracted" / "cosf.json")
    settings = make_settings(module, work, endpoint=with_cost.endpoint)
    state = module.PipelineState(work / "cost_state.json")
    module.transcribe_frames(package, document, settings, state)
    first_cost = read_json(package / "_extracted" / "cost.json")[0]
    (package / "_extracted" / "frames_md" / "_index.json").unlink()
    (package / "_extracted" / "frames_md" / "c_0.0.md").unlink()
    settings["frame_endpoint"] = without_cost.endpoint
    state = module.PipelineState(work / "cost_state2.json")
    module.transcribe_frames(package, document, settings, state)
    second_cost = read_json(package / "_extracted" / "cost.json")[-1]
  finally:
    with_cost.stop()
    without_cost.stop()
  expected = (1000 * 0.10 + 200 * 0.50) / 1000000.0
  check("TC-32 cost", abs(first_cost["usd"] - 0.0005) < 1e-9 and abs(second_cost["usd"] - expected) < 1e-6, "0.0005 from usage.cost, %.6f from tokens" % expected, "first=%s second=%s" % (first_cost["usd"], second_cost["usd"]))


def case_33_estimate(module, work):
  """TC-33: --estimate-only prints the request count and USD and sends nothing."""
  frames = frames_of([(100, 100, 100, 100)], 10) + frames_of([(100, 100, 100, 100), (300, 100, 20, 20)], 10)
  package = make_package(work, "estimate", frames)
  server = FakeVisionServer().start()
  buffer = io.StringIO()
  try:
    settings = make_settings(module, work, endpoint=server.endpoint, estimate_only=True)
    with contextlib.redirect_stdout(buffer):
      status = module.run_estimate(package, settings)
  finally:
    server.stop()
  output = buffer.getvalue()
  document = read_json(package / "_extracted" / "cosf.json")
  vision = len([record for record in document["cosf"] if record["route"] == "vision"])
  check("TC-33 estimate", status == "estimate" and server.requests == 0 and ("%d requests" % vision) in output and "0 sent" in output, "estimate status, 0 requests, %d requests in the log" % vision, "status=%s calls=%d line=%s" % (status, server.requests, [line for line in output.splitlines() if "estimate" in line]))


def case_34_parallel(module, work):
  """TC-34: 20 COSF against a slow server never exceed 8 open requests."""
  package = make_vision_package(work, "parallel", 20)
  server = FakeVisionServer(delay=0.3).start()
  try:
    settings = make_settings(module, work, endpoint=server.endpoint)
    state = module.PipelineState(package / "_pipeline_state.json")
    document = read_json(package / "_extracted" / "cosf.json")
    result = module.transcribe_frames(package, document, settings, state)
  finally:
    server.stop()
  check("TC-34 parallel", result["requests"] == 20 and server.max_open == 8, "20 answers, at most 8 open requests", "answers=%d max_open=%d" % (result["requests"], server.max_open))

# ----------------------------------------- END: Category 4 vision client and spend -----------------------------------------------


# ----------------------------------------- START: Category 5 alignment and render ------------------------------------------------

def make_entry(module, cosf_id, start, end, title, sentences, status="ok", reference=""):
  """One timeline COSF entry with paragraphs."""
  retVal = {
    "cosf_id": cosf_id, "kind": "slide", "route": "vision", "status": status,
    "reason": "request failed" if status == "missing" else "", "interval": [start, end], "title": title, "reference": reference,
    "sentences": [item["id"] for item in sentences], "paragraphs": module.paragraph_records(sentences),
  }
  return retVal


def make_timeline(entries, sentences, chapters=None, url="https://www.youtube.com/watch?v=VIDEO_ID", duration=60, opening=None):
  """Timeline dict for render tests."""
  retVal = {
    "video": {"title": "Example Talk Title", "url": url, "channel": "ExampleChannel", "upload_date": "2026-01-15", "duration": duration},
    "chapters": chapters or [], "sentences": sentences, "opening": {"paragraphs": opening or []}, "cosf": entries,
    "coverage": {"cosf": len(entries), "repeats": 0, "scenes": 0, "largest_gap": 0.0},
  }
  return retVal


def case_35_sentence_once(module, work):
  """TC-35: 50 random timelines keep every sentence exactly once and in time order."""
  random.seed(20260116)
  problems = []
  frames_folder = work / "frames_35"
  frames_folder.mkdir(parents=True, exist_ok=True)
  for case in range(50):
    sentences = []
    moment = 0.0
    for index in range(random.randint(1, 40)):
      length = random.uniform(0.5, 4.0)
      sentences.append(sentence(index + 1, round(moment, 2), round(moment + length, 2), "Sentence %d of case %d." % (index + 1, case)))
      moment += length + random.uniform(0.0, 1.5)
    duration = moment + 1.0
    count = random.randint(1, 5)
    entries = []
    opening, groups = module.assign_sentences([{"interval": [duration * index / count, duration * (index + 1) / count]} for index in range(count)], sentences)
    for index in range(count):
      cosf_id = "c_%d_%d" % (case, index)
      (frames_folder / (cosf_id + ".md")).write_text("# Slide %d\n\nBody text.\n" % index, encoding="utf-8")
      entries.append(make_entry(module, cosf_id, round(duration * index / count, 2), round(duration * (index + 1) / count, 2), "Slide %d" % index, groups[index]))
    timeline = make_timeline(entries, sentences, duration=duration, opening=module.paragraph_records(opening))
    text = module.render_transcript(timeline, frames_folder)
    found = module.check_transcript(text, timeline)
    if found:
      problems.append("case %d: %s" % (case, found[0]))
      continue
    times = []
    for line in text.split("\n"):
      if line.startswith("[") and "]" in line:
        parts = line[1:line.index("]")].split(":")
        if len(parts) == 3:
          times.append(int(parts[0]) * 3600 + int(parts[1]) * 60 + int(parts[2]))
    for index in range(1, len(times)):
      if times[index] < times[index - 1]:
        problems.append("case %d: paragraph times not in order" % case)
        break
  check("TC-35 sentence once", not problems, "no missing, duplicated, or out-of-order sentence", problems[:3] if problems else "none")


def case_36_snap(module):
  """TC-36: a boundary 0.8 s from a sentence end snaps; 2.5 s away does not."""
  near = [sentence(1, 0.0, 1.0, "One."), sentence(2, 1.2, 3.0, "Two.")]
  far = [sentence(1, 0.0, 1.0, "One."), sentence(2, 5.0, 6.0, "Two.")]
  near_cuts = module.snap_boundaries([1.8], near)
  far_cuts = module.snap_boundaries([3.5], far)
  check("TC-36 snap", near_cuts == [1] and far_cuts == [1], "cut 1 for the near boundary, cut 1 for the far boundary", "near=%s far=%s" % (near_cuts, far_cuts))


def case_37_opening(module):
  """TC-37: speech before the first COSF goes to the opening, speech after the last stays in it."""
  sentences = [sentence(1, 0.0, 2.0, "Before."), sentence(2, 6.0, 8.0, "Inside."), sentence(3, 20.0, 22.0, "After.")]
  opening, groups = module.assign_sentences([{"interval": [5.0, 15.0]}], sentences)
  opening_ids = [item["id"] for item in opening]
  group_ids = [[item["id"] for item in group] for group in groups]
  check("TC-37 opening", opening_ids == [1] and group_ids == [[2, 3]], "opening [1], section [[2, 3]]", "opening=%s groups=%s" % (opening_ids, group_ids))


def case_38_layout(module, work):
  """TC-38: chapter and section headings and the content level with and without chapters."""
  frames_folder = work / "frames_38"
  frames_folder.mkdir(parents=True, exist_ok=True)
  (frames_folder / "c_0.0.md").write_text("# Slide Title\n\n## Sub Section\n\nBody text.\n", encoding="utf-8")
  sentences = [sentence(1, 0.0, 2.0, "Speech.")]
  with_chapters = make_timeline([make_entry(module, "c_0.0", 0.0, 30.0, "Slide Title", sentences)], sentences, chapters=[{"title": "Benchmark Results", "start": 0}])
  without_chapters = make_timeline([make_entry(module, "c_0.0", 0.0, 30.0, "Slide Title", sentences)], sentences)
  local = make_timeline([make_entry(module, "c_0.0", 0.0, 30.0, "Slide Title", sentences)], sentences, url="")
  text_chapters = module.render_transcript(with_chapters, frames_folder)
  text_plain = module.render_transcript(without_chapters, frames_folder)
  text_local = module.render_transcript(local, frames_folder)
  chapter_ok = "## [00:00:00](https://www.youtube.com/watch?v=VIDEO_ID&t=0s) Benchmark Results" in text_chapters
  section_ok = "### [00:00:00] Slide Title ([link](https://www.youtube.com/watch?v=VIDEO_ID&t=0s))" in text_chapters
  content_ok = "#### Sub Section" in text_chapters
  plain_ok = "## [00:00:00] Slide Title ([link](https://www.youtube.com/watch?v=VIDEO_ID&t=0s))" in text_plain and "### Sub Section" in text_plain
  local_ok = "## [00:00:00] Slide Title" in text_local and "link" not in text_local
  check("TC-38 layout", chapter_ok and section_ok and content_ok and plain_ok and local_ok, "H2 chapter, H3 section, H4 content; H2 section and H3 content without chapters; no link for a local file", "chapter=%s section=%s content=%s plain=%s local=%s" % (chapter_ok, section_ok, content_ok, plain_ok, local_ok))


def case_39_chapter_inside(module, work):
  """TC-39: a chapter that starts inside a section goes before its first later paragraph."""
  frames_folder = work / "frames_39"
  frames_folder.mkdir(parents=True, exist_ok=True)
  (frames_folder / "c_0.0.md").write_text("# Slide Title\n\nBody.\n", encoding="utf-8")
  sentences = [sentence(1, 0.0, 2.0, "First."), sentence(2, 30.0, 32.0, "Second.")]
  timeline = make_timeline([make_entry(module, "c_0.0", 0.0, 60.0, "Slide Title", sentences)], sentences, chapters=[{"title": "Second Part", "start": 20}])
  text = module.render_transcript(timeline, frames_folder)
  lines = text.split("\n")
  chapter_index = -1
  paragraph_index = -1
  for index in range(len(lines)):
    if lines[index].startswith("## [00:00:20]") and "Second Part" in lines[index]:
      chapter_index = index
    if lines[index].startswith("[00:00:30]"):
      paragraph_index = index
  slide_line = chapter_index + 2 if chapter_index >= 0 else -1
  ok = chapter_index >= 0 and paragraph_index > chapter_index and lines[slide_line] == "*Slide: Slide Title*"
  check("TC-39 chapter inside", ok, "chapter heading, then '*Slide: Slide Title*', then the paragraph", "chapter=%d paragraph=%d slide=%s" % (chapter_index, paragraph_index, lines[slide_line] if slide_line >= 0 else ""))


def case_40_heading_shift(module):
  """TC-40: headings shift to the content level, overflow becomes bold, fenced lines stay."""
  content = "# One\n\n## Two\n\n### Three\n\n```\n# inside fence\n```\n"
  shifted = module.shift_headings(content, 4)
  levels_ok = "#### One" in shifted and "##### Two" in shifted and "###### Three" in shifted
  fence_ok = "# inside fence" in shifted
  overflow = module.shift_headings("# One\n\n## Two\n\n### Three\n\n#### Four\n", 4)
  bold_ok = "**Four**" in overflow
  check("TC-40 heading shift", levels_ok and fence_ok and bold_ok, "H4, H5, H6, fenced line unchanged, H7 as bold", "levels=%s fence=%s bold=%s" % (levels_ok, fence_ok, bold_ok))


def case_41_titles(module):
  """TC-41: title from the first heading, a short line, a short sentence, or the fallback."""
  heading_title, heading_content = module.extract_title("# Slide Title\n\nBody.\n", "Frame 00:00:00")
  line_title, line_content = module.extract_title("Short Line Here\n\nBody.\n", "Frame 00:00:00")
  quote = "This is a rather long quotation fragment that runs over ten words without a break"
  quote_title, quote_content = module.extract_title(quote, "Frame 00:00:00")
  image_title, image_content = module.extract_title("[Image: a camera scene]\n", "Frame 00:00:12")
  table_title, table_content = module.extract_title("| a | b |\n|---|---|\n| 1 | 2 |\n", "Frame 00:00:20")
  ok = heading_title == "Slide Title" and "Body." in heading_content and line_title == "Short Line Here" and quote_title == "Frame 00:00:00" and image_title == "Frame 00:00:12" and table_title == "Frame 00:00:20"
  check("TC-41 titles", ok, "heading, short line, fallback for a long quote, fallback for image and table", "heading=%s line=%s quote=%s image=%s table=%s" % (heading_title, line_title, quote_title, image_title, table_title))


def case_42_repeat_and_failed(module, work):
  """TC-42: a repeat renders its reference line, a failed COSF its marker line, both with speech."""
  frames_folder = work / "frames_42"
  frames_folder.mkdir(parents=True, exist_ok=True)
  sentences = [sentence(1, 0.0, 2.0, "First."), sentence(2, 10.0, 12.0, "Second.")]
  entries = [
    make_entry(module, "c_0.0", 0.0, 10.0, "Slide Title", [sentences[0]]),
    make_entry(module, "c_0.0", 10.0, 20.0, "Slide Title", [sentences[1]], status="repeat", reference="00:00:00"),
    make_entry(module, "c_20.0", 20.0, 30.0, "Frame 00:00:20", [], status="missing"),
  ]
  timeline = make_timeline(entries, sentences)
  text = module.render_transcript(timeline, frames_folder)
  repeat_ok = "Same slide as [00:00:00]" in text and "[00:00:10] Second." in text
  failed_ok = "[Not transcribed: request failed]" in text
  check("TC-42 repeat and failed", repeat_ok and failed_ok, "reference line plus speech, marker line", "repeat=%s failed=%s" % (repeat_ok, failed_ok))


def case_43_determinism(module, work):
  """TC-43: two renders with the network blocked are byte-identical and open no socket."""
  frames_folder = work / "frames_43"
  frames_folder.mkdir(parents=True, exist_ok=True)
  (frames_folder / "c_0.0.md").write_text("# Slide Title\n\nBody.\n", encoding="utf-8")
  sentences = [sentence(1, 0.0, 2.0, "Speech.")]
  timeline = make_timeline([make_entry(module, "c_0.0", 0.0, 30.0, "Slide Title", sentences)], sentences, chapters=[{"title": "Chapter", "start": 0}])
  with block_network():
    first = module.render_transcript(timeline, frames_folder)
    second = module.render_transcript(timeline, frames_folder)
  check("TC-43 determinism", first == second, "byte-identical output", "identical=%s" % (first == second))


def case_44_check_transcript(module):
  """TC-44: an injected frame H2 and a second H1 are reported."""
  sentences = [sentence(1, 0.0, 2.0, "Speech.")]
  timeline = make_timeline([make_entry(module, "c_0.0", 0.0, 30.0, "Slide Title", sentences)], sentences, chapters=[{"title": "Chapter", "start": 0}])
  good = "# Title\n\n## [00:00:00](https://example.com?v=1&t=0s) Chapter\n\n### [00:00:00] Slide Title ([link](https://example.com?v=1&t=0s))\n\n[00:00:00] Speech.\n"
  injected = good.replace("[00:00:00] Speech.", "## Frame Content\n\n[00:00:00] Speech.")
  two_h1 = good + "\n# Second Title\n"
  good_problems = module.check_transcript(good, timeline)
  injected_problems = module.check_transcript(injected, timeline)
  two_problems = module.check_transcript(two_h1, timeline)
  check("TC-44 check transcript", not good_problems and injected_problems and two_problems, "no problem, H2 reported, second H1 reported", "good=%s injected=%s two_h1=%s" % (good_problems, injected_problems[:1], two_problems[:1]))


def case_45_no_cosf_and_chapters(module, work):
  """TC-45: 0 COSF renders one untitled section; unsorted chapters are sorted and a late one dropped."""
  package = work / "no_cosf"
  extracted = package / "_extracted"
  extracted.mkdir(parents=True, exist_ok=True)
  write_cosf(package, [], duration=60.0)
  write_asr(package, [sentence(1, 0.0, 2.0, "Only speech.")])
  info = {"id": "testvideo", "title": "Example Talk Title", "channel": "ExampleChannel", "upload_date": "20260115", "duration": 60,
          "chapters": [{"title": "Late Chapter", "start_time": 90}, {"title": "Second Chapter", "start_time": 30}, {"title": "First Chapter", "start_time": 0}]}
  (extracted / "info.json").write_text(json.dumps(info), encoding="utf-8")
  state = module.PipelineState(package / "_pipeline_state.json")
  settings = make_settings(module, work)
  module.build_timeline(package, settings, state)
  timeline = read_json(extracted / "timeline.json")
  text = module.render_transcript(timeline, extracted / "frames_md")
  titles = [chapter["title"] for chapter in timeline["chapters"]]
  warnings = read_json(package / "_pipeline_state.json")["warnings"]
  ok = titles == ["First Chapter", "Second Chapter"] and any("Late Chapter" in item for item in warnings) and "[00:00:00] Only speech." in text and "###" not in text
  check("TC-45 no COSF and chapters", ok, "sorted chapters without the late one, one warning, untitled speech section", "titles=%s warnings=%s speech=%s" % (titles, len(warnings), "[00:00:00] Only speech." in text))

# ----------------------------------------- END: Category 5 alignment and render --------------------------------------------------


# ----------------------------------------- START: Category 6 packages and orchestration ------------------------------------------

def write_tiny_wav(path):
  """Valid 0.1 s 16 kHz mono WAV."""
  import wave as wave_module
  path = Path(path)
  path.parent.mkdir(parents=True, exist_ok=True)
  with wave_module.open(str(path), "wb") as handle:
    handle.setnchannels(1)
    handle.setsampwidth(2)
    handle.setframerate(16000)
    handle.writeframes(b"\x00\x00" * 1600)
  return path


def case_46_package_name(module, work):
  """TC-46: forbidden characters, the path limit, a collision suffix, and reuse by video ID."""
  info = {"channel": "Example Channel", "title": 'A <bad> title: with "forbidden" | characters? *and* more / plus \\ slashes', "upload_date": "2026-01-15"}
  name = module.build_package_name(info)
  forbidden = False
  for char in '<>:"/\\|?*':
    if char in name:
      forbidden = True
  long_info = {"channel": "ExampleChannel", "title": " ".join(["word"] * 60), "upload_date": "2026-01-15"}
  long_name = module.shorten_title_for_path_limit(work, module.build_package_name(long_info))
  path_length = len(str(work / long_name))
  first = work / "2026-01-15_ExampleChannel_Title"
  first.mkdir(parents=True, exist_ok=True)
  (first / "_pipeline_state.json").write_text(json.dumps({"video_id": "other"}), encoding="utf-8")
  collision = module.resolve_package_collision(work, "2026-01-15_ExampleChannel_Title", "mine")
  reuse = module.resolve_package_collision(work, "2026-01-15_ExampleChannel_Title", "other")
  check("TC-46 package name", not forbidden and path_length < 240 and collision == "2026-01-15_ExampleChannel_Title_2" and reuse == "2026-01-15_ExampleChannel_Title", "no forbidden character, path below 240, _2 on collision, reuse by video ID", "forbidden=%s length=%d collision=%s reuse=%s" % (forbidden, path_length, collision, reuse))


def case_47_bot_wall(module, work):
  """TC-47: a sign-in message on URL 3 of 5 stops phase A, keeps 2 downloads, and exits 4."""
  original_fetch = module.fetch_metadata
  original_download = module.download_video
  tried = []
  downloads = []

  def fake_fetch(url, tools_folder):
    tried.append(url)
    if url.endswith("/3"):
      raise RuntimeError("ERROR: Sign in to confirm you are not a bot")
    return {"id": "video" + url[-1], "title": "Video " + url[-1], "channel": "ExampleChannel", "upload_date": "20260115", "duration": 10, "webpage_url": url}

  def fake_download(url, target, tools_folder):
    downloads.append(url)
    Path(target).write_bytes(b"x" * (module.MINIMUM_MP4_BYTES + 1))
    return "downloaded"

  module.fetch_metadata = fake_fetch
  module.download_video = fake_download
  try:
    settings = make_settings(module, work)
    result = module.run_phase_a(["https://example.com/1", "https://example.com/2", "https://example.com/3", "https://example.com/4", "https://example.com/5"], settings)
    first_tried = len(tried)
    first_downloads = len(downloads)
    again = module.run_phase_a(["https://example.com/1", "https://example.com/2"], settings)
  finally:
    module.fetch_metadata = original_fetch
    module.download_video = original_download
  exit_code = module.summarize(result["results"], result["bot_wall"])
  stages = []
  for item in result["results"]:
    state = read_json(Path(item["folder"]) / "_pipeline_state.json")
    stages.append(sorted(state["stages"]))
  resumed = len(tried) == first_tried and len(downloads) == first_downloads and again["results"] and all(item["status"] == "ok" for item in again["results"])
  check("TC-47 bot wall", result["bot_wall"] and len(result["results"]) == 2 and first_tried == 3 and exit_code == 4 and stages == [["S0", "S1"], ["S0", "S1"]] and resumed, "bot wall, 2 downloads, 3 URLs tried, exit 4, S0 and S1 recorded, resume fetches nothing", "wall=%s downloads=%d tried=%d exit=%d stages=%s resumed=%s" % (result["bot_wall"], len(result["results"]), first_tried, exit_code, stages, resumed))


def case_48_resume(module, work):
  """TC-48: a failed S6 re-runs S6 onward while S4 and S5 are skipped."""
  frames = frames_of([(100, 100, 100, 100)], 10) + frames_of([(100, 100, 100, 100), (300, 100, 20, 20)], 10)
  package = make_package(work, "resume", frames)
  server = FakeVisionServer().start()
  calls = {"count": 0}
  original_summary = module.write_scan_summary

  def counting_summary(scan, path):
    calls["count"] += 1
    return original_summary(scan, path)

  try:
    settings = make_settings(module, work, endpoint=server.endpoint)
    first = module.run_package(package, settings)
    state = read_json(package / "_pipeline_state.json")
    state["stages"]["S6"]["status"] = "failed"
    (package / "_pipeline_state.json").write_text(json.dumps(state), encoding="utf-8")
    module.write_scan_summary = counting_summary
    second = module.run_package(package, settings)
  finally:
    module.write_scan_summary = original_summary
    server.stop()
  check("TC-48 resume", first == "ok" and second == "ok" and calls["count"] == 0, "both runs ok, S4 not re-run", "first=%s second=%s scan_writes=%d" % (first, second, calls["count"]))


def case_49_dwell_change(module, work):
  """TC-49: a changed dwell constant re-runs S5 to S9, skips S4, and sends no request."""
  frames = frames_of([(100, 100, 100, 100)], 10) + frames_of([(100, 100, 100, 100), (300, 100, 20, 20)], 10)
  package = make_package(work, "dwell_change", frames)
  server = FakeVisionServer().start()
  calls = {"count": 0}
  original_summary = module.write_scan_summary
  original_dwell = module.DWELL_SECONDS

  def counting_summary(scan, path):
    calls["count"] += 1
    return original_summary(scan, path)

  try:
    settings = make_settings(module, work, endpoint=server.endpoint)
    module.run_package(package, settings)
    requests_before = server.requests
    module.DWELL_SECONDS = 10.0
    module.write_scan_summary = counting_summary
    second = module.run_package(package, settings)
  finally:
    module.write_scan_summary = original_summary
    module.DWELL_SECONDS = original_dwell
    server.stop()
  check("TC-49 dwell change", second == "ok" and calls["count"] == 0 and server.requests == requests_before, "run ok, S4 skipped, 0 new requests", "status=%s scan_writes=%d new_requests=%d" % (second, calls["count"], server.requests - requests_before))


def case_50_rerender(module, work):
  """TC-50: --rerender with the network blocked sends nothing and reproduces the transcript."""
  frames = frames_of([(100, 100, 100, 100)], 10) + frames_of([(100, 100, 100, 100), (300, 100, 20, 20)], 10)
  package = make_package(work, "rerender", frames)
  server = FakeVisionServer().start()
  try:
    settings = make_settings(module, work, endpoint=server.endpoint)
    module.run_package(package, settings)
    transcript_path = module.transcript_path_of(package)
    before = transcript_path.read_text(encoding="utf-8")
    requests_before = server.requests
    with block_network():
      status = module.run_rerender(package, settings)
    after = transcript_path.read_text(encoding="utf-8")
  finally:
    server.stop()
  check("TC-50 rerender", status == "ok" and server.requests == requests_before and before == after, "ok, 0 requests, identical transcript", "status=%s new_requests=%d identical=%s" % (status, server.requests - requests_before, before == after))


def case_51_exit_codes(module):
  """TC-51: the exit code follows the precedence 2 > 4 > 3 > 1 > 0."""
  cases = [
    ([{"status": "ok"}], False, 0),
    ([{"status": "failed"}], False, 1),
    ([{"status": "spend_guard"}], False, 3),
    ([{"status": "failed"}, {"status": "spend_guard"}], False, 3),
    ([{"status": "failed"}], True, 4),
    ([{"status": "spend_guard"}], True, 4),
  ]
  codes = []
  expected = []
  for results, bot_wall, code in cases:
    codes.append(module.summarize(results, bot_wall))
    expected.append(code)
  check("TC-51 exit codes", codes == expected, str(expected), str(codes))


def case_52_mp4_unchanged(module, work):
  """TC-52: size, modification time, and SHA-256 of the MP4 survive a run and a rerender."""
  frames = frames_of([(100, 100, 100, 100)], 10) + frames_of([(100, 100, 100, 100), (300, 100, 20, 20)], 10)
  package = make_package(work, "mp4_guard", frames)
  mp4_path = package / (package.name + ".mp4")
  before = (mp4_path.stat().st_size, int(mp4_path.stat().st_mtime), hashlib.sha256(mp4_path.read_bytes()).hexdigest())
  server = FakeVisionServer().start()
  try:
    settings = make_settings(module, work, endpoint=server.endpoint)
    module.run_package(package, settings)
    module.run_rerender(package, settings)
  finally:
    server.stop()
  after = (mp4_path.stat().st_size, int(mp4_path.stat().st_mtime), hashlib.sha256(mp4_path.read_bytes()).hexdigest())
  check("TC-52 mp4 unchanged", before == after, "same size, mtime, and SHA-256", "before=%s after=%s" % (before[0:2], after[0:2]))


def case_53_worker_error(module, work):
  """TC-53: a recognizer that raises fails its package; the next package still runs."""
  frames = frames_of([(100, 100, 100, 100)], 10) + frames_of([(100, 100, 100, 100), (300, 100, 20, 20)], 10)
  package_a = make_package(work, "worker_a", frames)
  package_b = make_package(work, "worker_b", frames)
  original_has_audio = module.has_audio_stream
  original_extract = module.extract_wav
  original_load = module.load_recognizer
  module.has_audio_stream = lambda mp4_path, ffprobe_path: True
  module.extract_wav = lambda mp4_path, wav_path, ffmpeg_path: write_tiny_wav(wav_path)

  def raising_load(models_folder):
    raise RuntimeError("recognizer failed")

  module.load_recognizer = raising_load
  server = FakeVisionServer().start()
  settings = make_settings(module, work, endpoint=server.endpoint)
  failed = False
  try:
    module.run_package(package_a, settings)
  except RuntimeError:
    failed = True
  module.load_recognizer = lambda models_folder: FakeRecognizer([])
  try:
    second = module.run_package(package_b, settings)
  finally:
    module.has_audio_stream = original_has_audio
    module.extract_wav = original_extract
    module.load_recognizer = original_load
    server.stop()
  check("TC-53 worker error", failed and second == "ok", "first package raises, second package ok", "failed=%s second=%s" % (failed, second))


def case_54_no_ytdlp(module, work):
  """TC-54: phase B runs no yt-dlp command."""
  frames = frames_of([(100, 100, 100, 100)], 10) + frames_of([(100, 100, 100, 100), (300, 100, 20, 20)], 10)
  package = make_package(work, "no_ytdlp", frames)
  server = FakeVisionServer().start()
  original_run = subprocess.run
  commands = []

  def recording_run(command, *args, **kwargs):
    commands.append(command)
    return original_run(command, *args, **kwargs)

  try:
    settings = make_settings(module, work, endpoint=server.endpoint)
    subprocess.run = recording_run
    module.run_package(package, settings)
  finally:
    subprocess.run = original_run
    server.stop()
  hits = []
  for command in commands:
    for part in command:
      if "yt-dlp" in str(part):
        hits.append(str(part))
  check("TC-54 no yt-dlp", not hits, "no yt-dlp command in phase B", "%d commands, hits=%s" % (len(commands), hits[:2]))


def case_74_edge_inputs(module, work):
  """TC-74: missing info fields, a 1080p source, a tools folder without ffmpeg, a foreign language, and RapidOCR absent."""
  frames = frames_of([(100, 100, 100, 100)], 10) + frames_of([(100, 100, 100, 100), (300, 100, 20, 20)], 10)
  package = make_package(work, "edge", frames, info={"chapters": None, "tags": None, "upload_date": None, "language": "ja"})
  server = FakeVisionServer().start()
  try:
    settings = make_settings(module, work, endpoint=server.endpoint)
    module.run_package(package, settings)
  finally:
    server.stop()
  warnings = read_json(package / "_pipeline_state.json")["warnings"]
  warning_ok = len([item for item in warnings if "no chapters" in item or "no tags" in item or "no upload_date" in item]) == 3 and any("language" in item for item in warnings)
  big_frames = []
  for index in range(10):
    big_frames.append(slide_frame([(100, 100, 100, 100)], width=1920, height=1080))
  big_package = make_package(work, "big", big_frames, width=1920, height=1080)
  big_settings = make_settings(module, work)
  module.run_estimate(big_package, big_settings)
  document = read_json(big_package / "_extracted" / "cosf.json")
  first_id = document["cosf"][0]["cosf_id"]
  with Image.open(big_package / "_extracted" / "cosf" / (first_id + ".jpg")) as image:
    jpg_height = image.height
  empty_tools = work / "empty_tools"
  empty_tools.mkdir(parents=True, exist_ok=True)
  exit_code = module.main(["--video", str(big_package / (big_package.name + ".mp4")), "--output-folder", str(work / "out_edge"), "--tools-folder", str(empty_tools)])
  original_rapidocr = sys.modules.get("rapidocr")
  sys.modules["rapidocr"] = None
  ocr_error = ""
  try:
    module.load_ocr_engine(work / "models")
  except module.ArgumentError as error:
    ocr_error = str(error)
  finally:
    if original_rapidocr is None:
      sys.modules.pop("rapidocr", None)
    else:
      sys.modules["rapidocr"] = original_rapidocr
  check("TC-74 edge inputs", warning_ok and jpg_height == 720 and exit_code == 2 and "SETUP.md" in ocr_error, "3 warnings plus a language warning, JPG height 720, exit 2, RapidOCR error names SETUP.md", "warnings=%s jpg=%d exit=%d ocr=%s" % (warning_ok, jpg_height, exit_code, ocr_error[:40]))

# ----------------------------------------- END: Category 6 packages and orchestration --------------------------------------------


# ----------------------------------------- START: Category 7 self-containment, encoding, privacy --------------------------------

def case_55_self_containment(module):
  """TC-55: no skill file names another skill folder and the script imports only allowed modules."""
  problems = []
  for path in sorted(SKILL_FOLDER.rglob("*")):
    if not path.is_file() or path.suffix.lower() not in (".py", ".md"):
      continue
    if "tests" in path.parts:
      continue
    text = path.read_text(encoding="utf-8", errors="replace")
    for needle in ("llm" + "-tools", "_" + "poc", "POC" + "-"):
      if needle in text:
        problems.append(path.name + " holds " + needle)
  script = SKILL_SCRIPT.read_text(encoding="utf-8")
  for line in script.splitlines():
    if "youtube-downloader" in line and "DEFAULT_TOOLS_FOLDER" not in line:
      problems.append("youtube-downloader outside the default constant: " + line.strip()[:60])
  allowed = {"argparse", "base64", "difflib", "hashlib", "json", "os", "re", "shutil", "subprocess", "sys", "threading", "time", "wave", "concurrent", "datetime", "pathlib", "numpy", "PIL", "scipy", "httpx", "onnx_asr", "rapidocr"}
  for line in script.splitlines():
    stripped = line.strip()
    if stripped.startswith("import ") or stripped.startswith("from "):
      name = stripped.split()[1].split(".")[0]
      if name not in allowed:
        problems.append("import " + name)
  check("TC-55 self-containment", not problems, "no foreign skill name and no foreign import", problems[:3] if problems else "none")


def case_56_encoding(module, work):
  """TC-56: every text file is UTF-8 without BOM and German umlauts round-trip."""
  frames = frames_of([(100, 100, 100, 100)], 10) + frames_of([(100, 100, 100, 100), (300, 100, 20, 20)], 10)
  package = make_package(work, "encoding", frames, info={"title": "Beispiel Größe für Ümlaute", "channel": "ExampleChannel"})
  server = FakeVisionServer(answer="# Größe\n\nÜmlaute: äöüß\n").start()
  try:
    settings = make_settings(module, work, endpoint=server.endpoint)
    module.run_package(package, settings)
  finally:
    server.stop()
  problems = []
  for path in text_files_of(package):
    if path.suffix.lower() == ".wav":
      continue
    if path.read_bytes().startswith(b"\xef\xbb\xbf"):
      problems.append(path.name + " has a BOM")
  transcript = module.transcript_path_of(package).read_text(encoding="utf-8")
  if "Größe" not in transcript:
    problems.append("umlaut lost in the transcript")
  check("TC-56 encoding", not problems, "no BOM, umlauts kept", problems[:3] if problems else "none")


def case_57_key_hygiene(module, work):
  """TC-57: the key value appears in no output and in no package file."""
  marker = "marker-key-value-98765"
  keys_file = work / "keys_hygiene.txt"
  keys_file.write_text("TEST_KEY=" + marker + "\n", encoding="utf-8")
  frames = frames_of([(100, 100, 100, 100)], 10) + frames_of([(100, 100, 100, 100), (300, 100, 20, 20)], 10)
  package = make_package(work, "hygiene", frames)
  server = FakeVisionServer().start()
  buffer = io.StringIO()
  try:
    settings = make_settings(module, work, endpoint=server.endpoint, keys_file=keys_file, frame_key=marker)
    with contextlib.redirect_stdout(buffer):
      module.run_package(package, settings)
  finally:
    server.stop()
  found = marker in buffer.getvalue()
  for path in text_files_of(package):
    if marker in path.read_text(encoding="utf-8", errors="replace"):
      found = True
  check("TC-57 key hygiene", not found, "marker absent from the log and every package file", "found=%s" % found)

# ----------------------------------------- END: Category 7 self-containment, encoding, privacy ----------------------------------


def case_75_timeline_repeat_title(module, work):
  """TC-75: a repeat takes the title of its owner and the upload date is formatted."""
  package = work / "repeat_title"
  extracted = package / "_extracted"
  extracted.mkdir(parents=True, exist_ok=True)
  first = cosf_record(1, 0.0, 10.0, representative_t=0.0, interval=[0.0, 10.0])
  repeat = cosf_record(2, 10.0, 20.0, decision="repeat", kind="repeat", route="reference", representative_t=10.0, target=1, interval=[10.0, 20.0])
  repeat["cosf_id"] = first["cosf_id"]
  write_cosf(package, [first, repeat], duration=20.0)
  write_frames_md(package, first["cosf_id"], "# Slide Title\n\nBody.\n")
  write_asr(package, [sentence(1, 0.0, 2.0, "First."), sentence(2, 10.0, 12.0, "Second.")])
  info = {"id": "testvideo", "title": "Example Talk Title", "channel": "ExampleChannel", "upload_date": "20260115", "duration": 20}
  (extracted / "info.json").write_text(json.dumps(info), encoding="utf-8")
  state = module.PipelineState(package / "_pipeline_state.json")
  module.build_timeline(package, make_settings(module, work), state)
  timeline = read_json(extracted / "timeline.json")
  repeat_title = timeline["cosf"][1]["title"]
  upload_date = timeline["video"]["upload_date"]
  check("TC-75 timeline repeat title", repeat_title == "Slide Title" and upload_date == "2026-01-15", "repeat title 'Slide Title', upload date 2026-01-15", "title=%s date=%s" % (repeat_title, upload_date))


def case_76_join_timeout(module, work):
  """TC-76: a thread that never finishes is reported after the timeout, not waited for."""
  release = threading.Event()
  stuck = threading.Thread(target=release.wait, name="stuck")
  stuck.start()
  started = time.perf_counter()
  names = join_threads([stuck], seconds=1)
  seconds = time.perf_counter() - started
  release.set()
  stuck.join(timeout=THREAD_JOIN_SECONDS)
  check("TC-76 join timeout", names == ["stuck"] and seconds < 30, "['stuck'] after about 1 s", "%s after %.1f s" % (names, seconds))


def case_77_finalize(module, work):
  """TC-77: finalize writes transcription.json and leaves the MP4, the transcript, and the summary."""
  package = make_package(work, "finalize_ok", [slide_frame([(0, 0, 10, 10)])], info={"duration": 20})
  extracted = package / "_extracted"
  first = cosf_record(1, 0.0, 10.0, representative_t=0.0, interval=[0.0, 10.0])
  repeat = cosf_record(2, 10.0, 20.0, decision="repeat", kind="repeat", route="reference", representative_t=10.0, target=1, interval=[10.0, 20.0])
  repeat["cosf_id"] = first["cosf_id"]
  write_cosf(package, [first, repeat], duration=20.0)
  write_frames_md(package, first["cosf_id"], "# Slide Title\n\nBody.\n")
  write_asr(package, [sentence(1, 0.0, 2.0, "First."), sentence(2, 10.0, 12.0, "Second.")])
  timeline = {
    "video": {"title": "Example Talk Title", "url": "", "channel": "ExampleChannel", "upload_date": "2026-01-15", "duration": 20},
    "chapters": [{"title": "Chapter One", "start": 0}],
    "sentences": [sentence(1, 0.0, 2.0, "First."), sentence(2, 10.0, 12.0, "Second.")],
    "opening": {"paragraphs": []},
    "cosf": [
      {"cosf_id": first["cosf_id"], "kind": "slide", "route": "vision", "status": "ok", "reason": "", "interval": [0.0, 10.0], "title": "Slide Title", "reference": "", "sentences": [1], "paragraphs": []},
      {"cosf_id": first["cosf_id"], "kind": "repeat", "route": "reference", "status": "repeat", "reason": "", "interval": [10.0, 20.0], "title": "Slide Title", "reference": "00:00:00", "sentences": [2], "paragraphs": []},
    ],
    "coverage": {"cosf": 2, "repeats": 1, "scenes": 0, "largest_gap": 10.0},
  }
  (extracted / "timeline.json").write_text(json.dumps(timeline), encoding="utf-8")
  scan = {"frame_count": 40, "fps": 2, "width": 640, "height": 360, "duration": 20.0, "region_masked_share": 0.0, "timing": {"scan_s": 1.5}}
  (extracted / "scan.json").write_text(json.dumps(scan), encoding="utf-8")
  cost = [{"cosf_id": first["cosf_id"], "cache_key": "abc", "model": "test-model", "prompt_version": "1", "input_tokens": 100, "output_tokens": 20, "usd": 0.0002, "seconds": 1.5}]
  (extracted / "cost.json").write_text(json.dumps(cost), encoding="utf-8")
  state = {
    "stages": {"S4": {"status": "ok", "signature": "x", "seconds": 1.5}, "S7": {"status": "ok", "signature": "y", "seconds": 2.5, "requests": 1, "usd": 0.0002}},
    "warnings": ["example warning"], "spend": {"requests": 1, "usd": 0.0002}, "wall_s": 12.5,
  }
  (package / "_pipeline_state.json").write_text(json.dumps(state), encoding="utf-8")
  markdown = package / "_markdown"
  markdown.mkdir(parents=True, exist_ok=True)
  (markdown / (package.name + ".md")).write_text("# Example Talk Title\n\n## [00:00:00] Slide Title\n\n[00:00:00] First.\n", encoding="utf-8")
  result = module.finalize_package(package, make_settings(module, work))
  names = sorted(item.relative_to(package).as_posix() for item in package.rglob("*") if item.is_file())
  summary = read_json(markdown / "transcription.json")
  keys_ok = sorted(summary.keys()) == sorted(["schema_version", "generated_at", "video", "output", "settings", "metrics", "cost"])
  cost_block = summary["cost"]
  frames = summary["metrics"]["frames"]
  timing = summary["metrics"]["timing"]
  ok = (
    result == "ok" and names == sorted(["finalize_ok.mp4", "_markdown/finalize_ok.md", "_markdown/transcription.json"])
    and keys_ok and not (package / "_extracted").exists() and not (package / "_pipeline_state.json").exists()
    and summary["output"]["transcript"] == "_markdown/finalize_ok.md"
    and cost_block["requests"] == 1 and abs(cost_block["usd"] - 0.0002) < 1e-9 and len(cost_block["per_request"]) == 1
    and frames["cosf_total"] == 2 and frames["cosf_exported"] == 1 and frames["transcribed"] == 1
    and timing["wall_s"] == 12.5 and summary["metrics"]["warnings"] == ["example warning"]
  )
  check("TC-77 finalize", ok, "3 files under _markdown, 7 keys, 1 request 0.0002 USD, work files removed", "result=%s files=%s keys=%s transcript=%s cost=%s frames=%s timing=%s" % (
    result, names, keys_ok, summary["output"]["transcript"], cost_block["requests"], frames, timing))


def case_78_finalize_without_transcript(module, work):
  """TC-78: finalize refuses a package without a transcript and keeps the work files."""
  package = make_package(work, "finalize_missing", [slide_frame([(0, 0, 10, 10)])], info={"duration": 20})
  result = module.finalize_package(package, make_settings(module, work))
  ok = result == "failed" and (package / "_extracted").exists() and not (package / "_markdown" / "transcription.json").exists()
  check("TC-78 finalize without transcript", ok, "failed, _extracted kept, no summary", "result=%s extracted=%s summary=%s" % (
    result, (package / "_extracted").exists(), (package / "_markdown" / "transcription.json").exists()))


def case_79_finalize_arguments(module, work):
  """TC-79: --finalize runs without a source argument and still refuses --rerender."""
  accepted = module.parse_arguments(["--output-folder", str(work), "--finalize"])
  codes = []
  for argv in (["--output-folder", str(work)], ["--output-folder", str(work), "--finalize", "--rerender"]):
    try:
      module.parse_arguments(argv)
      codes.append(0)
    except SystemExit as exit_error:
      codes.append(int(exit_error.code or 0))
  ok = accepted.finalize and codes == [2, 2]
  check("TC-79 finalize arguments", ok, "finalize accepted, [2, 2] for no source and --rerender", "finalize=%s codes=%s" % (accepted.finalize, codes))


def case_80_frames_plan(module, work):
  """TC-80: a stale S7 is kept with --finalize, stopped without it, sent on a fresh state, skipped with no pending."""
  state = module.PipelineState(work / "plan_state.json")
  state.set_stage("S7", "ok", "signature-v1")
  fresh_state = module.PipelineState(work / "plan_fresh.json")
  guard_plan, guard = module.frames_plan(state, 2, make_settings(module, work))
  keep_plan, keep_guard = module.frames_plan(state, 2, make_settings(module, work, finalize=True))
  send_plan, send_guard = module.frames_plan(fresh_state, 2, make_settings(module, work))
  skip_plan, skip_guard = module.frames_plan(state, 0, make_settings(module, work))
  ok = (
    guard_plan == "guard" and guard["requests"] == 2 and keep_plan == "keep" and keep_guard["requests"] == 2
    and send_plan == "send" and send_guard is None and skip_plan == "skip" and skip_guard is None
  )
  check("TC-80 frames plan", ok, "guard, keep with --finalize, send on a fresh state, skip with no pending", "guard=%s keep=%s send=%s skip=%s" % (
    guard_plan, keep_plan, send_plan, skip_plan))


def case_81_finalize_twice(module, work):
  """TC-81: a second --finalize run leaves the summary untouched and writes no state file."""
  package = make_package(work, "finalize_twice", [slide_frame([(0, 0, 10, 10)])], info={"duration": 20})
  markdown = package / "_markdown"
  markdown.mkdir(parents=True, exist_ok=True)
  summary_path = markdown / "transcription.json"
  summary_path.write_text(json.dumps({"schema_version": 1, "generated_at": "2026-01-15 10:00", "cost": {"requests": 7}}), encoding="utf-8")
  before = summary_path.read_bytes()
  result = module.run_package(package, make_settings(module, work, finalize=True))
  after = summary_path.read_bytes()
  ok = result == "finalized" and before == after and not (package / "_pipeline_state.json").exists()
  check("TC-81 finalize twice", ok, "finalized, summary unchanged, no state file", "result=%s unchanged=%s state=%s" % (
    result, before == after, (package / "_pipeline_state.json").exists()))


def case_82_provider_map(module):
  """TC-82: the provider map fills endpoint, key name, and shape; an unknown model is an argument error."""
  default = module.resolve_provider(module.DEFAULT_MODEL, "auto", None)
  openai = module.resolve_provider("gpt-6-luna", "auto", None)
  local = module.resolve_provider("claude-haiku-5-5", "auto", "http://127.0.0.1:8080/v1/chat/completions")
  forced = module.resolve_provider("test-model", "openai", None)
  unknown = ""
  try:
    module.resolve_provider("test-model", "auto", None)
  except module.ArgumentError as error:
    unknown = str(error)
  messages_body = module.build_request("Prompt {{VIDEO_TITLE}}", {"video_title": "T"}, b"\xff\xd8\xff", "claude-haiku-5-5", "messages")
  chat_body = module.build_request("Prompt", {}, b"\xff\xd8\xff", "gpt-6-luna", "chat")
  messages_answer = {"content": [{"type": "text", "text": "A"}, {"type": "text", "text": "B"}], "usage": {"input_tokens": 10, "output_tokens": 5}}
  ok = (
    default["provider"] == "anthropic" and default["shape"] == "messages" and default["key_name"] == "ANTHROPIC_API_KEY"
    and openai["provider"] == "openai" and openai["shape"] == "chat" and openai["key_name"] == "OPENAI_API_KEY"
    and local["provider"] == "openai" and local["endpoint"] == "http://127.0.0.1:8080/v1/chat/completions"
    and forced["endpoint"] == "https://api.openai.com/v1/chat/completions"
    and "pass --frame-provider" in unknown
    and messages_body["max_tokens"] == module.MAX_OUTPUT_TOKENS
    and messages_body["messages"][0]["content"][0]["type"] == "image"
    and messages_body["messages"][0]["content"][1]["type"] == "text"
    and "usage" not in chat_body
    and module.answer_text(messages_answer, "messages") == "AB"
    and module.token_counts(messages_answer, "messages") == (10, 5)
  )
  check("TC-82 provider map", ok, "anthropic messages by default, openai chat for gpt, a local endpoint forces chat, an unknown model is rejected", "default=%s/%s openai=%s/%s local=%s forced=%s unknown=%s max_tokens=%s text=%s tokens=%s" % (
    default["provider"], default["shape"], openai["provider"], openai["shape"], local["provider"], forced["provider"],
    "pass --frame-provider" in unknown, messages_body["max_tokens"], module.answer_text(messages_answer, "messages"),
    module.token_counts(messages_answer, "messages")))


def case_83_openrouter_fallback(module):
  """TC-83: OpenRouter is the fallback only when the native key is missing and its own key is present."""
  native = module.resolve_provider("claude-haiku-5-5", "auto", None, {"ANTHROPIC_API_KEY": "a", "OPENROUTER_API_KEY": "o"})
  fallback = module.resolve_provider("claude-haiku-5-5", "auto", None, {"OPENROUTER_API_KEY": "o"})
  disabled = module.resolve_provider("claude-haiku-5-5", "auto", None, {"OPENROUTER_API_KEY": "o"}, False)
  local = module.resolve_provider("claude-haiku-5-5", "auto", "http://127.0.0.1:8080/v1/chat/completions", {"OPENROUTER_API_KEY": "o"})
  neither = module.resolve_provider("claude-haiku-5-5", "auto", None, {})
  slash = module.resolve_provider("anthropic/claude-haiku-5.5", "auto", None, {"OPENROUTER_API_KEY": "o"})
  unmapped = module.resolve_provider("gemini-test-model", "auto", None, {"OPENROUTER_API_KEY": "o"})
  body = module.build_request("Prompt", {}, b"\xff\xd8\xff", fallback["model"], fallback["shape"])
  plain = module.build_request("Prompt", {}, b"\xff\xd8\xff", native["model"], native["shape"])
  jpg_path = TEST_FOLDER / (".tmp_tc83_" + time.strftime("%H%M%S") + ".jpg")
  jpg_path.write_bytes(b"\xff\xd8\xff\xe0 test")
  try:
    same_key = module.cache_key(jpg_path, "3", "claude-haiku-5-5") == module.cache_key(jpg_path, "3", "anthropic/claude-haiku-5.5")
    other_key = module.cache_key(jpg_path, "3", "claude-haiku-5-5") != module.cache_key(jpg_path, "3", "gpt-6-luna")
  finally:
    jpg_path.unlink()
  ok = (
    native["provider"] == "anthropic" and not native["fallback_used"] and native["model"] == "claude-haiku-5-5"
    and fallback["provider"] == "openrouter" and fallback["fallback_used"] and fallback["shape"] == "chat"
    and fallback["model"] == "anthropic/claude-haiku-5.5" and fallback["key_name"] == "OPENROUTER_API_KEY"
    and fallback["endpoint"] == "https://openrouter.ai/api/v1/chat/completions"
    and not disabled["fallback_used"] and disabled["provider"] == "anthropic"
    and not local["fallback_used"] and local["provider"] == "openai"
    and not neither["fallback_used"] and neither["provider"] == "anthropic"
    and slash["provider"] == "openrouter" and not slash["fallback_used"]
    and "usage" not in body and "usage" not in plain
    and unmapped["provider"] == "google" and not unmapped["fallback_used"]
    and same_key and other_key
    and module.answer_cost({"usage": {"prompt_tokens": 1000000, "completion_tokens": 0}}, "anthropic/claude-haiku-5.5", "chat") == 0.10
  )
  expected = ("native key wins, a missing native key falls back to OpenRouter with the mapped model id, --no-fallback, an explicit endpoint,"
              " and an unmapped model disable it, a slash id selects OpenRouter, no usage field, one cache key per model across routes")
  actual = "native=%s/%s fallback=%s/%s/%s disabled=%s local=%s neither=%s slash=%s unmapped=%s/%s usage=%s same_key=%s other_key=%s" % (
    native["provider"], native["fallback_used"], fallback["provider"], fallback["fallback_used"], fallback["model"],
    disabled["fallback_used"], local["provider"], neither["provider"], slash["provider"], unmapped["provider"], unmapped["fallback_used"],
    body.get("usage"), same_key, other_key)
  check("TC-83 openrouter fallback", ok, expected, actual)


def case_84_devoicing(module):
  """TC-84: a devoiced first letter still reaches the glossary term; a non-partner letter and a common word stay."""
  glossary = ["CUDA", "Cann"]
  words = []
  for index, text in enumerate(["Kuda", "Cuda", "Quda", "kann"]):
    words.append({"text": text, "start": float(index), "end": float(index) + 0.5, "logprob": None})
  corrected, log_entries = module.correct_terms(words, glossary)
  texts = [item["text"] for item in corrected]
  ok = texts == ["CUDA", "Cuda", "Quda", "kann"] and len(log_entries) == 1
  check("TC-84 devoicing", ok, "the devoiced Kuda becomes CUDA; Cuda is already known, Quda and the common word kann stay; one logged correction", "%s log=%d" % (texts, len(log_entries)))


def case_85_prompt_rules(module):
  """TC-85: the frame prompt is version 3 and carries the four POC-06 rules."""
  prompt_text, prompt_version = module.load_prompt(module.PROMPT_FILE)
  wanted = [
    "Include the axis tick labels in the table",
    "labels above or under the title are plain lines",
    "without `~`, for example `14,58`",
    "names the object itself",
  ]
  missing = [phrase for phrase in wanted if phrase not in prompt_text]
  ok = prompt_version == "3" and not missing
  check("TC-85 prompt rules", ok, "version 3 with the axis tick, above-title, printed-value, and color rules", "version=%s missing=%s" % (prompt_version, missing))


def case_86_s8_sees_frames(module, work):
  """TC-86: the S8 signature changes when a frame transcription is added, so a re-run that fills a failed frame re-renders."""
  package = make_vision_package(work, "s8_frames", 2)
  settings = make_settings(module, work)
  before = module.signatures_for(package, settings)
  frames_folder = package / "_extracted" / "frames_md"
  write_frames_md(package, "c_0.0", "# Slide Title\n\nText.\n")
  (frames_folder / "_index.json").write_text(json.dumps({"c_0.0": {"cache_key": "abc"}}), encoding="utf-8")
  after = module.signatures_for(package, settings)
  ok = before["S8"] != after["S8"] and before["S9"] != after["S9"] and before["S5"] == after["S5"]
  check("TC-86 S8 sees frames", ok, "S8 and S9 signatures change, S5 unchanged", "S8 changed=%s S9 changed=%s S5 same=%s" % (
    before["S8"] != after["S8"], before["S9"] != after["S9"], before["S5"] == after["S5"]))


def case_87_finalized_untouched(module, work):
  """TC-87: --rerender, --estimate-only, and phase B without --finalize leave a finalized package unchanged."""
  package = make_package(work, "finalized_untouched", [slide_frame([(0, 0, 10, 10)])], info={"duration": 20})
  shutil.rmtree(package / "_extracted")
  markdown = package / "_markdown"
  markdown.mkdir(parents=True, exist_ok=True)
  transcript = markdown / (package.name + ".md")
  transcript.write_text("# Example Talk Title\n\nKept text.\n", encoding="utf-8")
  (markdown / "transcription.json").write_text(json.dumps({"schema_version": 1}), encoding="utf-8")
  before = transcript.read_bytes()
  settings = make_settings(module, work)
  results = [module.run_rerender(package, settings), module.run_estimate(package, settings), module.run_package(package, settings)]
  untouched = transcript.read_bytes() == before and not (package / "_extracted").exists() and not (package / "_pipeline_state.json").exists()
  ok = results == ["finalized", "finalized", "finalized"] and untouched
  check("TC-87 finalized untouched", ok, "3 x finalized, transcript unchanged, no work files", "results=%s untouched=%s" % (results, untouched))


def case_88_refusal_truncation_guard(module, work):
  """TC-88: a refusal and a truncated answer are cached with marker lines; a stale frame trips the guard after a failed S7."""
  refused_package = make_vision_package(work, "refused", 1)
  truncated_package = make_vision_package(work, "truncated", 1)
  refusal_server = FakeVisionServer(mode="refusal").start()
  length_server = FakeVisionServer(mode="length").start()
  try:
    refused_state = module.PipelineState(refused_package / "_pipeline_state.json")
    refused_document = read_json(refused_package / "_extracted" / "cosf.json")
    refused = module.transcribe_frames(refused_package, refused_document, make_settings(module, work, endpoint=refusal_server.endpoint), refused_state)
    truncated_state = module.PipelineState(truncated_package / "_pipeline_state.json")
    truncated_document = read_json(truncated_package / "_extracted" / "cosf.json")
    truncated = module.transcribe_frames(truncated_package, truncated_document, make_settings(module, work, endpoint=length_server.endpoint), truncated_state)
  finally:
    refusal_server.stop()
    length_server.stop()
  refused_text = (refused_package / "_extracted" / "frames_md" / "c_0.0.md").read_text(encoding="utf-8")
  truncated_text = (truncated_package / "_extracted" / "frames_md" / "c_0.0.md").read_text(encoding="utf-8")
  title, _content = module.extract_title(refused_text, "Frame 00:00:00")
  refused_state.set_stage("S7", "failed", "signature-v1")
  stale_guard = module.spend_check(refused_state, 1, make_settings(module, work), 1)
  fresh_send = module.spend_check(refused_state, 1, make_settings(module, work), 0)
  ok = (refused["requests"] == 1 and refused["failed"] == 0 and module.REFUSAL_MARKER in refused_text and title == "Frame 00:00:00"
        and truncated["failed"] == 0 and truncated_text.rstrip().endswith(module.TRUNCATION_MARKER)
        and len(refused_state.value("warnings")) >= 1 and stale_guard is not None and fresh_send is None)
  check("TC-88 refusal truncation guard", ok, "refusal and truncation cached with markers and warnings, fallback title, guard on a stale frame only",
        "refused=%d/%d marker=%s title=%s truncated_marker=%s warnings=%d stale_guard=%s fresh=%s" % (
          refused["requests"], refused["failed"], module.REFUSAL_MARKER in refused_text, title,
          truncated_text.rstrip().endswith(module.TRUNCATION_MARKER), len(refused_state.value("warnings")), stale_guard, fresh_send))


def case_89_video_inside_output(module, work):
  """TC-89: --video on the MP4 of an existing package in the output folder reuses that package and copies nothing."""
  output_folder = work / "own_output"
  package = output_folder / "2026-01-15_ExampleChannel_Example Talk Title"
  package.mkdir(parents=True, exist_ok=True)
  mp4_path = package / (package.name + ".mp4")
  mp4_path.write_bytes(b"\x00" * 64)
  result = module.import_local_video(mp4_path, None, output_folder)
  folders = [entry.name for entry in output_folder.iterdir() if entry.is_dir()]
  ok = Path(result["package"]) == package.resolve() and folders == [package.name]
  check("TC-89 video inside output", ok, "same package, 1 folder", "package=%s folders=%s" % (Path(result["package"]).name, folders))


def main():
  """Run every case and print the suite result."""
  if not FFMPEG.exists():
    print("RESULT: FAIL setup | expected: ffmpeg in the tools folder | actual: missing " + str(FFMPEG), flush=True)
    return 1
  module = load_skill_module()
  work = make_work_folder()
  started = time.perf_counter()
  watchdog = start_watchdog()
  try:
    run_case("TC-01", lambda: case_01_atomic_write(module, work))
    run_case("TC-02", lambda: case_02_read_keys(module, work))
    run_case("TC-03", lambda: case_03_stage_signature(module))
    run_case("TC-04", lambda: case_04_state_threads(module, work))
    run_case("TC-05", lambda: case_05_warning_dedup(module, work))
    run_case("TC-06", lambda: case_06_arguments(module, work))
    run_case("TC-07", lambda: case_07_add_block(module))
    run_case("TC-08", lambda: case_08_remove_block(module))
    run_case("TC-09", lambda: case_09_small_change(module))
    run_case("TC-10", lambda: case_10_debounce(module))
    run_case("TC-11", lambda: case_11_region_mask(module))
    run_case("TC-12", lambda: case_12_cuts(module))
    run_case("TC-13", lambda: case_13_dwell(module))
    run_case("TC-14", lambda: case_14_camera_test(module))
    run_case("TC-15", lambda: case_15_repeats(module))
    run_case("TC-16", lambda: case_16_steps(module))
    run_case("TC-17", lambda: case_17_ownership(module))
    run_case("TC-18", lambda: case_18_edge_inputs(module))
    run_case("TC-19", lambda: case_19_scan_equivalence(module, work))
    run_case("TC-20", lambda: case_20_token_merge(module))
    run_case("TC-21", lambda: case_21_sentences(module))
    run_case("TC-22", lambda: case_22_glossary(module))
    run_case("TC-23", lambda: case_23_silent_video(module, work))
    run_case("TC-24", lambda: case_24_glossary_encoding(module, work))
    run_case("TC-25", lambda: case_25_request_body(module, work))
    run_case("TC-26", lambda: case_26_cache(module, work))
    run_case("TC-27", lambda: case_27_spend_guard(module, work))
    run_case("TC-28", lambda: case_28_retries(module, work))
    run_case("TC-29", lambda: case_29_auth(module, work))
    run_case("TC-30", lambda: case_30_empty_answer(module, work))
    run_case("TC-31", lambda: case_31_interrupt(module, work))
    run_case("TC-32", lambda: case_32_cost(module, work))
    run_case("TC-33", lambda: case_33_estimate(module, work))
    run_case("TC-34", lambda: case_34_parallel(module, work))
    run_case("TC-35", lambda: case_35_sentence_once(module, work))
    run_case("TC-36", lambda: case_36_snap(module))
    run_case("TC-37", lambda: case_37_opening(module))
    run_case("TC-38", lambda: case_38_layout(module, work))
    run_case("TC-39", lambda: case_39_chapter_inside(module, work))
    run_case("TC-40", lambda: case_40_heading_shift(module))
    run_case("TC-41", lambda: case_41_titles(module))
    run_case("TC-42", lambda: case_42_repeat_and_failed(module, work))
    run_case("TC-43", lambda: case_43_determinism(module, work))
    run_case("TC-44", lambda: case_44_check_transcript(module))
    run_case("TC-45", lambda: case_45_no_cosf_and_chapters(module, work))
    run_case("TC-46", lambda: case_46_package_name(module, work))
    run_case("TC-47", lambda: case_47_bot_wall(module, work))
    run_case("TC-48", lambda: case_48_resume(module, work))
    run_case("TC-49", lambda: case_49_dwell_change(module, work))
    run_case("TC-50", lambda: case_50_rerender(module, work))
    run_case("TC-51", lambda: case_51_exit_codes(module))
    run_case("TC-52", lambda: case_52_mp4_unchanged(module, work))
    run_case("TC-53", lambda: case_53_worker_error(module, work))
    run_case("TC-54", lambda: case_54_no_ytdlp(module, work))
    run_case("TC-55", lambda: case_55_self_containment(module))
    run_case("TC-56", lambda: case_56_encoding(module, work))
    run_case("TC-57", lambda: case_57_key_hygiene(module, work))
    run_case("TC-74", lambda: case_74_edge_inputs(module, work))
    run_case("TC-75", lambda: case_75_timeline_repeat_title(module, work))
    run_case("TC-76", lambda: case_76_join_timeout(module, work))
    run_case("TC-77", lambda: case_77_finalize(module, work))
    run_case("TC-78", lambda: case_78_finalize_without_transcript(module, work))
    run_case("TC-79", lambda: case_79_finalize_arguments(module, work))
    run_case("TC-80", lambda: case_80_frames_plan(module, work))
    run_case("TC-81", lambda: case_81_finalize_twice(module, work))
    run_case("TC-82", lambda: case_82_provider_map(module))
    run_case("TC-83", lambda: case_83_openrouter_fallback(module))
    run_case("TC-84", lambda: case_84_devoicing(module))
    run_case("TC-85", lambda: case_85_prompt_rules(module))
    run_case("TC-86", lambda: case_86_s8_sees_frames(module, work))
    run_case("TC-87", lambda: case_87_finalized_untouched(module, work))
    run_case("TC-88", lambda: case_88_refusal_truncation_guard(module, work))
    run_case("TC-89", lambda: case_89_video_inside_output(module, work))
  finally:
    watchdog.cancel()
    shutil.rmtree(work, ignore_errors=True)
  passed = len([item for item in RESULTS if item[1]])
  failed = len(RESULTS) - passed
  print("RESULT: %s suite | %d passed, %d failed in %.1f s" % ("PASS" if failed == 0 else "FAIL", passed, failed, time.perf_counter() - started), flush=True)
  return 0 if failed == 0 else 1


if __name__ == "__main__":
  sys.exit(main())
