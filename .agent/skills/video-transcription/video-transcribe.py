#!/usr/bin/env python3
"""video-transcribe.py - one interleaved, timestamped markdown transcript per video.

Stages S0 to S9 of the video-transcription skill (VIDTRANSCR-SP01): metadata and download,
dense scan, complete-or-significant frame (COSF) selection, frame export, local speech
recognition, frame transcription, alignment, and one deterministic render.

Self-contained: imports no module and reads no file of another skill folder.
"""

import argparse
import base64
import difflib
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import threading
import time
import wave
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
from pathlib import Path

import httpx
import numpy as np
from PIL import Image
from scipy import ndimage

# ----------------------------------------- START: R1 constants ----------------------------------------------------------------

SKILL_FOLDER = Path(__file__).resolve().parent
PROMPT_FILE = SKILL_FOLDER / "prompts" / "frame-transcription.md"
IS_WINDOWS = os.name == "nt"
BINARY_SUFFIX = ".exe" if IS_WINDOWS else ""
JS_RUNTIME_ARGS = ["--js-runtimes", "node"] if shutil.which("node") else []
WORKSPACE_FOLDER = Path(__file__).resolve().parents[3]
TOOLS_ROOT = WORKSPACE_FOLDER.parent / ".tools"
DEFAULT_TOOLS_FOLDER = TOOLS_ROOT / "youtube-downloader"
DEFAULT_MODELS_FOLDER = TOOLS_ROOT / "video-transcription" / "models"
DEFAULT_KEYS_FILE = TOOLS_ROOT / ".api-keys.txt"

SCAN_FPS = 2
SCAN_WIDTH = 640
INK_THRESHOLD = 40
DILATION_PIXELS = 2
NOISE_SIZE = 100
REGION_CHANGE = 25
REGION_SHARE = 0.05
CUT_DISTANCE = 28
DEBOUNCE_SECONDS = 1.0
SHOT_RATE = 200.0
REPEAT_HASH_DISTANCE = 6
REPEAT_GRID_DISTANCE = 0.05
GRID_COLUMNS = 16
GRID_ROWS = 9
REPRESENTATIVE_TAIL = 0.6
DWELL_SECONDS = 20.0
CAMERA_SHARE = 0.5
CAMERA_MIN_SECONDS = 2.0
EXPORT_MAX_HEIGHT = 720
EXPORT_QUALITY = 3

SNAP_SECONDS = 2.0
PARAGRAPH_PAUSE_SECONDS = 1.2
MAX_SENTENCES_PER_PARAGRAPH = 4
SENTENCE_PAUSE_SECONDS = 1.5
CONTENT_LEVEL_WITH_CHAPTERS = 4
CONTENT_LEVEL_WITHOUT_CHAPTERS = 3

PARAKEET_MODEL = "nemo-parakeet-tdt-0.6b-v3"
PARAKEET_QUANTIZATION = "int8"
VAD_NAME = "silero-vad"
PARAKEET_LANGUAGES = frozenset([
  "bg", "hr", "cs", "da", "nl", "en", "et", "fi", "fr", "de", "el", "hu", "it", "lv", "lt", "mt", "pl", "pt", "ro", "sk", "sl", "es", "sv", "ru", "uk",
])
GLOSSARY_THRESHOLD = 0.75
DEVOICING_FIRST_LETTERS = {"k": "c", "c": "k", "p": "b", "b": "p", "t": "d", "d": "t"}

DEFAULT_MODEL = "claude-haiku-5-5"
MAX_OUTPUT_TOKENS = 8192
ANTHROPIC_VERSION = "2026-10-21"
PROVIDERS = {
  "openai": {"endpoint": "https://api.openai.com/v1/chat/completions", "key": "OPENAI_API_KEY", "shape": "chat"},
  "anthropic": {"endpoint": "https://api.anthropic.com/v1/messages", "key": "ANTHROPIC_API_KEY", "shape": "messages"},
  "zai": {"endpoint": "https://api.z.ai/api/paas/v4/chat/completions", "key": "ZAI_API_KEY", "shape": "chat"},
  "google": {"endpoint": "https://generativelanguage.googleapis.com/v1beta/openai/chat/completions", "key": "GEMINI_API_KEY", "shape": "chat"},
  "xai": {"endpoint": "https://api.x.ai/v1/chat/completions", "key": "XAI_API_KEY", "shape": "chat"},
  "deepseek": {"endpoint": "https://api.deepseek.com/chat/completions", "key": "DEEPSEEK_API_KEY", "shape": "chat"},
  "moonshot": {"endpoint": "https://api.moonshot.ai/v1/chat/completions", "key": "MOONSHOT_API_KEY", "shape": "chat"},
  "openrouter": {"endpoint": "https://openrouter.ai/api/v1/chat/completions", "key": "OPENROUTER_API_KEY", "shape": "chat"},
}
FALLBACK_PROVIDER = "openrouter"
OPENROUTER_MODELS = {
  "claude-haiku-5-5": "anthropic/claude-haiku-5.5",
  "gpt-6-luna": "openai/gpt-6-luna",
}
MODEL_PREFIXES = [
  (("gpt-", "o1-", "o3-", "o4-"), "openai"),
  (("claude",), "anthropic"),
  (("glm-",), "zai"),
  (("gemini-", "gemma-"), "google"),
  (("grok-",), "xai"),
  (("deepseek-",), "deepseek"),
  (("kimi-",), "moonshot"),
]
PRICES = {
  "claude-haiku-5-5": {"input": 0.10, "output": 0.50},
  "gpt-6-luna": {"input": 0.10, "output": 0.50},
  "anthropic/claude-haiku-5.5": {"input": 0.10, "output": 0.50},
  "openai/gpt-6-luna": {"input": 0.10, "output": 0.50},
}
USD_PER_FRAME_ESTIMATE = 0.000569
MAX_WORKERS = 8
REQUEST_TIMEOUT = 120
RETRY_DELAYS = [5, 20]
REFUSAL_MARKER = "[Not transcribed: the model refused this frame]"
TRUNCATION_MARKER = "[cut off: the answer reached the output limit]"
REFUSAL_STOPS = ("refusal", "content_filter")
TRUNCATION_STOPS = ("max_tokens", "length", "model_context_window_exceeded")

MAXIMUM_PATH_LENGTH = 240
MINIMUM_MP4_BYTES = 1024 * 1024
WORKER_JOIN_SECONDS = 21600
MARKDOWN_FOLDER = "_markdown"
BOT_WALL_PATTERNS = ["not a bot", "try again later", "HTTP Error 429", "Sign in to confirm"]
DOWNLOAD_FORMAT = "bv*[height<=720]+ba/b[height<=720]"
STAGE_ORDER = ["S0", "S1", "S2", "S3", "S3b", "S4", "S5", "S6", "S7", "S7b", "S8", "S9"]
SELECTION_STEPS = ["scan", "states", "shots", "chains", "repeats", "dwell", "camera", "intervals"]
SELECTION_VERSION = 1
RENDER_VERSION = 3

EXIT_OK = 0
EXIT_FAILED = 1
EXIT_ARGUMENTS = 2
EXIT_SPEND_GUARD = 3
EXIT_BOT_WALL = 4

WORD_MARKERS = (" ", "\u2581")
SENTENCE_END = (".", "!", "?", "\u2026")
EDGE_CHARACTERS = ".,;:!?()[]{}\"'`*_"
TOKEN_PATTERN = re.compile(r"[A-Za-z\u00c0-\u024f][A-Za-z0-9\u00c0-\u024f._+\-]*")
HEADING_PATTERN = re.compile(r"^(#{1,6})\s+(.*?)\s*#*\s*$")
FENCE_PATTERN = re.compile(r"^\s*(`{3,}|~{3,})")
NUMBER_PATTERN = re.compile(
  r"(?<![\w.])(\d{1,3}(?:[ .,]\d{3})+|\d+(?:[.,]\d+)?)(?:\s?(%|GB|MB|KB|TB|B|K|M|G|W|V|A|mm|cm|kg|ms|s|min|h|tok/s|t/s|USD|EUR|\$|\u20ac|\u00b0C))?(?![\w])",
  re.IGNORECASE,
)
UNIT_ALIASES = {"t/s": "tok/s", "sec": "s", "secs": "s", "gb": "GB", "mb": "MB", "kb": "KB", "tb": "TB"}
TIME_POSITION_PATTERN = re.compile(r"\b\d{1,2}:\d{2}(?::\d{2})?\b")
FIGURE_LABEL_PATTERN = re.compile(r"\b(Figure|Abbildung|Table|Tabelle)\s+\d+", re.IGNORECASE)
COMMON_WORDS = frozenset("""
the of and to in a is that it for on with as was at by an be this from or have not are but they you we all can
has had will would there their what so up out if about who get which when make like time just know take people
into year your good some could them see other than then now look only come its over think also back after use
two how our work first well way even new want because any these give day most us do does did done been being
were am he she his her him my me no yes more very much many such own same too still while where why both each
few another every queen four part before across program dense transfer thinking taking making lying mini prompt
pro cloud studio face frame figure add section table task code inference providers model models video videos
hardware ton szene abschnitt landingpage stopp warum rechenleistung jobs language kinds factory real bit tokens
five coding everyday hardcore running overnight trust write fix email scheduling points lost won hugging
der die das und in den von zu mit sich des auf fuer ist im dem nicht ein eine als auch es an werden aus er hat
dass sie nach wird bei einer um am sind noch wie einem ueber einen so zum war haben nur oder aber vor zur bis
mehr durch man sein wurde sei hatte kann gegen vom koennen schon wenn habe seine marke ihre dann unter wir soll
ich eines jahr zwei diese dieser wieder keine uhr seiner worden will zwischen immer millionen was sagte prozent
haus raus wenig waren meinem gerade gerne klein kostenlos paar gut zeit modelle
fuer ueber koennen muessen wuerde haette waere groesser lokal quartal page landing arnie
three small right data kind level settings size sizes day days trap traps hidden puzzles rule rules examples
results blind bar bars score scored job jobs flash rival rivals messy runs used less next number numbers machine
machines local mac test tests real bit tokens five coding everyday hardcore running overnight trust write fix
went goes going gone came come comes said says beat beats
alles alle meistens sekunde sekunden neuen neue schnell schneller kompletten komplett recht rechte weiter
weitere fragst welche welches kleinen keinen meinte meine tokenbudget abo abos maschine etwas etwa regeln regel
nachbau nachbauen kontos konto person personen grafikkarten grafikkarte quantisierungen quantisierung paralleles
parallele parallelen agentisch agentische arbeits arbeitsspeicher speicher gleich schreibe schreiben verfuegung
komplette agentencomputer agent computer link linke konfigurationen konfiguration grundlage kapazitaet durchlaufen
durchlauf rechnet rechner rechnen neu parametern parameters vergleichst vergleich mal jetzt lokale modell modell
teile dabei weniger software daten tempo besten bandbreite dich wirklich fernseher viel viele
""".split())

# ----------------------------------------- END: R1 constants ------------------------------------------------------------------


# ----------------------------------------- START: R2 utilities ----------------------------------------------------------------

class ArgumentError(Exception):
  """Invalid arguments or a missing prerequisite; exit code 2."""


def log(message):
  """Print one run-log line immediately."""
  print(message, flush=True)


def format_time(seconds):
  """hh:mm:ss for a time in seconds."""
  total = int(seconds)
  retVal = "%02d:%02d:%02d" % (total // 3600, (total % 3600) // 60, total % 60)
  return retVal


def format_seconds(seconds):
  """Seconds with one decimal and the unit."""
  retVal = "%.1f s" % float(seconds)
  return retVal


def format_upload_date(text):
  """YYYY-MM-DD from a yt-dlp upload_date."""
  if len(text or "") == 8 and text.isdigit():
    return text[0:4] + "-" + text[4:6] + "-" + text[6:8]
  retVal = text or ""
  return retVal


def format_megabytes(path):
  """File size in MB with one decimal."""
  retVal = "%.1f MB" % (Path(path).stat().st_size / (1024.0 * 1024.0))
  return retVal


def read_json(path, default=None):
  """JSON file content, or the default when the file is absent or unreadable."""
  path = Path(path)
  if not path.exists():
    return default
  try:
    retVal = json.loads(path.read_text(encoding="utf-8"))
  except (json.JSONDecodeError, UnicodeDecodeError):
    return default
  return retVal


def replace_with_retry(temp_path, path, attempts=10):
  """os.replace with a short retry for the Windows access-denied window of a scanner or indexer."""
  for attempt in range(attempts):
    try:
      os.replace(temp_path, path)
      return
    except PermissionError:
      if attempt + 1 >= attempts:
        raise
      time.sleep(0.02 * (attempt + 1))


def write_json_atomic(path, data):
  """Write JSON through a temp file in the same folder, then rename."""
  path = Path(path)
  path.parent.mkdir(parents=True, exist_ok=True)
  temp_path = path.with_name(path.name + ".tmp")
  text = json.dumps(data, ensure_ascii=False, indent=1) + "\n"
  temp_path.write_text(text, encoding="utf-8", newline="\n")
  replace_with_retry(temp_path, path)


def write_text_atomic(path, text):
  """Write text through a temp file in the same folder, then rename."""
  path = Path(path)
  path.parent.mkdir(parents=True, exist_ok=True)
  temp_path = path.with_name(path.name + ".tmp")
  temp_path.write_text(text, encoding="utf-8", newline="\n")
  replace_with_retry(temp_path, path)


def markdown_folder(package):
  """Folder that holds the transcript and the summary of one package."""
  return Path(package) / MARKDOWN_FOLDER


def transcript_path_of(package):
  """Path of the one transcript of a package."""
  package = Path(package)
  return markdown_folder(package) / (package.name + ".md")


def summary_path_of(package):
  """Path of transcription.json of a package."""
  return markdown_folder(package) / "transcription.json"


def read_keys(keys_file):
  """NAME=value lines of the keys file; '#' starts a comment."""
  keys_file = Path(keys_file)
  retVal = {}
  if not keys_file.exists():
    return retVal
  for line in keys_file.read_text(encoding="utf-8", errors="replace").splitlines():
    stripped = line.strip()
    if not stripped or stripped.startswith("#") or "=" not in stripped:
      continue
    name, value = stripped.split("=", 1)
    retVal[name.strip()] = value.strip()
  return retVal


def stage_signature(stage, parameters, upstream=None):
  """Stable signature of one stage: its parameters plus the signatures it consumes."""
  payload = {"stage": stage, "parameters": parameters, "upstream": upstream or []}
  text = json.dumps(payload, sort_keys=True, ensure_ascii=False)
  retVal = hashlib.sha256(text.encode("utf-8")).hexdigest()
  return retVal


class PipelineState:
  """Stage table, signatures, counts, spend, and deduplicated warnings of one package."""

  def __init__(self, path):
    self.path = Path(path)
    self.lock = threading.Lock()
    data = read_json(self.path, {}) or {}
    self.data = data
    if "stages" not in self.data:
      self.data["stages"] = {}
    if "warnings" not in self.data:
      self.data["warnings"] = []
    if "spend" not in self.data:
      self.data["spend"] = {"requests": 0, "usd": 0.0}

  def stage(self, name):
    """Record of one stage."""
    retVal = self.data["stages"].get(name) or {}
    return retVal

  def is_complete(self, name, signature):
    """True when the stage finished with the same signature."""
    record = self.stage(name)
    retVal = record.get("status") == "ok" and record.get("signature") == signature
    return retVal

  def set_stage(self, name, status, signature, seconds=0.0, **properties):
    """Record the outcome of one stage and save."""
    record = {"status": status, "signature": signature, "seconds": round(float(seconds), 2)}
    for key in properties:
      record[key] = properties[key]
    with self.lock:
      self.data["stages"][name] = record
      self.save_locked()

  def add_warning(self, text):
    """Store a warning once per distinct text."""
    with self.lock:
      if text in self.data["warnings"]:
        return False
      self.data["warnings"].append(text)
      self.save_locked()
    return True

  def add_spend(self, requests, usd):
    """Add paid requests and USD to the package total."""
    with self.lock:
      self.data["spend"]["requests"] += int(requests)
      self.data["spend"]["usd"] = round(self.data["spend"]["usd"] + float(usd), 6)
      self.save_locked()

  def set_value(self, key, value):
    """Store one top-level value and save."""
    with self.lock:
      self.data[key] = value
      self.save_locked()

  def value(self, key, default=None):
    """One top-level value."""
    retVal = self.data.get(key, default)
    return retVal

  def save(self):
    """Write the state file."""
    with self.lock:
      self.save_locked()

  def save_locked(self):
    """Write the state file while the caller holds the lock."""
    self.data["updated_at"] = datetime.now().astimezone().isoformat(timespec="seconds")
    write_json_atomic(self.path, self.data)


def run_stage(state, name, signature, function):
  """Run one stage unless it already completed with the same signature; returns ran or skipped."""
  if state.is_complete(name, signature):
    return "skipped"
  started = time.perf_counter()
  try:
    function()
  except Exception:
    state.set_stage(name, "failed", signature, time.perf_counter() - started)
    raise
  state.set_stage(name, "ok", signature, time.perf_counter() - started)
  return "ran"

# ----------------------------------------- END: R2 utilities ------------------------------------------------------------------


# ----------------------------------------- START: R3 phase A ------------------------------------------------------------------

def find_binary(name, tools_folder):
  """Resolve a media binary from the tools folder, else from PATH; the .exe suffix is Windows-only."""
  candidates = [name]
  if IS_WINDOWS:
    candidates.append(name + BINARY_SUFFIX)
  for candidate_name in candidates:
    candidate = Path(tools_folder) / candidate_name
    if candidate.exists():
      return candidate
    found = shutil.which(candidate_name)
    if found:
      return Path(found)
  raise FileNotFoundError("binary not found: " + name)


def probe_video(mp4_path, ffprobe_path):
  """Width, height, and duration in seconds of the first video stream."""
  command = [str(ffprobe_path), "-v", "error", "-select_streams", "v:0", "-show_entries", "stream=width,height:format=duration", "-of", "json", str(mp4_path)]
  completed = subprocess.run(command, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=120)
  if completed.returncode != 0:
    raise RuntimeError("ffprobe failed: " + completed.stderr.strip()[-300:])
  data = json.loads(completed.stdout)
  stream = data["streams"][0]
  duration = float(data.get("format", {}).get("duration", 0.0))
  retVal = (int(stream["width"]), int(stream["height"]), duration)
  return retVal


def has_audio_stream(mp4_path, ffprobe_path):
  """True when the file holds at least one audio stream."""
  command = [str(ffprobe_path), "-v", "error", "-select_streams", "a:0", "-show_entries", "stream=index", "-of", "csv=p=0", str(mp4_path)]
  completed = subprocess.run(command, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=120)
  retVal = completed.returncode == 0 and bool(completed.stdout.strip())
  return retVal


def target_height(source_width, source_height, width):
  """Height for a width-preserving scale, rounded to an even number."""
  retVal = int(round(source_height * width / float(source_width) / 2.0)) * 2
  return max(2, retVal)


def sanitize_segment(text, max_length=120):
  """Windows-safe path segment without forbidden characters."""
  retVal = re.sub(r'[\\/:*?"<>|]', "-", text)
  retVal = re.sub(r"\s+", " ", retVal).strip(" .")
  if len(retVal) > max_length:
    retVal = retVal[:max_length].rsplit(" ", 1)[0].strip(" .")
  return retVal


def build_package_name(info):
  """'<isodate>_<channel>_<title>' from a yt-dlp info record."""
  channel = sanitize_segment((info.get("channel") or info.get("uploader") or "Unknown").replace(" ", ""), 40)
  title = sanitize_segment(info.get("title") or "Untitled")
  retVal = "%s_%s_%s" % (info.get("upload_date") or "1970-01-01", channel, title)
  return retVal


def shorten_title_for_path_limit(output_folder, package_name):
  """Shorten the title segment until the package path stays below the Windows path limit."""
  if len(str(Path(output_folder) / package_name)) < MAXIMUM_PATH_LENGTH:
    return package_name
  parts = package_name.split("_", 2)
  if len(parts) < 3:
    return package_name
  prefix, channel, title = parts
  while len(str(Path(output_folder) / ("%s_%s_%s" % (prefix, channel, title)))) >= MAXIMUM_PATH_LENGTH and " " in title:
    title = title.rsplit(" ", 1)[0]
  retVal = "%s_%s_%s" % (prefix, channel, title)
  return retVal


def resolve_package_collision(output_folder, package_name, video_id):
  """Package name to use: the plain name, or a '_2' variant when another video owns the folder."""
  candidate = package_name
  suffix = 2
  while True:
    folder = Path(output_folder) / candidate
    if not folder.exists():
      return candidate
    state = read_json(folder / "_pipeline_state.json", {}) or {}
    recorded = state.get("video_id")
    if recorded is None or recorded == video_id:
      return candidate
    candidate = "%s_%d" % (package_name, suffix)
    suffix += 1
    if suffix > 20:
      return candidate


def normalize_info(record, url):
  """The fields the skill uses, from a yt-dlp info record."""
  raw_date = record.get("upload_date") or ""
  upload_date = "%s-%s-%s" % (raw_date[0:4], raw_date[4:6], raw_date[6:8]) if len(raw_date) == 8 else "1970-01-01"
  retVal = {
    "video_id": record.get("id") or "", "title": record.get("title") or "Untitled",
    "channel": record.get("channel") or record.get("uploader") or "Unknown", "upload_date": upload_date,
    "duration": int(record.get("duration") or 0), "webpage_url": record.get("webpage_url") or url,
    "language": record.get("language") or "",
  }
  return retVal


def fetch_metadata(url, tools_folder):
  """yt-dlp info record of one URL without downloading media."""
  command = [str(find_binary("yt-dlp", tools_folder)), "--dump-json", "--no-download", "--no-warnings"] + JS_RUNTIME_ARGS + [url]
  completed = subprocess.run(command, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=600)
  if completed.returncode != 0:
    raise RuntimeError("yt-dlp metadata failed: " + completed.stderr.strip()[-400:])
  retVal = json.loads(completed.stdout)
  return retVal


def download_video(url, target, tools_folder):
  """Best MP4 up to 720p, merged into one file."""
  target = Path(target)
  if target.exists() and target.stat().st_size > MINIMUM_MP4_BYTES:
    return "skipped"
  if target.exists():
    target.unlink()
  command = [str(find_binary("yt-dlp", tools_folder)), "-f", DOWNLOAD_FORMAT, "--merge-output-format", "mp4"] + JS_RUNTIME_ARGS + ["--retries", "3", "--no-warnings", "-o", str(target), url]
  completed = subprocess.run(command, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=7200)
  if completed.returncode != 0 or not target.exists() or target.stat().st_size <= MINIMUM_MP4_BYTES:
    if target.exists() and target.stat().st_size <= MINIMUM_MP4_BYTES:
      target.unlink()
    raise RuntimeError("download failed: " + completed.stderr.strip()[-400:])
  return "downloaded"


def is_bot_wall(text):
  """True when a yt-dlp message matches a bot-wall pattern."""
  lowered = (text or "").lower()
  for pattern in BOT_WALL_PATTERNS:
    if pattern.lower() in lowered:
      return True
  return False


def import_local_video(video_path, info_json, output_folder):
  """Package for a local MP4 file: copy the MP4, store the info JSON when given."""
  video_path = Path(video_path)
  if video_path.suffix.lower() != ".mp4":
    raise ValueError("accepted extension is .mp4, got " + video_path.suffix)
  own_package = video_path.resolve().parent
  if own_package.parent == Path(output_folder).resolve() and video_path.stem == own_package.name:
    log("  --video is the MP4 of package '" + own_package.name + "'; the package is reused, no copy is made.")
    retVal = {"package": own_package, "name": own_package.name, "info": {}, "url": ""}
    return retVal
  info = {}
  if info_json:
    info = json.loads(Path(info_json).read_text(encoding="utf-8"))
  file_date = time.strftime("%Y-%m-%d", time.localtime(video_path.stat().st_mtime))
  record = dict(info)
  record.setdefault("title", video_path.stem)
  record.setdefault("upload_date", file_date.replace("-", ""))
  record.setdefault("duration", 0)
  normalized = normalize_info(record, "")
  package_name = shorten_title_for_path_limit(output_folder, build_package_name(normalized))
  package_name = resolve_package_collision(output_folder, package_name, normalized["video_id"])
  package = Path(output_folder) / package_name
  package.mkdir(parents=True, exist_ok=True)
  target = package / (package_name + ".mp4")
  if not target.exists():
    shutil.copy2(video_path, target)
  if info:
    write_json_atomic(package / "_extracted" / "info.json", info)
  retVal = {"package": package, "name": package_name, "info": normalized, "url": ""}
  return retVal

# ----------------------------------------- END: R3 phase A --------------------------------------------------------------------


# ----------------------------------------- START: R5 scan ---------------------------------------------------------------------

def ink_mask(gray):
  """Boolean mask of pixels deviating from the frame median gray by more than the ink threshold."""
  retVal = np.abs(gray.astype(np.int16) - int(np.median(gray))) > INK_THRESHOLD
  return retVal


def dhash64(gray):
  """64-bit difference hash: 9x8 gray, one bit per horizontal neighbour pair."""
  small = np.asarray(Image.fromarray(gray).resize((9, 8), Image.BILINEAR), dtype=np.int16)
  bits = small[:, 1:] > small[:, :-1]
  retVal = 0
  for bit in bits.flatten():
    retVal = (retVal << 1) | int(bit)
  return retVal


def sharpness(gray):
  """Variance of the Laplacian of the frame."""
  retVal = float(ndimage.laplace(gray.astype(np.float32)).var())
  return retVal


def scan_video(mp4_path, ffmpeg_path, ffprobe_path):
  """One decode pass at the scan rate and width; ink masks, dHash, sharpness, and the region mask."""
  source_width, source_height, duration = probe_video(mp4_path, ffprobe_path)
  height = target_height(source_width, source_height, SCAN_WIDTH)
  command = [str(ffmpeg_path), "-nostdin", "-hide_banner", "-loglevel", "error", "-i", str(mp4_path),
             "-vf", "fps=%g,scale=%d:%d" % (SCAN_FPS, SCAN_WIDTH, height), "-pix_fmt", "gray", "-f", "rawvideo", "-"]
  frame_bytes = SCAN_WIDTH * height
  inks_packed = []
  hashes = []
  sharpness_values = []
  change_counts = np.zeros((height, SCAN_WIDTH), dtype=np.int32)
  previous = None
  started = time.perf_counter()
  process = subprocess.Popen(command, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, bufsize=frame_bytes)
  try:
    while True:
      chunk = process.stdout.read(frame_bytes)
      if len(chunk) < frame_bytes:
        break
      gray = np.frombuffer(chunk, dtype=np.uint8).reshape(height, SCAN_WIDTH).copy()
      inks_packed.append(np.packbits(ink_mask(gray).reshape(-1)).tobytes())
      hashes.append(dhash64(gray))
      sharpness_values.append(sharpness(gray))
      if previous is not None:
        moved = np.abs(gray.astype(np.int16) - previous.astype(np.int16)) > REGION_CHANGE
        change_counts += moved.astype(np.int32)
      previous = gray
  finally:
    process.stdout.close()
    process.wait(timeout=120)
  frame_count = len(hashes)
  region_mask = None
  if frame_count > 1:
    region_mask = (change_counts / float(frame_count - 1)) > REGION_SHARE
  retVal = {
    "width": SCAN_WIDTH, "height": height, "fps": SCAN_FPS, "duration": duration, "frame_count": frame_count,
    "inks_packed": inks_packed, "hashes": hashes, "sharpness": sharpness_values, "region_mask": region_mask,
    "timing": {"scan_s": round(time.perf_counter() - started, 1)},
  }
  return retVal


def unpack_ink(scan, index):
  """Ink mask of one analysis frame with the region mask applied."""
  size = scan["width"] * scan["height"]
  packed = np.frombuffer(scan["inks_packed"][index], dtype=np.uint8)
  ink = np.unpackbits(packed)[:size].reshape(scan["height"], scan["width"]).astype(bool)
  if scan["region_mask"] is not None:
    ink &= ~scan["region_mask"]
  return ink


def write_scan_summary(scan, path):
  """Summary statistics of the scan; the packed ink masks stay in memory."""
  share = 0.0
  if scan["region_mask"] is not None:
    share = round(float(np.count_nonzero(scan["region_mask"])) / scan["region_mask"].size, 4)
  summary = {
    "frame_count": scan["frame_count"], "fps": scan["fps"], "width": scan["width"], "height": scan["height"],
    "duration": round(scan["duration"], 2), "region_masked_share": share, "timing": scan["timing"],
  }
  write_json_atomic(path, summary)
  return summary

# ----------------------------------------- END: R5 scan -----------------------------------------------------------------------


# ----------------------------------------- START: R6 selection -----------------------------------------------------------------

def hamming_distance(first, second):
  """Number of differing bits of two 64-bit hashes."""
  retVal = bin(first ^ second).count("1")
  return retVal


def lost_ink_blobs(ink_a, ink_b, dilation=DILATION_PIXELS):
  """Sizes in pixels of A's ink blobs outside B's ink dilated by the given pixels, largest first."""
  covered = ndimage.binary_dilation(ink_b, iterations=dilation) if dilation > 0 else ink_b
  lost = ink_a & ~covered
  labels, count = ndimage.label(lost, structure=np.ones((3, 3), dtype=bool))
  if count == 0:
    return []
  sizes = ndimage.sum(lost, labels, index=np.arange(1, count + 1))
  retVal = sorted((int(size) for size in sizes), reverse=True)
  return retVal


def growth(ink_a, ink_b):
  """|ink(B)| / |ink(A)|; 0.0 when A holds no ink."""
  count_a = int(np.count_nonzero(ink_a))
  if count_a == 0:
    return 0.0
  retVal = float(np.count_nonzero(ink_b)) / count_a
  return retVal


def ink_grid(ink):
  """Ink share of every cell of a 16x9 grid."""
  height, width = ink.shape
  retVal = np.zeros((GRID_ROWS, GRID_COLUMNS), dtype=np.float32)
  for row in range(GRID_ROWS):
    top = int(round(row * height / GRID_ROWS))
    bottom = int(round((row + 1) * height / GRID_ROWS))
    for column in range(GRID_COLUMNS):
      left = int(round(column * width / GRID_COLUMNS))
      right = int(round((column + 1) * width / GRID_COLUMNS))
      cell = ink[top:bottom, left:right]
      if cell.size:
        retVal[row, column] = float(np.count_nonzero(cell)) / cell.size
  return retVal


def grid_distance(first, second):
  """Mean absolute difference of two ink grids."""
  retVal = float(np.mean(np.abs(first - second)))
  return retVal


def change_between(scan, previous_index, current_index, noise_size):
  """True when a lost or a new blob between two analysis frames is larger than the noise size."""
  previous_ink = unpack_ink(scan, previous_index)
  current_ink = unpack_ink(scan, current_index)
  lost = lost_ink_blobs(previous_ink, current_ink)
  if lost and lost[0] > noise_size:
    return True
  new = lost_ink_blobs(current_ink, previous_ink)
  retVal = bool(new) and new[0] > noise_size
  return retVal


def segment_states(scan, noise_size):
  """Raw runs between change points, then the debounce and the short-state rule."""
  hashes = scan["hashes"]
  frame_count = scan["frame_count"]
  raw = []
  start = 0
  for index in range(1, frame_count):
    cut = hamming_distance(hashes[index], hashes[index - 1]) >= CUT_DISTANCE
    if cut or change_between(scan, index - 1, index, noise_size):
      raw.append({"start": start, "end": index - 1})
      start = index
  raw.append({"start": start, "end": frame_count - 1})
  debounce_frames = max(1, int(round(DEBOUNCE_SECONDS * SCAN_FPS)))
  states = []
  index = 0
  while index < len(raw):
    state = raw[index]
    length = state["end"] - state["start"] + 1
    if length < debounce_frames and index + 1 < len(raw):
      next_state = raw[index + 1]
      if not change_between(scan, state["end"], next_state["end"], noise_size):
        next_state["start"] = state["start"]
        index += 1
        continue
    states.append(state)
    index += 1
  return states


def find_cuts(scan):
  """Frame indices where a shot starts."""
  hashes = scan["hashes"]
  retVal = [0]
  for index in range(1, len(hashes)):
    if hamming_distance(hashes[index], hashes[index - 1]) >= CUT_DISTANCE:
      retVal.append(index)
  return retVal


def shot_ranges(cuts, frame_count):
  """Frame ranges of the shots between cuts."""
  retVal = []
  for position, start in enumerate(cuts):
    end = cuts[position + 1] - 1 if position + 1 < len(cuts) else frame_count - 1
    retVal.append({"start": start, "end": end})
  return retVal


def merge_short_shots(shots):
  """Merge shots shorter than the debounce into the previous shot."""
  minimum = max(1, int(round(DEBOUNCE_SECONDS * SCAN_FPS)))
  retVal = []
  for shot in shots:
    length = shot["end"] - shot["start"] + 1
    if retVal and length < minimum:
      retVal[-1]["end"] = shot["end"]
      continue
    retVal.append({"start": shot["start"], "end": shot["end"]})
  return retVal


def classify_shots(shots, states):
  """Mark a shot as camera footage when it holds more states per minute than the shot rate."""
  for shot in shots:
    inside = 0
    for state in states:
      if shot["start"] <= state["start"] <= shot["end"]:
        inside += 1
    duration = max(2.0, (shot["end"] - shot["start"] + 1) / float(SCAN_FPS))
    shot["state_count"] = inside
    shot["states_per_minute"] = inside / (duration / 60.0)
    shot["camera"] = shot["states_per_minute"] > SHOT_RATE
  return shots


def compare_states(scan, first_index, second_index, noise_size):
  """Lost-ink flag, largest lost blob, and growth between two state ends."""
  first_ink = unpack_ink(scan, first_index)
  second_ink = unpack_ink(scan, second_index)
  blobs = lost_ink_blobs(first_ink, second_ink)
  largest = blobs[0] if blobs else 0
  retVal = {"lost": largest > noise_size, "largest_blob": largest, "growth": growth(first_ink, second_ink)}
  return retVal


def representative_frame(state, sharpness_values):
  """Sharpest frame in the last 60% of the state."""
  length = state["end"] - state["start"] + 1
  first = state["start"] + int(length * (1.0 - REPRESENTATIVE_TAIL))
  best = first
  for index in range(first, state["end"] + 1):
    if sharpness_values[index] > sharpness_values[best]:
      best = index
  retVal = best
  return retVal


def sharpest_frame(start, end, sharpness_values):
  """Sharpest frame of a range."""
  best = start
  for index in range(start, end + 1):
    if sharpness_values[index] > sharpness_values[best]:
      best = index
  retVal = best
  return retVal


def in_camera_range(camera_ranges, frame):
  """The camera shot that holds a frame, or None."""
  for shot in camera_ranges:
    if shot["start"] <= frame <= shot["end"]:
      return shot
  return None


def build_entries(scan, states, camera_ranges, noise_size):
  """One scene entry per camera shot and one chain per slide run."""
  entries = []
  index = 0
  while index < len(states):
    state = states[index]
    camera = in_camera_range(camera_ranges, state["start"])
    if camera is not None:
      entries.append({"kind": "scene", "start": camera["start"], "end": camera["end"], "shot": camera, "chain": []})
      while index < len(states) and states[index]["start"] <= camera["end"]:
        index += 1
      continue
    chain = [state]
    while index + 1 < len(states):
      next_state = states[index + 1]
      if in_camera_range(camera_ranges, next_state["start"]) is not None:
        break
      comparison = compare_states(scan, state["end"], next_state["end"], noise_size)
      if comparison["lost"]:
        state["break_comparison"] = comparison
        break
      state["merge_comparison"] = comparison
      chain.append(next_state)
      index += 1
      state = next_state
    entries.append({"kind": "slide", "start": chain[0]["start"], "end": chain[-1]["end"], "chain": chain})
    index += 1
  return entries


def find_repeat(candidate, earlier):
  """Index of an earlier COSF with the same content, or None."""
  for position, other in enumerate(earlier):
    if hamming_distance(candidate["hash"], other["hash"]) > REPEAT_HASH_DISTANCE:
      continue
    if grid_distance(candidate["grid"], other["grid"]) <= REPEAT_GRID_DISTANCE:
      return position
  return None


def pair_statistics(scan, noise_size):
  """Largest lost or new blob and the change flag for every consecutive frame pair."""
  largest = [0]
  changed = [False]
  for index in range(1, scan["frame_count"]):
    previous_ink = unpack_ink(scan, index - 1)
    current_ink = unpack_ink(scan, index)
    lost = lost_ink_blobs(previous_ink, current_ink)
    new = lost_ink_blobs(current_ink, previous_ink)
    top = max(lost[0] if lost else 0, new[0] if new else 0)
    largest.append(top)
    changed.append(top > noise_size)
  retVal = {"largest": largest, "changed": changed}
  return retVal


def change_share_per_shot(shots, changed):
  """Share of frame pairs inside each shot whose largest blob exceeds the noise size."""
  retVal = []
  for shot in shots:
    pairs = 0
    hits = 0
    for index in range(shot["start"] + 1, shot["end"] + 1):
      pairs += 1
      if changed[index]:
        hits += 1
    retVal.append(hits / float(pairs) if pairs else 0.0)
  return retVal


def apply_dwell(records, scan):
  """Turn merged slide states displayed at least the dwell time into COSF; returns their times."""
  sharpness_values = scan["sharpness"]
  kept = []
  for record in records:
    if record["decision"] != "merged_into" or record.get("kind") == "scene":
      continue
    if record["end"] - record["start"] + 1.0 / SCAN_FPS < DWELL_SECONDS:
      continue
    state = {"start": int(round(record["start"] * SCAN_FPS)), "end": int(round(record["end"] * SCAN_FPS))}
    representative = representative_frame(state, sharpness_values)
    record["decision"] = "cosf"
    record["kind"] = "slide"
    record["route"] = "vision"
    record.pop("target", None)
    record["representative"] = representative
    record["representative_t"] = round(representative / float(SCAN_FPS), 2)
    record["reason"] = "dwell %.1f s" % (record["end"] - record["start"] + 1.0 / SCAN_FPS)
    kept.append(record["representative_t"])
  return kept


def apply_camera_test(records, shots, shares, scan):
  """Keep one sharpest COSF per camera shot; returns the camera shot count and the merge count."""
  sharpness_values = scan["sharpness"]
  camera_shots = 0
  merged = 0
  for index, shot in enumerate(shots):
    if shares[index] <= CAMERA_SHARE or (shot["end"] - shot["start"] + 1) / float(SCAN_FPS) < CAMERA_MIN_SECONDS:
      continue
    camera_shots += 1
    inside = []
    for record in records:
      if record["decision"] == "cosf" and shot["start"] <= record.get("representative", -1) <= shot["end"]:
        inside.append(record)
    if len(inside) < 2:
      continue
    best = inside[0]
    for record in inside:
      if sharpness_values[record["representative"]] > sharpness_values[best["representative"]]:
        best = record
    for record in inside:
      if record is best:
        continue
      record["decision"] = "merged_into"
      record["target"] = best["state_id"]
      record["kind"] = "scene"
      record["reason"] = "camera shot %d, merged into state %d" % (index + 1, best["state_id"])
      merged += 1
    best["kind"] = "scene"
    best["reason"] = "camera shot %d, sharpest of %d candidates" % (index + 1, len(inside))
  retVal = (camera_shots, merged)
  return retVal


def assign_ownership(records, duration):
  """Follow target links, fix repeat targets, and set the display interval of every COSF."""
  by_id = {}
  for record in records:
    by_id[record["state_id"]] = record
  for record in records:
    owner = record
    guard = 0
    while owner.get("decision") == "merged_into" and guard < 100:
      owner = by_id.get(owner.get("target"), owner)
      guard += 1
    record["owner"] = owner["state_id"]
  for record in records:
    if record["decision"] != "repeat":
      continue
    owner = by_id.get(record.get("target"), record)
    guard = 0
    while owner.get("decision") == "merged_into" and guard < 100:
      owner = by_id.get(owner.get("target"), owner)
      guard += 1
    record["target"] = owner["state_id"]
    record["cosf_id"] = owner.get("cosf_id", record.get("cosf_id", ""))
    record["reason"] = "same content as state %d" % owner["state_id"]
  cosf_records = []
  for record in records:
    if record["decision"] in ("cosf", "repeat"):
      cosf_records.append(record)
  starts = {}
  for record in cosf_records:
    first = record["start"]
    for other in records:
      if other["owner"] == record["state_id"] and other["start"] < first:
        first = other["start"]
    starts[record["state_id"]] = round(first, 2)
  cosf_records.sort(key=lambda item: (starts[item["state_id"]], item["state_id"]))
  for position in range(len(cosf_records)):
    end = duration
    if position + 1 < len(cosf_records):
      end = starts[cosf_records[position + 1]["state_id"]]
    cosf_records[position]["interval"] = [starts[cosf_records[position]["state_id"]], round(end, 2)]
  return cosf_records


def assign_cosf_ids(records):
  """Unique cosf_id per COSF from its representative time; collisions get _b, _c."""
  used = {}
  for record in records:
    if record["decision"] != "cosf":
      continue
    base = "c_%0.1f" % record["representative_t"]
    candidate = base
    suffix = "b"
    while candidate in used:
      candidate = base + "_" + suffix
      suffix = chr(ord(suffix) + 1)
    used[candidate] = True
    record["cosf_id"] = candidate
  return used


def select_cosf(scan):
  """Run the selection steps of SP01 section 8.7 and return the cosf.json document."""
  started = time.perf_counter()
  noise_size = NOISE_SIZE
  states = segment_states(scan, noise_size)
  cuts = find_cuts(scan)
  shots = merge_short_shots(shot_ranges(cuts, scan["frame_count"]))
  shots = classify_shots(shots, states)
  camera_ranges = []
  for shot in shots:
    if shot["camera"]:
      camera_ranges.append(shot)
  entries = build_entries(scan, states, camera_ranges, noise_size)
  records = []
  state_id = 0
  chain_id = 0
  for entry in entries:
    chain_id += 1
    if entry["kind"] == "scene":
      state_id += 1
      representative = sharpest_frame(entry["start"], entry["end"], scan["sharpness"])
      record = {
        "state_id": state_id, "start": round(entry["start"] / float(SCAN_FPS), 2), "end": round(entry["end"] / float(SCAN_FPS), 2),
        "chain_id": chain_id, "decision": "cosf", "kind": "scene", "route": "vision", "representative": representative,
        "representative_t": round(representative / float(SCAN_FPS), 2),
        "reason": "camera shot, %d states in %.0f s, %.1f states per minute" % (
          entry["shot"]["state_count"], (entry["end"] - entry["start"] + 1) / float(SCAN_FPS), entry["shot"]["states_per_minute"]),
      }
      records.append(record)
      continue
    chain = entry["chain"]
    for position, state in enumerate(chain):
      state_id += 1
      if position + 1 < len(chain):
        comparison = state.get("merge_comparison") or {}
        records.append({
          "state_id": state_id, "start": round(state["start"] / float(SCAN_FPS), 2), "end": round(state["end"] / float(SCAN_FPS), 2),
          "chain_id": chain_id, "decision": "merged_into", "kind": "merged", "target": state_id + 1,
          "reason": "no lost blob above %d px, growth %.2f" % (noise_size, comparison.get("growth", 0.0)),
        })
        continue
      representative = representative_frame(state, scan["sharpness"])
      comparison = state.get("break_comparison")
      if comparison is None:
        reason = "final state of chain %d (%d states)" % (chain_id, len(chain))
      else:
        reason = "lost blob %d px against the next state" % comparison["largest_blob"]
      records.append({
        "state_id": state_id, "start": round(state["start"] / float(SCAN_FPS), 2), "end": round(state["end"] / float(SCAN_FPS), 2),
        "chain_id": chain_id, "decision": "cosf", "kind": "slide", "route": "vision", "representative": representative,
        "representative_t": round(representative / float(SCAN_FPS), 2), "reason": reason,
      })
  earlier = []
  for record in records:
    if record["decision"] != "cosf":
      continue
    ink = unpack_ink(scan, record["representative"])
    candidate = {"hash": scan["hashes"][record["representative"]], "grid": ink_grid(ink), "state_id": record["state_id"]}
    position = find_repeat(candidate, earlier)
    if position is not None:
      record["decision"] = "repeat"
      record["kind"] = "repeat"
      record["route"] = "reference"
      record["target"] = earlier[position]["state_id"]
      record["reason"] = "same content as state %d" % earlier[position]["state_id"]
      continue
    earlier.append(candidate)
  dwell_kept = apply_dwell(records, scan)
  pairs = pair_statistics(scan, noise_size)
  shares = change_share_per_shot(shots, pairs["changed"])
  camera_shots, camera_merged = apply_camera_test(records, shots, shares, scan)
  assign_cosf_ids(records)
  cosf_records = assign_ownership(records, scan["duration"])
  shot_records = []
  for index, shot in enumerate(shots):
    shot_records.append({
      "shot": index + 1, "start": round(shot["start"] / float(SCAN_FPS), 2), "end": round(shot["end"] / float(SCAN_FPS), 2),
      "change_share": round(shares[index], 3), "camera": bool(shot["camera"]),
      "camera_test": bool(shares[index] > CAMERA_SHARE and (shot["end"] - shot["start"] + 1) / float(SCAN_FPS) >= CAMERA_MIN_SECONDS),
    })
  counts = {"states": len(records), "cosf": 0, "slide": 0, "scene": 0, "repeat": 0}
  for record in cosf_records:
    counts["cosf"] += 1
    if record["decision"] == "repeat":
      counts["repeat"] += 1
    elif record["kind"] == "scene":
      counts["scene"] += 1
    else:
      counts["slide"] += 1
  retVal = {
    "fps": SCAN_FPS, "duration": round(scan["duration"], 2), "frame_count": scan["frame_count"], "noise_size": noise_size,
    "steps": list(SELECTION_STEPS),
    "thresholds": {
      "noise_size": noise_size, "dilation": DILATION_PIXELS, "debounce_s": DEBOUNCE_SECONDS, "cut_distance": CUT_DISTANCE,
      "shot_rate": SHOT_RATE, "region_share": REGION_SHARE, "region_change": REGION_CHANGE, "repeat_hash": REPEAT_HASH_DISTANCE,
      "repeat_grid": REPEAT_GRID_DISTANCE, "dwell_s": DWELL_SECONDS, "camera_share": CAMERA_SHARE, "camera_min_s": CAMERA_MIN_SECONDS,
      "representative_tail": REPRESENTATIVE_TAIL,
    },
    "counts": counts, "shots": shot_records, "states": records, "cosf": cosf_records,
    "dwell_kept": dwell_kept, "camera_shots": camera_shots, "camera_merged": camera_merged,
    "timing": {"selection_s": round(time.perf_counter() - started, 1)},
  }
  return retVal

# ----------------------------------------- END: R6 selection -------------------------------------------------------------------


# ----------------------------------------- START: R7 export --------------------------------------------------------------------

def export_cosf(mp4_path, cosf_document, folder, ffmpeg_path, ffprobe_path):
  """One JPG per non-repeat COSF at its representative time, source resolution up to 720p."""
  folder = Path(folder)
  folder.mkdir(parents=True, exist_ok=True)
  source_width, source_height, _ = probe_video(mp4_path, ffprobe_path)
  scale = []
  if source_height > EXPORT_MAX_HEIGHT:
    scale = ["-vf", "scale=-2:%d" % EXPORT_MAX_HEIGHT]
  exported = 0
  skipped = 0
  failed = []
  for record in cosf_document["cosf"]:
    if record["decision"] == "repeat":
      continue
    path = folder / (record["cosf_id"] + ".jpg")
    if path.exists():
      skipped += 1
      continue
    temp_path = folder / (record["cosf_id"] + ".tmp.jpg")
    command = [str(ffmpeg_path), "-nostdin", "-hide_banner", "-loglevel", "error", "-y", "-ss", "%.3f" % record["representative_t"],
               "-i", str(mp4_path), "-frames:v", "1"] + scale + ["-q:v", str(EXPORT_QUALITY), str(temp_path)]
    completed = subprocess.run(command, capture_output=True, timeout=120)
    if completed.returncode == 0 and temp_path.exists() and temp_path.stat().st_size > 0:
      replace_with_retry(temp_path, path)
      exported += 1
      continue
    if temp_path.exists():
      temp_path.unlink()
    failed.append(record["cosf_id"])
  retVal = {"exported": exported, "skipped": skipped, "failed": failed}
  return retVal

# ----------------------------------------- END: R7 export ----------------------------------------------------------------------


# ----------------------------------------- START: R4 audio ---------------------------------------------------------------------

def extract_wav(mp4_path, wav_path, ffmpeg_path):
  """16 kHz mono PCM WAV from the first audio stream."""
  wav_path = Path(wav_path)
  wav_path.parent.mkdir(parents=True, exist_ok=True)
  command = [str(ffmpeg_path), "-nostdin", "-hide_banner", "-loglevel", "error", "-y", "-i", str(mp4_path),
             "-vn", "-ac", "1", "-ar", "16000", "-c:a", "pcm_s16le", str(wav_path)]
  completed = subprocess.run(command, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=3600)
  if completed.returncode != 0 or not wav_path.exists():
    raise RuntimeError("audio extraction failed: " + completed.stderr.strip()[-300:])
  return wav_path


def read_wav_duration(wav_path):
  """Duration in seconds from the WAV header."""
  with wave.open(str(wav_path), "rb") as handle:
    retVal = handle.getnframes() / float(handle.getframerate())
  return retVal


def load_recognizer(models_folder):
  """Parakeet TDT INT8 with Silero VAD, loaded from the model folder."""
  os.environ["HF_HOME"] = str(Path(models_folder) / "hf")
  import onnx_asr
  vad = onnx_asr.load_vad(VAD_NAME)
  asr = onnx_asr.load_model(PARAKEET_MODEL, quantization=PARAKEET_QUANTIZATION, providers=["CPUExecutionProvider"])
  retVal = asr.with_vad(vad).with_timestamps()
  return retVal


def merge_tokens(tokens, timestamps, logprobs, segment_start, segment_end):
  """Merge the sub-word tokens of one segment into words with absolute times."""
  words = []
  current = None
  count = len(tokens)
  for index in range(count):
    token = tokens[index]
    if not token:
      continue
    start = segment_start + timestamps[index]
    end = segment_start + timestamps[index + 1] if index + 1 < count else segment_end
    if token[0] in WORD_MARKERS or current is None:
      if current is not None:
        words.append(current)
      current = {"text": token.lstrip(" \u2581"), "start": start, "end": end, "logprob": []}
    else:
      current["text"] += token
      current["end"] = end
    if logprobs and index < len(logprobs) and logprobs[index] is not None:
      current["logprob"].append(logprobs[index])
  if current is not None:
    words.append(current)
  retVal = []
  for word in words:
    if not word["text"]:
      continue
    values = word.pop("logprob")
    word["logprob"] = round(sum(values) / len(values), 4) if values else None
    retVal.append(word)
  return retVal


def recognize(model, wav_path):
  """Words with start, end, and logprob from one WAV file."""
  words = []
  for segment in model.recognize(str(wav_path)):
    tokens = segment.tokens or []
    timestamps = segment.timestamps or []
    logprobs = getattr(segment, "logprobs", None) or []
    if tokens and timestamps:
      words.extend(merge_tokens(tokens, timestamps, logprobs, segment.start, segment.end))
  return words


def build_sentences(words, pause_break_s=SENTENCE_PAUSE_SECONDS):
  """Group words into sentences at sentence punctuation or a pause above the break."""
  sentences = []
  current = []
  count = len(words)
  for index in range(count):
    word = words[index]
    current.append(word)
    text = word["text"]
    ends = text.endswith(SENTENCE_END) or text.endswith('."') or text.endswith(".)")
    gap = words[index + 1]["start"] - word["end"] if index + 1 < count else 0.0
    if ends or gap > pause_break_s:
      sentences.append({"start": current[0]["start"], "end": current[-1]["end"], "text": " ".join(item["text"] for item in current)})
      current = []
  if current:
    sentences.append({"start": current[0]["start"], "end": current[-1]["end"], "text": " ".join(item["text"] for item in current)})
  return sentences


def load_glossary(info, glossary_file):
  """Glossary terms from the video tags plus the lines of an optional file."""
  terms = []
  seen = {}
  for tag in info.get("tags") or []:
    for token in TOKEN_PATTERN.findall(tag):
      body = token.strip(EDGE_CHARACTERS)
      if len(body) < 3 or body.isdigit() or body.lower() in COMMON_WORDS:
        continue
      if body.lower() in seen:
        continue
      seen[body.lower()] = True
      terms.append(body)
  if glossary_file:
    path = Path(glossary_file)
    try:
      text = path.read_text(encoding="utf-8")
    except UnicodeDecodeError:
      raise ArgumentError("glossary file is not UTF-8: " + str(path))
    for line in text.splitlines():
      body = line.strip()
      if not body or body.startswith("#") or body.lower() in seen:
        continue
      seen[body.lower()] = True
      terms.append(body)
  retVal = sorted(terms, key=lambda term: term.lower())
  return retVal


def ratio_of(left, right):
  """difflib similarity, 0.0 when the length bound already rules out a match."""
  if not left or not right:
    return 0.0
  bound = 2.0 * min(len(left), len(right)) / (len(left) + len(right))
  if bound < 0.5:
    return 0.0
  retVal = difflib.SequenceMatcher(None, left, right).ratio()
  return retVal


def correct_terms(words, glossary, threshold=GLOSSARY_THRESHOLD):
  """Replace recognized words and n-grams by glossary terms; returns the words and the log."""
  by_letter = {}
  for term in glossary:
    by_letter.setdefault(term[0].lower(), []).append(term)
  known = set(term.lower() for term in glossary)
  corrected = []
  log_entries = []
  index = 0
  count = len(words)
  while index < count:
    replaced = False
    for size in (3, 2, 1):
      if index + size > count:
        continue
      span = words[index:index + size]
      original = " ".join(item["text"] for item in span)
      core = original.rstrip(EDGE_CHARACTERS)
      tail = original[len(core):]
      key = core.lower()
      if not key or key in known:
        continue
      if size == 1 and len(key) < 3:
        continue
      if size == 1 and key in COMMON_WORDS:
        continue
      best = None
      candidates = list(by_letter.get(key[0], []))
      partner = DEVOICING_FIRST_LETTERS.get(key[0])
      if partner:
        candidates.extend(by_letter.get(partner, []))
      for term in candidates:
        if len(term.split()) != size:
          continue
        if term + tail == original:
          continue
        ratio = ratio_of(key, term.lower())
        if ratio < threshold:
          continue
        if best is None or ratio > best[0]:
          best = (ratio, term)
      if best is None:
        continue
      ratio, term = best
      corrected.append({"text": term + tail, "start": span[0]["start"], "end": span[-1]["end"], "logprob": span[0]["logprob"]})
      log_entries.append({"from": original, "to": term + tail, "source": "tag", "similarity": round(ratio, 3), "start": round(span[0]["start"], 3)})
      index += size
      replaced = True
      break
    if replaced:
      continue
    corrected.append(dict(words[index]))
    index += 1
  retVal = (corrected, log_entries)
  return retVal


def run_audio_branch(package, settings, state, signatures, errors):
  """S2, S3, and S3b of one package; runs in a worker thread and stores its exception."""
  try:
    package = Path(package)
    extracted = package / "_extracted"
    mp4_path = package / (package.name + ".mp4")
    wav_path = extracted / "audio.wav"
    info = read_json(extracted / "info.json", {}) or {}
    ffmpeg_path = find_binary("ffmpeg", settings["tools_folder"])
    ffprobe_path = find_binary("ffprobe", settings["tools_folder"])

    def stage_s2():
      if not has_audio_stream(mp4_path, ffprobe_path):
        state.add_warning("no audio stream: the transcript holds frames only")
        write_json_atomic(extracted / "asr.json", {"recognizer": PARAKEET_MODEL, "words": [], "sentences": [], "corrections": [], "duration_s": 0.0})
        return
      extract_wav(mp4_path, wav_path, ffmpeg_path)

    run_stage(state, "S2", signatures["S2"], stage_s2)
    if not wav_path.exists():
      run_stage(state, "S3", signatures["S3"], lambda: None)
      run_stage(state, "S3b", signatures["S3b"], lambda: None)
      return
    duration = read_wav_duration(wav_path)
    words_holder = {}

    def stage_s3():
      started = time.perf_counter()
      model = load_recognizer(settings["models_folder"])
      words_holder["words"] = recognize(model, wav_path)
      words_holder["seconds"] = time.perf_counter() - started

    run_stage(state, "S3", signatures["S3"], stage_s3)
    if "words" not in words_holder:
      existing = read_json(extracted / "asr.json", {}) or {}
      words_holder["words"] = existing.get("words") or []
      words_holder["seconds"] = 0.0
    glossary = load_glossary(info, settings.get("glossary_file"))

    def stage_s3b():
      corrected, corrections = correct_terms(words_holder["words"], glossary)
      sentences = build_sentences(corrected)
      record = {
        "recognizer": PARAKEET_MODEL + " " + PARAKEET_QUANTIZATION, "vad": VAD_NAME, "language": info.get("language") or "",
        "duration_s": round(duration, 3), "recognize_s": round(words_holder["seconds"], 1),
        "glossary": glossary, "words": corrected,
        "sentences": [{"id": index + 1, "start": round(item["start"], 3), "end": round(item["end"], 3), "text": item["text"]} for index, item in enumerate(sentences)],
        "corrections": corrections,
      }
      write_json_atomic(extracted / "asr.json", record)

    run_stage(state, "S3b", signatures["S3b"], stage_s3b)
  except Exception as error:
    errors.append(error)

# ----------------------------------------- END: R4 audio -----------------------------------------------------------------------


# ----------------------------------------- START: R8 vision client --------------------------------------------------------------

class AuthError(Exception):
  """Raised when the endpoint rejects the key; no retry and no further request."""


def load_prompt(path):
  """Prompt text and its Version line; a missing Version line is an argument error."""
  text = Path(path).read_text(encoding="utf-8")
  version = ""
  for line in text.splitlines():
    if line.lower().startswith("version:"):
      version = line.split(":", 1)[1].strip()
      break
  if not version:
    raise ArgumentError("prompt file has no Version line: " + str(path))
  retVal = (text, version)
  return retVal


def canonical_model(model):
  """Native model id of an OpenRouter id from the fallback map; any other id unchanged."""
  for native, routed in OPENROUTER_MODELS.items():
    if routed == model:
      return native
  return model


def cache_key(jpg_path, prompt_version, model):
  """SHA-256 of the JPG bytes plus the prompt version and the canonical model id (the route does not matter)."""
  digest = hashlib.sha256()
  digest.update(Path(jpg_path).read_bytes())
  digest.update(("|" + prompt_version + "|" + canonical_model(model)).encode("utf-8"))
  retVal = digest.hexdigest()
  return retVal


def chapter_for(chapters, seconds):
  """Title of the last chapter that starts at or before the given time."""
  retVal = ""
  for chapter in chapters:
    start = float(chapter.get("start_time") or 0)
    if start <= seconds:
      retVal = chapter.get("title") or ""
  return retVal


def detect_provider(model):
  """Provider of a model id from its prefix; an id with a slash is an OpenRouter id."""
  model_lower = (model or "").lower()
  if "/" in model_lower:
    return "openrouter"
  for prefixes, name in MODEL_PREFIXES:
    for prefix in prefixes:
      if model_lower.startswith(prefix):
        return name
  raise ArgumentError("cannot detect the provider of model '" + str(model) + "'; pass --frame-provider")


def resolve_provider(model, provider, endpoint, keys=None, allow_fallback=True):
  """Provider name, endpoint, key name, shape, effective model, and fallback flag of one run."""
  keys = keys or {}
  if provider and provider != "auto":
    name = provider
  elif endpoint:
    name = "openai"
  else:
    name = detect_provider(model)
  config = PROVIDERS[name]
  retVal = {
    "provider": name, "endpoint": endpoint or config["endpoint"], "key_name": config["key"],
    "shape": config["shape"], "model": model, "fallback_used": False,
  }
  if not allow_fallback or endpoint or name == FALLBACK_PROVIDER or model not in OPENROUTER_MODELS:
    return retVal
  if keys.get(config["key"]) or not keys.get(PROVIDERS[FALLBACK_PROVIDER]["key"]):
    return retVal
  retVal["provider"] = FALLBACK_PROVIDER
  retVal["endpoint"] = PROVIDERS[FALLBACK_PROVIDER]["endpoint"]
  retVal["key_name"] = PROVIDERS[FALLBACK_PROVIDER]["key"]
  retVal["shape"] = PROVIDERS[FALLBACK_PROVIDER]["shape"]
  retVal["model"] = OPENROUTER_MODELS[model]
  retVal["fallback_used"] = True
  return retVal


def build_request(prompt_text, context, jpg_bytes, model, shape="chat"):
  """Request body of the provider shape: chat completions or Anthropic messages."""
  text = prompt_text.replace("{{VIDEO_TITLE}}", context.get("video_title") or "")
  text = text.replace("{{CHAPTER_TITLE}}", context.get("chapter_title") or "(no chapter)")
  data = base64.b64encode(jpg_bytes).decode("ascii")
  if shape == "messages":
    retVal = {
      "model": model, "max_tokens": MAX_OUTPUT_TOKENS,
      "messages": [{"role": "user", "content": [
        {"type": "image", "source": {"type": "base64", "media_type": "image/jpeg", "data": data}},
        {"type": "text", "text": text},
      ]}],
    }
    return retVal
  data_url = "data:image/jpeg;base64," + data
  retVal = {
    "model": model,
    "messages": [{"role": "user", "content": [{"type": "text", "text": text}, {"type": "image_url", "image_url": {"url": data_url}}]}],
  }
  return retVal


def stop_reason_of(data, shape="chat"):
  """Why the model stopped: stop_reason of the messages shape, finish_reason of the first chat choice."""
  if shape == "messages":
    return data.get("stop_reason") or ""
  for choice in data.get("choices") or []:
    return choice.get("finish_reason") or ""
  return ""


def answer_text(data, shape="chat"):
  """Assistant text of an answer of the provider shape."""
  if shape == "messages":
    parts = []
    for block in data.get("content") or []:
      if block.get("type") == "text" and isinstance(block.get("text"), str):
        parts.append(block["text"])
    return "".join(parts).strip()
  for choice in data.get("choices") or []:
    message = choice.get("message") or {}
    if isinstance(message.get("content"), str):
      return message["content"].strip()
  return ""


def token_counts(data, shape="chat"):
  """Input and output tokens of an answer of the provider shape."""
  usage = data.get("usage") or {}
  if shape == "messages":
    retVal = (int(usage.get("input_tokens") or 0), int(usage.get("output_tokens") or 0))
  else:
    retVal = (int(usage.get("prompt_tokens") or 0), int(usage.get("completion_tokens") or 0))
  return retVal


def answer_cost(data, model, shape="chat"):
  """USD of one answer: the reported cost when present, else tokens times the price constants."""
  usage = data.get("usage") or {}
  cost = usage.get("cost")
  if cost is not None:
    return float(cost)
  price = PRICES.get(model) or {"input": 0.10, "output": 0.50}
  tokens_in, tokens_out = token_counts(data, shape)
  retVal = (tokens_in * price["input"] + tokens_out * price["output"]) / 1000000.0
  return retVal


def send_request(client, endpoint, key, body, shape="chat"):
  """One request of the provider shape with transport retries; auth errors stop the run."""
  headers = {"Content-Type": "application/json"}
  if key:
    if shape == "messages":
      headers["x-api-key"] = key
      headers["anthropic-version"] = ANTHROPIC_VERSION
    else:
      headers["Authorization"] = "Bearer " + key
  attempts = [0.0] + [float(delay) for delay in RETRY_DELAYS]
  last_error = ""
  for delay in attempts:
    if delay:
      time.sleep(delay)
    started = time.perf_counter()
    try:
      response = client.post(endpoint, headers=headers, json=body)
    except Exception as error:
      last_error = type(error).__name__ + ": " + str(error)[:200]
      continue
    seconds = time.perf_counter() - started
    if response.status_code in (401, 403):
      return {"ok": False, "auth": True, "text": "", "tokens_in": 0, "tokens_out": 0, "usd": 0.0, "seconds": seconds, "error": "HTTP %d" % response.status_code}
    if response.status_code == 429 or response.status_code >= 500:
      last_error = "HTTP %d" % response.status_code
      continue
    if response.status_code >= 400:
      return {"ok": False, "auth": False, "text": "", "tokens_in": 0, "tokens_out": 0, "usd": 0.0, "seconds": seconds, "error": "HTTP %d %s" % (response.status_code, response.text[:200])}
    try:
      data = response.json()
    except Exception:
      last_error = "answer is not JSON"
      continue
    text = answer_text(data, shape)
    stop = stop_reason_of(data, shape)
    outcome = ""
    if stop in REFUSAL_STOPS:
      text = REFUSAL_MARKER
      outcome = "refused"
    elif not text:
      return {"ok": False, "auth": False, "text": "", "tokens_in": 0, "tokens_out": 0, "usd": 0.0, "seconds": seconds, "error": "empty answer", "outcome": ""}
    elif stop in TRUNCATION_STOPS:
      text = text + "\n\n" + TRUNCATION_MARKER
      outcome = "truncated"
    tokens_in, tokens_out = token_counts(data, shape)
    retVal = {
      "ok": True, "auth": False, "text": text, "tokens_in": tokens_in,
      "tokens_out": tokens_out, "usd": round(answer_cost(data, body.get("model") or "", shape), 6),
      "seconds": round(seconds, 2), "error": "", "outcome": outcome,
    }
    return retVal
  retVal = {"ok": False, "auth": False, "text": "", "tokens_in": 0, "tokens_out": 0, "usd": 0.0, "seconds": 0.0,
            "error": last_error + " after %d attempts" % len(attempts), "outcome": ""}
  return retVal


def pending_frames(package, cosf_document, settings):
  """COSF with route vision whose cache key has no cached result, plus the cached count."""
  extracted = Path(package) / "_extracted"
  frames_folder = extracted / "frames_md"
  index = read_json(frames_folder / "_index.json", {}) or {}
  prompt_text, prompt_version = load_prompt(settings["prompt_path"])
  pending = []
  cached = 0
  stale = 0
  for record in cosf_document["cosf"]:
    if record["route"] != "vision":
      continue
    jpg_path = extracted / "cosf" / (record["cosf_id"] + ".jpg")
    if not jpg_path.exists():
      continue
    key = cache_key(jpg_path, prompt_version, settings["frame_model"])
    entry = index.get(record["cosf_id"]) or {}
    present = (frames_folder / (record["cosf_id"] + ".md")).exists()
    if entry.get("cache_key") == key and present:
      cached += 1
      continue
    if present:
      stale += 1
    pending.append({"record": record, "jpg_path": jpg_path, "key": key})
  retVal = {"pending": pending, "cached": cached, "stale": stale, "prompt_version": prompt_version, "prompt_text": prompt_text}
  return retVal


def transcribe_frames(package, cosf_document, settings, state):
  """One request per pending COSF; each answer is cached as it arrives."""
  extracted = Path(package) / "_extracted"
  frames_folder = extracted / "frames_md"
  frames_folder.mkdir(parents=True, exist_ok=True)
  index_path = frames_folder / "_index.json"
  index = read_json(index_path, {}) or {}
  cost_path = extracted / "cost.json"
  cost = read_json(cost_path, []) or []
  info = read_json(extracted / "info.json", {}) or {}
  chapters = info.get("chapters") or []
  work = pending_frames(package, cosf_document, settings)
  lock = threading.Lock()
  stop = {"auth": False}
  results = {"requests": 0, "failed": 0, "usd": 0.0, "errors": [], "notes": []}
  if not work["pending"]:
    retVal = {"requests": 0, "failed": 0, "usd": 0.0, "cached": work["cached"], "errors": [], "auth": False}
    return retVal

  def run_one(task):
    if stop["auth"]:
      return
    record = task["record"]
    context = {"video_title": info.get("title") or "", "chapter_title": chapter_for(chapters, record["representative_t"])}
    shape = settings.get("frame_shape") or "chat"
    body = build_request(work["prompt_text"], context, task["jpg_path"].read_bytes(), settings["frame_model"], shape)
    answer = send_request(client, settings["frame_endpoint"], settings["frame_key"], body, shape)
    if answer["auth"]:
      with lock:
        stop["auth"] = True
        results["errors"].append({"cosf_id": record["cosf_id"], "error": answer["error"]})
      return
    if not answer["ok"]:
      with lock:
        results["failed"] += 1
        results["errors"].append({"cosf_id": record["cosf_id"], "error": answer["error"]})
      return
    with lock:
      write_text_atomic(frames_folder / (record["cosf_id"] + ".md"), answer["text"] + "\n")
      index[record["cosf_id"]] = {"cache_key": task["key"], "model": settings["frame_model"], "prompt_version": work["prompt_version"], "seconds": answer["seconds"]}
      write_json_atomic(index_path, index)
      cost.append({
        "cosf_id": record["cosf_id"], "cache_key": task["key"][:12], "model": settings["frame_model"],
        "prompt_version": work["prompt_version"], "input_tokens": answer["tokens_in"], "output_tokens": answer["tokens_out"],
        "usd": answer["usd"], "seconds": answer["seconds"],
      })
      write_json_atomic(cost_path, cost)
      results["requests"] += 1
      results["usd"] = round(results["usd"] + answer["usd"], 6)
      if answer.get("outcome") == "refused":
        results["notes"].append("frame " + record["cosf_id"] + ": the model refused it; the transcript shows " + REFUSAL_MARKER)
      elif answer.get("outcome") == "truncated":
        results["notes"].append("frame " + record["cosf_id"] + ": the answer reached the output limit; the transcript shows " + TRUNCATION_MARKER)

  with httpx.Client(timeout=REQUEST_TIMEOUT) as client:
    with ThreadPoolExecutor(max_workers=MAX_WORKERS) as executor:
      futures = []
      for task in work["pending"]:
        futures.append(executor.submit(run_one, task))
      for future in futures:
        future.result()
  state.add_spend(results["requests"], results["usd"])
  for note in results["notes"]:
    state.add_warning(note)
    log("    WARNING: " + note)
  retVal = {
    "requests": results["requests"], "failed": results["failed"], "usd": results["usd"], "cached": work["cached"],
    "errors": results["errors"], "auth": stop["auth"],
  }
  return retVal


def spend_check(state, pending_count, settings, stale_count=0):
  """Spend-guard decision: pending requests after a completed S7, or any re-transcription of a cached frame, need --force-api."""
  if pending_count <= 0 or settings.get("force_api"):
    return None
  if state.stage("S7").get("status") != "ok" and stale_count <= 0:
    return None
  retVal = {"requests": pending_count, "usd": round(pending_count * USD_PER_FRAME_ESTIMATE, 6)}
  return retVal


def frames_plan(state, pending_count, settings, stale_count=0):
  """S7 decision and guard numbers: send, keep, guard, or skip."""
  guard = spend_check(state, pending_count, settings, stale_count)
  if guard is None:
    return ("skip" if pending_count <= 0 else "send"), None
  if settings.get("finalize"):
    return "keep", guard
  return "guard", guard

# ----------------------------------------- END: R8 vision client ----------------------------------------------------------------


# ----------------------------------------- START: R9 number check ---------------------------------------------------------------

def normalize_number(raw_number, raw_unit):
  """Canonical number token: thousands separators removed, decimals with a dot, unit normalized."""
  number = raw_number.replace(" ", "")
  thousands = re.fullmatch(r"\d{1,3}(?:[.,]\d{3})+", number)
  if thousands:
    number = number.replace(".", "").replace(",", "")
  else:
    number = number.replace(",", ".")
  if "." in number:
    number = number.rstrip("0").rstrip(".")
  if number == "":
    number = "0"
  unit = (raw_unit or "").strip()
  if unit:
    unit = UNIT_ALIASES.get(unit.lower(), unit)
    if unit in ("GB", "MB", "KB", "TB", "B", "K", "M", "G", "W", "V", "A"):
      unit = unit.upper()
    else:
      unit = unit.lower()
  retVal = number + ("|" + unit if unit else "")
  return retVal


def extract_numbers(text):
  """Canonical number tokens of a text, in reading order."""
  retVal = []
  for match in NUMBER_PATTERN.finditer(text):
    retVal.append(normalize_number(match.group(1), match.group(2)))
  return retVal


def number_set(text):
  """Set of canonical number tokens of a text."""
  retVal = set(extract_numbers(text))
  return retVal


def transcription_numbers(markdown):
  """Number tokens of a frame transcription without time positions and figure or table labels."""
  text = TIME_POSITION_PATTERN.sub(" ", markdown)
  text = FIGURE_LABEL_PATTERN.sub(" ", text)
  retVal = number_set(text)
  return retVal


def load_ocr_engine(models_folder):
  """RapidOCR with the PP-OCRv5 mobile models; a missing package is an argument error."""
  try:
    from rapidocr import RapidOCR
    from rapidocr.utils.typings import LangDet, LangRec, ModelType, OCRVersion
  except ImportError:
    raise ArgumentError("rapidocr is not installed; see the install line in SETUP.md section 3")
  model_root = Path(models_folder) / "rapidocr"
  model_root.mkdir(parents=True, exist_ok=True)
  params = {
    "Global.model_root_dir": str(model_root), "Global.log_level": "warning",
    "Det.ocr_version": OCRVersion.PPOCRV5, "Det.model_type": ModelType.MOBILE, "Det.lang_type": LangDet.MULTI,
    "Rec.ocr_version": OCRVersion.PPOCRV5, "Rec.model_type": ModelType.MOBILE, "Rec.lang_type": LangRec.LATIN,
  }
  retVal = RapidOCR(params=params)
  return retVal


def ocr_numbers(engine, jpg_path):
  """Text lines with confidence and the number tokens of one frame."""
  result = engine(str(jpg_path))
  lines = []
  texts = getattr(result, "txts", None) or []
  scores = getattr(result, "scores", None) or []
  for index in range(len(texts)):
    confidence = float(scores[index]) if index < len(scores) else 0.0
    lines.append({"text": texts[index], "confidence": round(confidence, 3)})
  joined = "\n".join(line["text"] for line in lines)
  retVal = {"lines": lines, "numbers": sorted(number_set(joined))}
  return retVal


def check_numbers(package, cosf_document, settings, state):
  """Compare OCR numbers with the frame transcription numbers in both directions."""
  extracted = Path(package) / "_extracted"
  frames_folder = extracted / "frames_md"
  engine = load_ocr_engine(settings["models_folder"])
  ocr_records = []
  review = []
  for record in cosf_document["cosf"]:
    if record["route"] != "vision":
      continue
    jpg_path = extracted / "cosf" / (record["cosf_id"] + ".jpg")
    if not jpg_path.exists():
      continue
    ocr = ocr_numbers(engine, jpg_path)
    ocr_records.append({"cosf_id": record["cosf_id"], "lines": ocr["lines"], "numbers": ocr["numbers"]})
    markdown_path = frames_folder / (record["cosf_id"] + ".md")
    if not markdown_path.exists():
      continue
    written = transcription_numbers(markdown_path.read_text(encoding="utf-8"))
    dropped = sorted(set(ocr["numbers"]) - written)
    added = sorted(written - set(ocr["numbers"]))
    if dropped or added:
      review.append({"cosf_id": record["cosf_id"], "dropped": dropped, "added": added})
  write_json_atomic(extracted / "ocr.json", {"engine": "rapidocr", "cosf": ocr_records})
  write_json_atomic(extracted / "frames_review.json", {"cosf": review})
  retVal = {"cosf": len(ocr_records), "review": len(review)}
  return retVal

# ----------------------------------------- END: R9 number check -----------------------------------------------------------------


# ----------------------------------------- START: R10 alignment -----------------------------------------------------------------

def boundary_position(sentences, cut):
  """Time of the boundary after the first `cut` sentences."""
  if cut <= 0:
    return 0.0
  retVal = sentences[cut - 1]["end"]
  return retVal


def snap_boundaries(boundaries, sentences):
  """Move each boundary to the nearest sentence end within the snap window; never backwards."""
  cuts = []
  previous = 0
  for boundary in boundaries:
    default = 0
    for sentence in sentences:
      if sentence["start"] < boundary:
        default += 1
    best = default
    best_distance = abs(boundary_position(sentences, default) - boundary)
    for cut in range(len(sentences) + 1):
      distance = abs(boundary_position(sentences, cut) - boundary)
      if distance > SNAP_SECONDS:
        continue
      if distance < best_distance:
        best_distance = distance
        best = cut
    if best < previous:
      best = previous
    cuts.append(best)
    previous = best
  return cuts


def assign_sentences(cosf_records, sentences):
  """Every sentence exactly once: the opening group plus one group per COSF."""
  if not cosf_records:
    return list(sentences), []
  starts = []
  for record in cosf_records:
    starts.append(record["interval"][0])
  boundaries = []
  has_opening = starts[0] > 0
  if has_opening:
    boundaries.append(starts[0])
  for start in starts[1:]:
    boundaries.append(start)
  cuts = snap_boundaries(boundaries, sentences)
  groups = []
  previous = 0
  for cut in cuts:
    groups.append(sentences[previous:cut])
    previous = cut
  groups.append(sentences[previous:])
  if has_opening:
    retVal = (groups[0], groups[1:])
  else:
    retVal = ([], groups)
  return retVal


def build_paragraphs(sentences):
  """New paragraph at a pause above the paragraph pause or after the sentence limit."""
  paragraphs = []
  current = []
  previous = None
  for sentence in sentences:
    if current and previous is not None:
      pause = sentence["start"] - previous["end"]
      if pause > PARAGRAPH_PAUSE_SECONDS or len(current) >= MAX_SENTENCES_PER_PARAGRAPH:
        paragraphs.append(current)
        current = []
    current.append(sentence)
    previous = sentence
  if current:
    paragraphs.append(current)
  return paragraphs


def paragraph_records(sentences):
  """Paragraphs as start time plus sentence ids."""
  retVal = []
  for paragraph in build_paragraphs(sentences):
    retVal.append({"start": round(paragraph[0]["start"], 3), "sentences": [item["id"] for item in paragraph]})
  return retVal


def coverage_of(cosf_records):
  """COSF count, repeats, scenes, and the largest gap between COSF starts."""
  repeats = 0
  scenes = 0
  starts = []
  for record in cosf_records:
    starts.append(record["interval"][0])
    if record["decision"] == "repeat":
      repeats += 1
    elif record["kind"] == "scene":
      scenes += 1
  largest_gap = 0.0
  for index in range(1, len(starts)):
    gap = starts[index] - starts[index - 1]
    if gap > largest_gap:
      largest_gap = gap
  retVal = {"cosf": len(cosf_records), "repeats": repeats, "scenes": scenes, "largest_gap": round(largest_gap, 1)}
  return retVal


def build_timeline(package, settings, state):
  """S8: assign every sentence to one COSF and write timeline.json."""
  package = Path(package)
  extracted = package / "_extracted"
  frames_folder = extracted / "frames_md"
  cosf_document = read_json(extracted / "cosf.json", {}) or {}
  asr = read_json(extracted / "asr.json", {}) or {}
  info = read_json(extracted / "info.json", {}) or {}
  sentences = asr.get("sentences") or []
  cosf_records = cosf_document.get("cosf") or []
  opening, groups = assign_sentences(cosf_records, sentences)
  by_state = {}
  for record in cosf_records:
    by_state[record["state_id"]] = record
  entries = []
  for index in range(len(cosf_records)):
    record = cosf_records[index]
    group = groups[index]
    title = ""
    status = "ok"
    reason = ""
    reference = ""
    if record["decision"] == "repeat":
      status = "repeat"
      owner = by_state.get(record["target"])
      if owner is not None:
        reference = format_time(owner["interval"][0])
    else:
      markdown_path = frames_folder / (record["cosf_id"] + ".md")
      if markdown_path.exists():
        content = markdown_path.read_text(encoding="utf-8")
        title, _content = extract_title(content, "Frame " + format_time(record["representative_t"]))
      else:
        status = "missing"
        reason = "request failed"
        if not (extracted / "cosf" / (record["cosf_id"] + ".jpg")).exists():
          reason = "frame export failed"
        title = "Frame " + format_time(record["representative_t"])
    entries.append({
      "cosf_id": record["cosf_id"], "kind": record["kind"], "route": record["route"], "status": status, "reason": reason,
      "interval": record["interval"], "title": title, "reference": reference,
      "sentences": [item["id"] for item in group], "paragraphs": paragraph_records(group),
    })
  titles = {}
  for entry in entries:
    if entry["status"] == "repeat":
      continue
    titles[entry["cosf_id"]] = entry["title"]
  for index in range(len(entries)):
    if entries[index]["status"] != "repeat":
      continue
    owner = by_state.get(cosf_records[index]["target"])
    if owner is not None:
      entries[index]["title"] = titles.get(owner["cosf_id"], entries[index]["title"])
  chapters = []
  for chapter in info.get("chapters") or []:
    title = (chapter.get("title") or "").strip()
    if not title:
      title = "Chapter " + str(len(chapters) + 1)
    chapters.append({"title": title, "start": int(chapter.get("start_time") or 0)})
  chapters.sort(key=lambda item: item["start"])
  duration = float(cosf_document.get("duration") or info.get("duration") or 0)
  kept_chapters = []
  for chapter in chapters:
    if duration and chapter["start"] > duration:
      state.add_warning("chapter dropped, it starts after the video end: " + chapter["title"])
      continue
    kept_chapters.append(chapter)
  timeline = {
    "video": {
      "title": info.get("title") or package.name, "url": info.get("webpage_url") or "", "channel": info.get("channel") or "",
      "upload_date": format_upload_date(info.get("upload_date") or ""), "duration": int(duration),
    },
    "chapters": kept_chapters,
    "sentences": sentences,
    "opening": {"paragraphs": paragraph_records(opening)},
    "cosf": entries,
    "coverage": coverage_of(cosf_records),
  }
  write_json_atomic(extracted / "timeline.json", timeline)
  retVal = {"sections": len(entries), "chapters": len(kept_chapters), "sentences": len(sentences)}
  return retVal

# ----------------------------------------- END: R10 alignment -------------------------------------------------------------------


# ----------------------------------------- START: R11 render --------------------------------------------------------------------

def heading_levels(markdown):
  """ATX heading levels outside fenced code blocks."""
  retVal = []
  in_fence = False
  fence_char = ""
  for line in markdown.split("\n"):
    fence_match = FENCE_PATTERN.match(line)
    if fence_match:
      if not in_fence:
        in_fence = True
        fence_char = fence_match.group(1)[0]
      elif fence_match.group(1)[0] == fence_char:
        in_fence = False
      continue
    if in_fence:
      continue
    heading_match = HEADING_PATTERN.match(line)
    if heading_match:
      retVal.append(len(heading_match.group(1)))
  return retVal


def shift_headings(markdown, content_level):
  """Shift all headings so the smallest level equals the content level; levels above 6 become bold."""
  levels = heading_levels(markdown)
  if not levels:
    return markdown
  smallest = min(levels)
  retVal = []
  in_fence = False
  fence_char = ""
  for line in markdown.split("\n"):
    fence_match = FENCE_PATTERN.match(line)
    if fence_match:
      if not in_fence:
        in_fence = True
        fence_char = fence_match.group(1)[0]
      elif fence_match.group(1)[0] == fence_char:
        in_fence = False
      retVal.append(line)
      continue
    if in_fence:
      retVal.append(line)
      continue
    heading_match = HEADING_PATTERN.match(line)
    if heading_match:
      level = content_level + len(heading_match.group(1)) - smallest
      text = heading_match.group(2)
      if level > 6:
        retVal.append("**" + text + "**")
      else:
        retVal.append("#" * level + " " + text)
      continue
    retVal.append(line)
  return "\n".join(retVal)


def balance_fences(markdown):
  """Content whose fenced code blocks are all closed, so a frame cannot leak a fence into the transcript."""
  in_fence = False
  fence_char = ""
  fence_length = 0
  for line in markdown.split("\n"):
    fence_match = FENCE_PATTERN.match(line)
    if not fence_match:
      continue
    run = fence_match.group(1)
    if not in_fence:
      in_fence = True
      fence_char = run[0]
      fence_length = len(run)
    elif run[0] == fence_char:
      in_fence = False
  if not in_fence:
    return markdown
  retVal = markdown.rstrip("\n") + "\n" + fence_char * fence_length + "\n"
  return retVal


def count_words(text):
  """Words that hold at least one letter or digit."""
  retVal = 0
  for token in text.split():
    if re.search(r"[0-9A-Za-z\u00c0-\u024f]", token):
      retVal += 1
  return retVal


def clean_title(text):
  """Title text without markdown markers and a trailing colon."""
  retVal = text.strip()
  retVal = re.sub(r"^[>\s]+", "", retVal)
  retVal = re.sub(r"^[-*+]\s+", "", retVal)
  retVal = retVal.replace("**", "").replace("__", "")
  retVal = re.sub(r"^[*_`]+|[*_`]+$", "", retVal)
  retVal = retVal.strip()
  if retVal.endswith(":"):
    retVal = retVal[:-1].strip()
  return retVal


def first_sentence(text):
  """Text up to the first sentence end, or an empty string."""
  match = re.search(r"[.!?](?=\s|$)", text)
  if match:
    return text[:match.end()].strip()
  return ""


def extract_title(content, fallback):
  """Section title and the content without it: first heading, first short line, first short sentence, fallback."""
  lines = content.split("\n")
  in_fence = False
  fence_char = ""
  for index in range(len(lines)):
    fence_match = FENCE_PATTERN.match(lines[index])
    if fence_match:
      if not in_fence:
        in_fence = True
        fence_char = fence_match.group(1)[0]
      elif fence_match.group(1)[0] == fence_char:
        in_fence = False
      continue
    if in_fence:
      continue
    heading_match = HEADING_PATTERN.match(lines[index])
    if heading_match:
      title = clean_title(heading_match.group(2))
      if title:
        del lines[index]
        return title, "\n".join(lines).strip("\n")
  for index in range(len(lines)):
    stripped = lines[index].strip()
    if not stripped:
      continue
    if stripped.startswith("[Image:") or stripped.startswith("[Not transcribed:") or stripped.startswith("|"):
      break
    title = clean_title(lines[index])
    if not title:
      continue
    if count_words(title) <= 10:
      del lines[index]
      return title, "\n".join(lines).strip("\n")
    sentence = first_sentence(stripped)
    if sentence and count_words(clean_title(sentence)) <= 10:
      rest = stripped[len(sentence):].strip()
      if rest:
        lines[index] = rest
      else:
        del lines[index]
      return clean_title(sentence), "\n".join(lines).strip("\n")
    break
  return fallback, content


def strip_title_heading(content, title):
  """Content without the heading line that carries the section title."""
  if not title:
    return content
  lines = content.split("\n")
  in_fence = False
  fence_char = ""
  for index in range(len(lines)):
    fence_match = FENCE_PATTERN.match(lines[index])
    if fence_match:
      if not in_fence:
        in_fence = True
        fence_char = fence_match.group(1)[0]
      elif fence_match.group(1)[0] == fence_char:
        in_fence = False
      continue
    if in_fence:
      continue
    heading_match = HEADING_PATTERN.match(lines[index])
    if heading_match and clean_title(heading_match.group(2)) == title:
      del lines[index]
      return "\n".join(lines).strip("\n")
  return content


def deep_link(url, seconds):
  """Deep link to a second of the video."""
  separator = "&" if "?" in url else "?"
  retVal = url + separator + "t=" + str(int(seconds)) + "s"
  return retVal


def chapter_heading(chapter, url):
  """H2 chapter heading with its deep link."""
  if url:
    return "## [" + format_time(chapter["start"]) + "](" + deep_link(url, chapter["start"]) + ") " + chapter["title"]
  return "## [" + format_time(chapter["start"]) + "] " + chapter["title"]


def section_heading(entry, url, has_chapters):
  """Section heading at H3 with chapters and H2 without; the link suffix needs a URL."""
  level = "###" if has_chapters else "##"
  retVal = level + " [" + format_time(entry["interval"][0]) + "] " + entry["title"]
  if url:
    retVal += " ([link](" + deep_link(url, entry["interval"][0]) + "))"
  return retVal


def paragraph_line(paragraph, sentences_by_id):
  """One speech paragraph with its time prefix."""
  texts = []
  for sentence_id in paragraph["sentences"]:
    sentence = sentences_by_id.get(sentence_id)
    if sentence is not None:
      texts.append(sentence["text"])
  retVal = "[" + format_time(paragraph["start"]) + "] " + " ".join(texts)
  return retVal


def coverage_text(coverage):
  """One-line coverage summary of the transcript header."""
  retVal = "%d COSF, %d repeats, %d scene COSF, largest gap %s" % (
    coverage.get("cosf", 0), coverage.get("repeats", 0), coverage.get("scenes", 0), format_time(coverage.get("largest_gap", 0)))
  return retVal


def render_transcript(timeline, frames_folder):
  """The one interleaved markdown transcript from the timeline and the cached frame transcriptions."""
  frames_folder = Path(frames_folder)
  video = timeline.get("video") or {}
  chapters = timeline.get("chapters") or []
  has_chapters = len(chapters) > 0
  content_level = CONTENT_LEVEL_WITH_CHAPTERS if has_chapters else CONTENT_LEVEL_WITHOUT_CHAPTERS
  url = video.get("url") or ""
  sentences_by_id = {}
  for sentence in timeline.get("sentences") or []:
    sentences_by_id[sentence["id"]] = sentence
  lines = ["# " + (video.get("title") or "Untitled"), ""]
  for label, value in (("URL", url), ("Channel", video.get("channel") or ""), ("Upload date", video.get("upload_date") or "")):
    if value:
      lines.append("- **" + label + "**: " + value)
  lines.append("- **Duration**: " + format_time(video.get("duration") or 0))
  lines.append("- **Coverage**: " + coverage_text(timeline.get("coverage") or {}))
  lines.append("")
  for paragraph in (timeline.get("opening") or {}).get("paragraphs") or []:
    lines.append(paragraph_line(paragraph, sentences_by_id))
    lines.append("")
  chapter_index = 0
  for entry in timeline.get("cosf") or []:
    while chapter_index < len(chapters) and chapters[chapter_index]["start"] <= entry["interval"][0]:
      lines.append(chapter_heading(chapters[chapter_index], url))
      lines.append("")
      chapter_index += 1
    lines.append(section_heading(entry, url, has_chapters))
    lines.append("")
    if entry["status"] == "repeat":
      lines.append("Same slide as [" + entry["reference"] + "]")
      lines.append("")
    elif entry["status"] == "missing":
      lines.append("[Not transcribed: " + (entry.get("reason") or "request failed") + "]")
      lines.append("")
    else:
      markdown_path = frames_folder / (entry["cosf_id"] + ".md")
      if markdown_path.exists():
        content = strip_title_heading(markdown_path.read_text(encoding="utf-8"), entry["title"])
        body = shift_headings(balance_fences(content), content_level).strip("\n")
        if body:
          lines.append(body)
          lines.append("")
    for paragraph in entry.get("paragraphs") or []:
      while chapter_index < len(chapters) and chapters[chapter_index]["start"] <= paragraph["start"]:
        lines.append(chapter_heading(chapters[chapter_index], url))
        lines.append("")
        lines.append("*Slide: " + entry["title"] + "*")
        lines.append("")
        chapter_index += 1
      lines.append(paragraph_line(paragraph, sentences_by_id))
      lines.append("")
  while chapter_index < len(chapters):
    lines.append(chapter_heading(chapters[chapter_index], url))
    lines.append("")
    chapter_index += 1
  while lines and not lines[-1]:
    lines.pop()
  return "\n".join(lines) + "\n"


def check_transcript(text, timeline):
  """Structural check: one H1, headings only as chapter or section, every sentence exactly once."""
  problems = []
  has_chapters = len(timeline.get("chapters") or []) > 0
  chapter_pattern = re.compile(r"^## \[\d\d:\d\d:\d\d\]\(.+\) .+$")
  section_pattern = re.compile(r"^## \[\d\d:\d\d:\d\d\] .+$")
  section_pattern_three = re.compile(r"^### \[\d\d:\d\d:\d\d\] .+$")
  h1_count = 0
  in_fence = False
  fence_char = ""
  for line in text.split("\n"):
    fence_match = FENCE_PATTERN.match(line)
    if fence_match:
      if not in_fence:
        in_fence = True
        fence_char = fence_match.group(1)[0]
      elif fence_match.group(1)[0] == fence_char:
        in_fence = False
      continue
    if in_fence:
      continue
    if line.startswith("# "):
      h1_count += 1
  if h1_count != 1:
    problems.append("expected exactly 1 H1 outside code fences, found %d" % h1_count)
  in_fence = False
  fence_char = ""
  for line in text.split("\n"):
    fence_match = FENCE_PATTERN.match(line)
    if fence_match:
      if not in_fence:
        in_fence = True
        fence_char = fence_match.group(1)[0]
      elif fence_match.group(1)[0] == fence_char:
        in_fence = False
      continue
    if in_fence:
      continue
    if line.startswith("## "):
      if has_chapters:
        if not chapter_pattern.match(line):
          problems.append("H2 inside frame content: " + line[:70])
      elif not section_pattern.match(line):
        problems.append("H2 inside frame content: " + line[:70])
    elif line.startswith("### ") and has_chapters:
      if not section_pattern_three.match(line):
        problems.append("H3 inside frame content: " + line[:70])
  output_texts = []
  paragraph_pattern = re.compile(r"^\[\d\d:\d\d:\d\d\] (.*)$")
  for line in text.split("\n"):
    match = paragraph_pattern.match(line)
    if match:
      output_texts.append(match.group(1))
  sentence_texts = []
  for sentence in timeline.get("sentences") or []:
    sentence_texts.append(sentence["text"])
  if " ".join(" ".join(output_texts).split()) != " ".join(" ".join(sentence_texts).split()):
    problems.append("speech text of the transcript differs from the sentences of asr.json")
  return problems

# ----------------------------------------- END: R11 render ----------------------------------------------------------------------


# ----------------------------------------- START: R12 orchestration --------------------------------------------------------------

def parse_arguments(argv=None):
  """Command-line contract of SP01 section 9."""
  parser = argparse.ArgumentParser(prog="video-transcribe.py", description="One interleaved, timestamped markdown transcript per video.")
  parser.add_argument("--url", help="one video URL")
  parser.add_argument("--urls-file", help="file with one URL per line, '#' lines ignored")
  parser.add_argument("--video", help="local .mp4 file")
  parser.add_argument("--info-json", help="yt-dlp info JSON for --video")
  parser.add_argument("--output-folder", required=True, help="folder that holds the packages")
  parser.add_argument("--package", help="restrict the run to packages whose name contains this text")
  parser.add_argument("--phase", choices=["network", "process", "all"], default="all", help="phases to run")
  parser.add_argument("--glossary-file", help="extra glossary terms, one per line")
  parser.add_argument("--frame-provider", choices=["auto"] + sorted(PROVIDERS), default="auto", help="vision provider; 'auto' detects it from the model id")
  parser.add_argument("--frame-endpoint", help="endpoint URL; overrides the provider default")
  parser.add_argument("--frame-model", default=DEFAULT_MODEL, help="vision model id")
  parser.add_argument("--frame-key-name", help="key name in the keys file; overrides the provider default, 'none' for a local endpoint")
  parser.add_argument("--no-fallback", action="store_true", help="do not fall back to OpenRouter when the provider key is missing")
  parser.add_argument("--number-check", action="store_true", help="compare OCR numbers with the frame transcriptions")
  parser.add_argument("--force-api", action="store_true", help="send paid requests although S7 completed before")
  parser.add_argument("--estimate-only", action="store_true", help="run S0 to S6 and print the expected spend")
  parser.add_argument("--rerender", action="store_true", help="run S8 and S9 only")
  parser.add_argument("--finalize", action="store_true", help="write transcription.json and remove the work files of a finished package")
  parser.add_argument("--tools-folder", default=str(DEFAULT_TOOLS_FOLDER), help="folder with yt-dlp, ffmpeg, ffprobe")
  parser.add_argument("--models-folder", default=str(DEFAULT_MODELS_FOLDER), help="folder with the speech model and the OCR models")
  parser.add_argument("--keys-file", default=str(DEFAULT_KEYS_FILE), help="file with NAME=value API keys")
  arguments = parser.parse_args(argv)
  given = 0
  for item in (arguments.url, arguments.urls_file, arguments.video):
    if item:
      given += 1
  if given > 1:
    parser.error("give one of --url, --urls-file, --video")
  if given == 0 and not (arguments.rerender or arguments.estimate_only or arguments.finalize):
    parser.error("one of --url, --urls-file, --video is required")
  if arguments.info_json and not arguments.video:
    parser.error("--info-json needs --video")
  if arguments.video and Path(arguments.video).suffix.lower() != ".mp4":
    parser.error("--video accepts .mp4 only, got " + Path(arguments.video).suffix)
  if arguments.phase == "network" and given == 0:
    parser.error("--phase network needs --url or --urls-file")
  if arguments.finalize and (arguments.rerender or arguments.estimate_only):
    parser.error("--finalize cannot be combined with --rerender or --estimate-only")
  return arguments


def settings_from_arguments(arguments):
  """Run settings from the parsed arguments; the provider fills endpoint, key name, shape, and model."""
  keys = read_keys(Path(arguments.keys_file))
  resolved = resolve_provider(arguments.frame_model, arguments.frame_provider, arguments.frame_endpoint, keys, not arguments.no_fallback)
  key_name = arguments.frame_key_name or resolved["key_name"]
  retVal = {
    "output_folder": Path(arguments.output_folder), "tools_folder": Path(arguments.tools_folder),
    "models_folder": Path(arguments.models_folder), "keys_file": Path(arguments.keys_file),
    "prompt_path": PROMPT_FILE, "frame_endpoint": resolved["endpoint"], "frame_model": resolved["model"],
    "frame_provider": resolved["provider"], "frame_shape": resolved["shape"], "frame_key_name": key_name,
    "frame_fallback_used": resolved["fallback_used"], "glossary_file": arguments.glossary_file,
    "number_check": arguments.number_check, "force_api": arguments.force_api, "estimate_only": arguments.estimate_only,
    "rerender": arguments.rerender, "finalize": arguments.finalize, "package": arguments.package, "phase": arguments.phase, "frame_key": "",
  }
  if key_name and key_name.lower() != "none":
    retVal["frame_key"] = keys.get(key_name, "")
  return retVal


def selection_parameters():
  """Every selection constant, so a change re-runs S5 to S9."""
  retVal = {
    "version": SELECTION_VERSION, "noise_size": NOISE_SIZE, "dilation": DILATION_PIXELS, "debounce": DEBOUNCE_SECONDS, "cut": CUT_DISTANCE,
    "shot_rate": SHOT_RATE, "repeat_hash": REPEAT_HASH_DISTANCE, "repeat_grid": REPEAT_GRID_DISTANCE,
    "grid": [GRID_COLUMNS, GRID_ROWS], "tail": REPRESENTATIVE_TAIL, "dwell": DWELL_SECONDS,
    "camera_share": CAMERA_SHARE, "camera_min": CAMERA_MIN_SECONDS,
  }
  return retVal


def frames_fingerprint(package):
  """SHA-256 of the cosf_id and cache key of every cached frame transcription; S8 reads these files."""
  frames_folder = Path(package) / "_extracted" / "frames_md"
  index = read_json(frames_folder / "_index.json", {}) or {}
  items = []
  for cosf_id in sorted(index):
    if (frames_folder / (cosf_id + ".md")).exists():
      items.append(cosf_id + "=" + str((index[cosf_id] or {}).get("cache_key") or ""))
  retVal = hashlib.sha256("\n".join(items).encode("utf-8")).hexdigest()
  return retVal


def is_finalized(package):
  """True when a package holds transcription.json and no state file; no run mode touches it again."""
  package = Path(package)
  retVal = summary_path_of(package).exists() and not (package / "_pipeline_state.json").exists()
  return retVal


def signatures_for(package, settings):
  """Signature of every stage of one package."""
  package = Path(package)
  mp4_path = package / (package.name + ".mp4")
  info = read_json(package / "_extracted" / "info.json", {}) or {}
  size = mp4_path.stat().st_size if mp4_path.exists() else 0
  mtime = int(mp4_path.stat().st_mtime) if mp4_path.exists() else 0
  s0 = stage_signature("S0", {"video_id": info.get("id") or "", "url": info.get("webpage_url") or ""})
  s1 = stage_signature("S1", {"format": DOWNLOAD_FORMAT, "size": size}, [s0])
  s2 = stage_signature("S2", {"mp4": mp4_path.name, "size": size, "mtime": mtime, "wav": "16000 mono"}, [s1])
  s3 = stage_signature("S3", {"model": PARAKEET_MODEL, "quantization": PARAKEET_QUANTIZATION, "vad": VAD_NAME}, [s2])
  glossary = load_glossary(info, settings.get("glossary_file"))
  s3b = stage_signature("S3b", {"glossary": glossary, "threshold": GLOSSARY_THRESHOLD, "pause": SENTENCE_PAUSE_SECONDS}, [s3])
  s4 = stage_signature("S4", {"mp4": mp4_path.name, "size": size, "fps": SCAN_FPS, "width": SCAN_WIDTH, "ink": INK_THRESHOLD, "region_change": REGION_CHANGE, "region_share": REGION_SHARE}, [s1])
  s5 = stage_signature("S5", selection_parameters(), [s4])
  s6 = stage_signature("S6", {"max_height": EXPORT_MAX_HEIGHT, "quality": EXPORT_QUALITY}, [s5])
  _prompt_text, prompt_version = load_prompt(settings["prompt_path"])
  s7_parameters = {
    "prompt_version": prompt_version, "model": settings["frame_model"], "endpoint": settings["frame_endpoint"],
    "provider": settings.get("frame_provider") or "openai", "fallback_used": bool(settings.get("frame_fallback_used")),
    "workers": MAX_WORKERS,
  }
  s7 = stage_signature("S7", s7_parameters, [s6])
  s7b = stage_signature("S7b", {"engine": "rapidocr"}, [s7])
  s8_parameters = {
    "snap": SNAP_SECONDS, "paragraph_pause": PARAGRAPH_PAUSE_SECONDS, "max_sentences": MAX_SENTENCES_PER_PARAGRAPH,
    "frames": frames_fingerprint(package),
  }
  s8 = stage_signature("S8", s8_parameters, [s5, s3b])
  s9 = stage_signature("S9", {"render_version": RENDER_VERSION, "content_levels": [CONTENT_LEVEL_WITH_CHAPTERS, CONTENT_LEVEL_WITHOUT_CHAPTERS]}, [s8, s7])
  retVal = {"S0": s0, "S1": s1, "S2": s2, "S3": s3, "S3b": s3b, "S4": s4, "S5": s5, "S6": s6, "S7": s7, "S7b": s7b, "S8": s8, "S9": s9}
  return retVal


def read_url_list(urls_file):
  """URLs of a file, one per line, '#' lines and blanks ignored."""
  retVal = []
  for line in Path(urls_file).read_text(encoding="utf-8").splitlines():
    stripped = line.strip()
    if not stripped or stripped.startswith("#"):
      continue
    retVal.append(stripped)
  return retVal


def collect_packages(output_folder, package_filter):
  """Package folders of an output folder that hold an MP4."""
  output_folder = Path(output_folder)
  retVal = []
  if not output_folder.exists():
    return retVal
  for entry in sorted(output_folder.iterdir()):
    if not entry.is_dir():
      continue
    if package_filter and package_filter.lower() not in entry.name.lower():
      continue
    if not any(entry.glob("*.mp4")):
      continue
    retVal.append(entry)
  return retVal


def read_url_index(output_folder):
  """URL to package name map of an output folder."""
  retVal = read_json(Path(output_folder) / "_url_index.json", {}) or {}
  return retVal


def write_url_index(output_folder, index):
  """Store the URL to package name map."""
  write_json_atomic(Path(output_folder) / "_url_index.json", index)


def run_phase_a(urls, settings):
  """S0 and S1 per URL; a bot wall stops the loop and keeps completed downloads."""
  results = []
  bot_wall = False
  index = read_url_index(settings["output_folder"])
  for position in range(len(urls)):
    url = urls[position]
    log("[ %d / %d ] Downloading '%s'..." % (position + 1, len(urls), url))
    package = None
    package_name = index.get(url) or ""
    if package_name:
      candidate = settings["output_folder"] / package_name
      if is_finalized(candidate):
        log("  Already finalized: " + package_name + ", skipped.")
        results.append({"status": "ok", "package": package_name, "folder": candidate, "requests": 0, "usd": 0.0})
        continue
      if (candidate / "_extracted" / "info.json").exists():
        package = candidate
    info = None
    state = None
    signatures = None
    if package is not None:
      record = read_json(package / "_extracted" / "info.json", {}) or {}
      info = normalize_info(record, url)
      state = PipelineState(package / "_pipeline_state.json")
      signatures = signatures_for(package, settings)
      if state.is_complete("S0", signatures["S0"]):
        log("  S0 metadata: reused from " + package_name)
    if info is None:
      try:
        record = fetch_metadata(url, settings["tools_folder"])
      except Exception as error:
        if is_bot_wall(str(error)):
          log("  ERROR: bot wall - yt-dlp asks for sign-in. Phase A stopped; %d downloads kept." % len(results))
          bot_wall = True
          break
        log("  ERROR: metadata failed: " + str(error)[:200])
        results.append({"status": "failed", "package": "", "error": str(error)})
        continue
      info = normalize_info(record, url)
      package_name = shorten_title_for_path_limit(settings["output_folder"], build_package_name(info))
      package_name = resolve_package_collision(settings["output_folder"], package_name, info["video_id"])
      package = settings["output_folder"] / package_name
      if is_finalized(package):
        log("  Already finalized: " + package_name + ", skipped.")
        results.append({"status": "ok", "package": package_name, "folder": package, "requests": 0, "usd": 0.0})
        continue
      package.mkdir(parents=True, exist_ok=True)
      write_json_atomic(package / "_extracted" / "info.json", record)
      index[url] = package_name
      write_url_index(settings["output_folder"], index)
      state = PipelineState(package / "_pipeline_state.json")
      state.set_value("video_id", info["video_id"])
      signatures = signatures_for(package, settings)
      state.set_stage("S0", "ok", signatures["S0"], 0.0)
    mp4_path = package / (package_name + ".mp4")
    if state.is_complete("S1", signatures["S1"]) and mp4_path.exists():
      log("  S1 download: skipped (unchanged).")
      results.append({"status": "ok", "package": package_name, "folder": package})
      continue
    try:
      download_video(info["webpage_url"], mp4_path, settings["tools_folder"])
    except Exception as error:
      if is_bot_wall(str(error)):
        log("  ERROR: bot wall - yt-dlp asks for sign-in. Phase A stopped; %d downloads kept." % len(results))
        bot_wall = True
        break
      log("  ERROR: download failed: " + str(error)[:200])
      results.append({"status": "failed", "package": package_name, "error": str(error)})
      continue
    signatures = signatures_for(package, settings)
    state.set_stage("S1", "ok", signatures["S1"], 0.0)
    log("  OK: " + package_name)
    results.append({"status": "ok", "package": package_name, "folder": package})
  retVal = {"results": results, "bot_wall": bot_wall}
  return retVal


def join_audio_worker(worker, errors):
  """Wait for the audio worker; a worker that never finishes is an error, not a hang."""
  worker.join(timeout=WORKER_JOIN_SECONDS)
  if worker.is_alive():
    raise ArgumentError("the speech worker did not finish within %d s" % WORKER_JOIN_SECONDS)
  if errors:
    raise errors[0]


def run_package(package, settings):
  """Phase B of one package; returns ok, failed, spend_guard, estimate, or finalized; the audio worker never outlives a failure."""
  workers = []
  try:
    retVal = run_package_stages(package, settings, workers)
  except BaseException:
    for worker in workers:
      worker.join(timeout=WORKER_JOIN_SECONDS)
    raise
  return retVal


def run_package_stages(package, settings, workers):
  """Stages S2 to S9 of one package; the started audio worker is appended to workers."""
  package = Path(package)
  extracted = package / "_extracted"
  mp4_path = package / (package.name + ".mp4")
  if not mp4_path.exists():
    raise RuntimeError("MP4 missing in " + str(package))
  if is_finalized(package):
    log("  Already finalized: '%s' holds the MP4 and '%s' with the transcript and transcription.json." % (package.name, MARKDOWN_FOLDER))
    log("    Delete '%s/transcription.json' to process it again." % MARKDOWN_FOLDER)
    return "finalized"
  state = PipelineState(package / "_pipeline_state.json")
  info = read_json(extracted / "info.json", {}) or {}
  video_id = info.get("id") or info.get("video_id") or ""
  if video_id:
    state.set_value("video_id", video_id)
  if not info.get("chapters"):
    state.add_warning("info.json has no chapters: no chapter layout")
  if not info.get("tags"):
    state.add_warning("info.json has no tags: the glossary is empty")
  if not info.get("upload_date"):
    state.add_warning("info.json has no upload_date: the file date is used")
  language = (info.get("language") or "")[:2].lower()
  if language and language not in PARAKEET_LANGUAGES:
    state.add_warning("language outside the 25 Parakeet languages: " + language)
  signatures = signatures_for(package, settings)
  ffmpeg_path = find_binary("ffmpeg", settings["tools_folder"])
  ffprobe_path = find_binary("ffprobe", settings["tools_folder"])
  scan_holder = {"scan": None}

  def get_scan():
    if scan_holder["scan"] is None:
      scan_holder["scan"] = scan_video(mp4_path, ffmpeg_path, ffprobe_path)
    return scan_holder["scan"]

  errors = []
  worker = threading.Thread(target=run_audio_branch, args=(package, settings, state, signatures, errors), name="audio")
  worker.start()
  workers.append(worker)
  log("  S2+S3 speech started in background.")

  def stage_s4():
    scan = get_scan()
    summary = write_scan_summary(scan, extracted / "scan.json")
    log("  S4 scan: %d frames at %d fps in %s, region mask %.1f%% of the frame." % (
      summary["frame_count"], SCAN_FPS, format_seconds(scan["timing"]["scan_s"]), summary["region_masked_share"] * 100.0))

  def stage_s5():
    scan = get_scan()
    document = select_cosf(scan)
    write_json_atomic(extracted / "cosf.json", document)
    counts = document["counts"]
    log("  S5 selection: %d states, %d COSF (%d slide, %d scene, %d repeat) in %s." % (
      counts["states"], counts["cosf"], counts["slide"], counts["scene"], counts["repeat"], format_seconds(document["timing"]["selection_s"])))

  def stage_s6():
    document = read_json(extracted / "cosf.json", {}) or {}
    result = export_cosf(mp4_path, document, extracted / "cosf", ffmpeg_path, ffprobe_path)
    log("  S6 export: %d JPG written, %d present, %d failed." % (result["exported"], result["skipped"], len(result["failed"])))
    for cosf_id in result["failed"]:
      state.add_warning("frame " + cosf_id + ": export failed; the transcript shows [Not transcribed: frame export failed]")

  run_stage(state, "S4", signatures["S4"], stage_s4)
  run_stage(state, "S5", signatures["S5"], stage_s5)
  run_stage(state, "S6", signatures["S6"], stage_s6)
  cosf_document = read_json(extracted / "cosf.json", {}) or {}
  work = pending_frames(package, cosf_document, settings)
  plan, guard = frames_plan(state, len(work["pending"]), settings, work["stale"])
  keep_frames = plan == "keep"
  if keep_frames:
    log("  S7 frames: kept from the earlier run - %d paid requests (about %.3f USD) not sent, --finalize never spends." % (guard["requests"], guard["usd"]))
  if plan == "guard":
    log("  S7 frames: STOPPED - %d paid requests (about %.3f USD) would re-transcribe a completed package." % (guard["requests"], guard["usd"]))
    log("    Re-run with --force-api to send them.")
    join_audio_worker(worker, errors)
    return "spend_guard"
  if settings["estimate_only"]:
    log("  S7 estimate: %d requests, %.5f USD, 0 sent." % (len(work["pending"]), len(work["pending"]) * USD_PER_FRAME_ESTIMATE))
    join_audio_worker(worker, errors)
    return "estimate"
  if work["pending"] and not keep_frames and not settings["frame_key"] and (settings["frame_key_name"] or "").lower() != "none":
    raise ArgumentError("key " + settings["frame_key_name"] + " is missing in " + str(settings["keys_file"]))
  if keep_frames:
    s7_failed = False
  elif state.is_complete("S7", signatures["S7"]):
    log("  S7 frames: skipped (unchanged).")
    s7_failed = False
  else:
    if work["pending"] and settings["frame_model"] not in PRICES:
      state.add_warning("no price constant for model " + settings["frame_model"] + ": an answer without usage.cost is costed at the default rate")
    started = time.perf_counter()
    result = transcribe_frames(package, cosf_document, settings, state)
    seconds = time.perf_counter() - started
    s7_failed = bool(result["failed"] or result["auth"])
    s7_run = {
      "frame_model": settings["frame_model"], "frame_endpoint": settings["frame_endpoint"],
      "frame_provider": settings.get("frame_provider") or "openai", "frame_fallback_used": bool(settings.get("frame_fallback_used")),
    }
    state.set_stage("S7", "failed" if s7_failed else "ok", signatures["S7"], seconds, requests=result["requests"], usd=result["usd"], run=s7_run)
    log("  S7 frames: %d requests, %d from cache, %d failed, %.3f USD in %s." % (
      result["requests"], result["cached"], result["failed"], result["usd"], format_seconds(seconds)))
    for item in result["errors"]:
      log("    ERROR: " + item["cosf_id"] + " - " + item["error"])
  if settings["number_check"]:
    if state.is_complete("S7b", signatures["S7b"]):
      log("  S7b check: skipped (unchanged).")
    elif settings["finalize"] and state.stage("S7b").get("status") == "ok":
      log("  S7b check: kept from the earlier run, --finalize never spends.")
    else:
      started = time.perf_counter()
      result = check_numbers(package, cosf_document, settings, state)
      state.set_stage("S7b", "ok", signatures["S7b"], time.perf_counter() - started)
      log("  S7b check: %d COSF read, %d with number candidates in frames_review.json." % (result["cosf"], result["review"]))
  join_audio_worker(worker, errors)
  asr = read_json(extracted / "asr.json", {}) or {}
  log("  S3 speech: %s audio, %d words, %d sentences, %d corrections." % (
    format_seconds(asr.get("duration_s") or 0), len(asr.get("words") or []), len(asr.get("sentences") or []), len(asr.get("corrections") or [])))
  timeline_holder = {}

  def stage_s8():
    timeline_holder["result"] = build_timeline(package, settings, state)
    result = timeline_holder["result"]
    log("  S8 timeline: %d sections, %d chapters, %d sentences assigned." % (result["sections"], result["chapters"], result["sentences"]))

  def stage_s9():
    timeline = read_json(extracted / "timeline.json", {}) or {}
    text = render_transcript(timeline, extracted / "frames_md")
    problems = check_transcript(text, timeline)
    write_text_atomic(transcript_path_of(package), text)
    if problems:
      raise RuntimeError("transcript check failed: " + problems[0])
    log("  S9 render: '" + MARKDOWN_FOLDER + "/" + package.name + ".md' written, check OK.")

  signatures = signatures_for(package, settings)
  run_stage(state, "S8", signatures["S8"], stage_s8)
  run_stage(state, "S9", signatures["S9"], stage_s9)
  if s7_failed:
    log("  FAIL: frames not transcribed. Re-run sends only these.")
    return "failed"
  return "ok"


def run_rerender(package, settings):
  """S8 and S9 only; no client object and no request; a finalized package is left unchanged."""
  package = Path(package)
  extracted = package / "_extracted"
  if is_finalized(package):
    log("  Already finalized: the work files are gone, so the transcript is kept unchanged.")
    return "finalized"
  state = PipelineState(package / "_pipeline_state.json")
  signatures = signatures_for(package, settings)

  def stage_s8():
    result = build_timeline(package, settings, state)
    log("  S8 timeline: %d sections, %d chapters, %d sentences assigned." % (result["sections"], result["chapters"], result["sentences"]))

  def stage_s9():
    timeline = read_json(extracted / "timeline.json", {}) or {}
    text = render_transcript(timeline, extracted / "frames_md")
    problems = check_transcript(text, timeline)
    write_text_atomic(transcript_path_of(package), text)
    if problems:
      raise RuntimeError("transcript check failed: " + problems[0])
    log("  S9 render: '" + MARKDOWN_FOLDER + "/" + package.name + ".md' written, check OK.")

  run_stage(state, "S8", signatures["S8"], stage_s8)
  run_stage(state, "S9", signatures["S9"], stage_s9)
  return "ok"


def run_estimate(package, settings):
  """S4 to S6 plus the expected spend; no paid request; a finalized package is left unchanged."""
  package = Path(package)
  extracted = package / "_extracted"
  mp4_path = package / (package.name + ".mp4")
  if is_finalized(package):
    log("  Already finalized: nothing to estimate.")
    return "finalized"
  state = PipelineState(package / "_pipeline_state.json")
  signatures = signatures_for(package, settings)
  ffmpeg_path = find_binary("ffmpeg", settings["tools_folder"])
  ffprobe_path = find_binary("ffprobe", settings["tools_folder"])
  scan_holder = {"scan": None}

  def get_scan():
    if scan_holder["scan"] is None:
      scan_holder["scan"] = scan_video(mp4_path, ffmpeg_path, ffprobe_path)
    return scan_holder["scan"]

  def stage_s4():
    scan = get_scan()
    write_scan_summary(scan, extracted / "scan.json")

  def stage_s5():
    document = select_cosf(get_scan())
    write_json_atomic(extracted / "cosf.json", document)

  def stage_s6():
    document = read_json(extracted / "cosf.json", {}) or {}
    export_cosf(mp4_path, document, extracted / "cosf", ffmpeg_path, ffprobe_path)

  run_stage(state, "S4", signatures["S4"], stage_s4)
  run_stage(state, "S5", signatures["S5"], stage_s5)
  run_stage(state, "S6", signatures["S6"], stage_s6)
  cosf_document = read_json(extracted / "cosf.json", {}) or {}
  work = pending_frames(package, cosf_document, settings)
  log("  S7 estimate: %d requests, %.5f USD, 0 sent." % (len(work["pending"]), len(work["pending"]) * USD_PER_FRAME_ESTIMATE))
  return "estimate"


def summarize(results, bot_wall):
  """Summary line and exit code with the precedence 2 > 4 > 3 > 1 > 0."""
  ok = 0
  failed = 0
  guard = 0
  estimate = 0
  for item in results:
    if item["status"] == "ok":
      ok += 1
    elif item["status"] == "failed":
      failed += 1
    elif item["status"] == "spend_guard":
      guard += 1
    elif item["status"] == "estimate":
      estimate += 1
  requests = 0
  usd = 0.0
  for item in results:
    if "requests" in item:
      requests += int(item["requests"])
      usd += float(item["usd"])
      continue
    folder = item.get("folder")
    if not folder:
      continue
    state = read_json(Path(folder) / "_pipeline_state.json", {}) or {}
    spend = state.get("spend") or {}
    requests += int(spend.get("requests") or 0)
    usd += float(spend.get("usd") or 0.0)
  log("Summary: %d OK, %d failed, %d spend guard, %d estimate. %d paid requests, %.3f USD." % (ok, failed, guard, estimate, requests, usd))
  if guard:
    retVal = EXIT_SPEND_GUARD
  elif failed:
    retVal = EXIT_FAILED
  else:
    retVal = EXIT_OK
  if bot_wall:
    retVal = EXIT_BOT_WALL
  log("Exit code %d." % retVal)
  return retVal


def main(argv=None):
  """Run the phases and return the exit code."""
  try:
    arguments = parse_arguments(argv)
  except SystemExit as exit_error:
    return int(exit_error.code or 0)
  try:
    settings = settings_from_arguments(arguments)
  except ArgumentError as error:
    log("ERROR: " + str(error))
    return EXIT_ARGUMENTS
  results = []
  bot_wall = False
  try:
    if arguments.video and not settings["rerender"]:
      import_local_video(arguments.video, arguments.info_json, settings["output_folder"])
    if settings["rerender"]:
      for package in collect_packages(settings["output_folder"], settings["package"]):
        log("[ 1 / 1 ] Re-rendering '" + package.name + "'...")
        status = run_rerender(package, settings)
        results.append({"status": "ok" if status == "finalized" else status, "package": package.name, "folder": package})
    elif settings["estimate_only"]:
      for package in collect_packages(settings["output_folder"], settings["package"]):
        log("[ 1 / 1 ] Estimating '" + package.name + "'...")
        status = run_estimate(package, settings)
        results.append({"status": "ok" if status == "finalized" else status, "package": package.name, "folder": package})
    else:
      if settings["phase"] in ("network", "all"):
        urls = []
        if arguments.url:
          urls = [arguments.url]
        elif arguments.urls_file:
          urls = read_url_list(arguments.urls_file)
        if urls:
          phase_a = run_phase_a(urls, settings)
          bot_wall = phase_a["bot_wall"]
          results.extend(phase_a["results"])
      if settings["phase"] in ("process", "all"):
        try:
          find_binary("ffmpeg", settings["tools_folder"])
          find_binary("ffprobe", settings["tools_folder"])
        except FileNotFoundError as error:
          raise ArgumentError(str(error))
        packages = collect_packages(settings["output_folder"], settings["package"])
        for position in range(len(packages)):
          package = packages[position]
          log("[ %d / %d ] Processing '%s'..." % (position + 1, len(packages), package.name))
          started = time.perf_counter()
          try:
            status = run_package(package, settings)
          except ArgumentError as error:
            log("  ERROR: " + str(error))
            return EXIT_ARGUMENTS
          except Exception as error:
            log("  ERROR: " + type(error).__name__ + ": " + str(error)[:300])
            status = "failed"
          seconds = time.perf_counter() - started
          if status == "finalized":
            results.append({"status": "ok", "package": package.name, "folder": package, "requests": 0, "usd": 0.0})
            log("  OK. already finalized, nothing to do.")
            continue
          state = read_json(package / "_pipeline_state.json", {}) or {}
          state["wall_s"] = round(seconds, 2)
          write_json_atomic(package / "_pipeline_state.json", state)
          spend = state.get("spend") or {}
          cosf_document = read_json(package / "_extracted" / "cosf.json", {}) or {}
          counts = cosf_document.get("counts") or {}
          if settings["finalize"] and status == "ok":
            if finalize_package(package, settings) != "ok":
              status = "failed"
          results.append({
            "status": status, "package": package.name, "folder": package,
            "requests": int(spend.get("requests") or 0), "usd": float(spend.get("usd") or 0.0),
          })
          label = "OK." if status == "ok" else status.upper() + "."
          log("  %s %s wall time, %d COSF, %d paid requests, %.3f USD." % (
            label, format_seconds(seconds), counts.get("cosf", 0), int(spend.get("requests") or 0), float(spend.get("usd") or 0.0)))
  except ArgumentError as error:
    log("ERROR: " + str(error))
    return EXIT_ARGUMENTS
  return summarize(results, bot_wall)

# ----------------------------------------- END: R12 orchestration ----------------------------------------------------------------


# ----------------------------------------- START: R13 finalize ------------------------------------------------------------------

SUMMARY_SCHEMA_VERSION = 1
SUMMARY_KEYS = ["schema_version", "generated_at", "video", "output", "settings", "metrics", "cost"]


def count_of(value):
  """Item count of a list, or the number itself."""
  if isinstance(value, (list, tuple)):
    return len(value)
  if isinstance(value, (int, float)):
    return int(value)
  return 0


def folder_bytes(path):
  """Total size in bytes of every file below a folder."""
  path = Path(path)
  total = 0
  if not path.exists():
    return total
  for item in path.rglob("*"):
    if item.is_file():
      total += item.stat().st_size
  return total


def summary_settings(settings, prompt_version, glossary, s7_run=None):
  """Every run setting of one package; the frame settings come from the S7 run that produced the frames when the state records it."""
  frames = {
    "frame_model": settings["frame_model"], "frame_endpoint": settings["frame_endpoint"],
    "frame_provider": settings.get("frame_provider") or "openai", "frame_fallback_used": bool(settings.get("frame_fallback_used")),
  }
  source = "current settings"
  if s7_run:
    for key in frames:
      if key in s7_run:
        frames[key] = s7_run[key]
    source = "S7 run"
  retVal = {
    "frame_model": frames["frame_model"], "frame_endpoint": frames["frame_endpoint"],
    "frame_provider": frames["frame_provider"], "frame_fallback_used": bool(frames["frame_fallback_used"]),
    "frame_settings_source": source, "frame_key_name": settings["frame_key_name"], "prompt_version": prompt_version,
    "workers": MAX_WORKERS, "number_check": bool(settings["number_check"]),
    "glossary_file": str(settings["glossary_file"] or ""), "glossary_terms": glossary,
    "phase": settings["phase"], "force_api": bool(settings["force_api"]),
    "speech": {
      "recognizer": PARAKEET_MODEL, "quantization": PARAKEET_QUANTIZATION, "vad": VAD_NAME,
      "glossary_threshold": GLOSSARY_THRESHOLD, "sentence_pause_s": SENTENCE_PAUSE_SECONDS,
    },
    "scan": {
      "fps": SCAN_FPS, "width": SCAN_WIDTH, "ink_threshold": INK_THRESHOLD,
      "region_change": REGION_CHANGE, "region_share": REGION_SHARE,
    },
    "selection": selection_parameters(),
    "export": {"max_height": EXPORT_MAX_HEIGHT, "quality": EXPORT_QUALITY},
    "alignment": {"snap_s": SNAP_SECONDS, "paragraph_pause_s": PARAGRAPH_PAUSE_SECONDS, "max_sentences": MAX_SENTENCES_PER_PARAGRAPH},
    "render": {"render_version": RENDER_VERSION, "content_levels": [CONTENT_LEVEL_WITH_CHAPTERS, CONTENT_LEVEL_WITHOUT_CHAPTERS]},
  }
  return retVal


def build_summary(package, settings, transcript_bytes):
  """transcription.json: settings, metrics, and cost of one finished package."""
  package = Path(package)
  extracted = package / "_extracted"
  state = read_json(package / "_pipeline_state.json", {}) or {}
  info = read_json(extracted / "info.json", {}) or {}
  scan = read_json(extracted / "scan.json", {}) or {}
  cosf_document = read_json(extracted / "cosf.json", {}) or {}
  asr = read_json(extracted / "asr.json", {}) or {}
  timeline = read_json(extracted / "timeline.json", {}) or {}
  cost_records = read_json(extracted / "cost.json", []) or []
  mp4_path = package / (package.name + ".mp4")
  _prompt_text, prompt_version = load_prompt(settings["prompt_path"])
  glossary = load_glossary(info, settings.get("glossary_file"))
  duration = float(scan.get("duration") or info.get("duration") or 0.0)
  source_width = None
  source_height = None
  try:
    source_width, source_height, probed_duration = probe_video(mp4_path, find_binary("ffprobe", settings["tools_folder"]))
    if probed_duration:
      duration = float(probed_duration)
  except (FileNotFoundError, RuntimeError, KeyError, IndexError, ValueError, subprocess.SubprocessError):
    pass
  counts = cosf_document.get("counts") or {}
  cosf_total = int(counts.get("cosf") or len(cosf_document.get("cosf") or []))
  coverage = timeline.get("coverage") or {}
  stages = {}
  stage_seconds = 0.0
  for name in STAGE_ORDER:
    record = (state.get("stages") or {}).get(name) or {}
    if not record:
      continue
    stages[name] = {"status": record.get("status") or "", "seconds": float(record.get("seconds") or 0.0)}
    stage_seconds += float(record.get("seconds") or 0.0)
  wall_s = float(state.get("wall_s") or 0.0)
  spend = state.get("spend") or {}
  requests = int(spend.get("requests") or 0)
  usd = float(spend.get("usd") or 0.0)
  tokens_in = 0
  tokens_out = 0
  per_request = []
  for record in cost_records:
    tokens_in += int(record.get("input_tokens") or 0)
    tokens_out += int(record.get("output_tokens") or 0)
    per_request.append({
      "cosf_id": record.get("cosf_id") or "", "model": record.get("model") or "",
      "prompt_version": record.get("prompt_version") or "", "input_tokens": int(record.get("input_tokens") or 0),
      "output_tokens": int(record.get("output_tokens") or 0), "usd": float(record.get("usd") or 0.0),
      "seconds": float(record.get("seconds") or 0.0),
    })
  exported = 0
  transcribed = 0
  frames_folder = extracted / "frames_md"
  for record in cosf_document.get("cosf") or []:
    if record.get("decision") == "repeat":
      continue
    exported += 1
    if (frames_folder / (str(record.get("cosf_id") or "") + ".md")).exists():
      transcribed += 1
  not_transcribed = 0
  for entry in timeline.get("cosf") or []:
    if entry.get("status") == "missing":
      not_transcribed += 1
  sentences = asr.get("sentences") or []
  words = asr.get("words") or []
  retVal = {
    "schema_version": SUMMARY_SCHEMA_VERSION,
    "generated_at": datetime.now().astimezone().isoformat(timespec="seconds"),
    "video": {
      "title": info.get("title") or package.name, "video_id": info.get("id") or "",
      "url": info.get("webpage_url") or "", "channel": info.get("channel") or "",
      "upload_date": format_upload_date(info.get("upload_date") or ""),
      "duration_s": round(duration, 2), "width": source_width, "height": source_height,
      "language": (info.get("language") or "")[:2].lower(),
      "mp4": mp4_path.name, "mp4_bytes": mp4_path.stat().st_size if mp4_path.exists() else 0,
    },
    "output": {
      "transcript": transcript_path_of(package).relative_to(package).as_posix(), "transcript_bytes": int(transcript_bytes),
      "sections": len(timeline.get("cosf") or []), "chapters": len(timeline.get("chapters") or []),
      "sentences": len(sentences), "words": len(words),
      "coverage": {
        "cosf": int(coverage.get("cosf") or 0), "repeats": int(coverage.get("repeats") or 0),
        "scenes": int(coverage.get("scenes") or 0), "largest_gap_s": float(coverage.get("largest_gap") or 0.0),
      },
    },
    "settings": summary_settings(settings, prompt_version, glossary, ((state.get("stages") or {}).get("S7") or {}).get("run")),
    "metrics": {
      "stages": stages,
      "timing": {
        "wall_s": round(wall_s, 2), "stage_s_total": round(stage_seconds, 2), "video_s": round(duration, 2),
        "wall_per_video_minute_s": round(wall_s / (duration / 60.0), 1) if duration else 0.0,
      },
      "scan": {
        "frame_count": int(scan.get("frame_count") or 0), "region_masked_share": float(scan.get("region_masked_share") or 0.0),
        "scan_s": float((scan.get("timing") or {}).get("scan_s") or 0.0),
      },
      "selection": {
        "states": int(counts.get("states") or 0), "cosf": cosf_total,
        "slide": int(counts.get("slide") or 0), "scene": int(counts.get("scene") or 0),
        "repeat": int(counts.get("repeat") or 0), "dwell_kept": count_of(cosf_document.get("dwell_kept")),
        "camera_shots": count_of(cosf_document.get("camera_shots")), "camera_merged": count_of(cosf_document.get("camera_merged")),
        "selection_s": float((cosf_document.get("timing") or {}).get("selection_s") or 0.0),
      },
      "speech": {
        "duration_s": round(float(asr.get("duration_s") or 0.0), 2), "recognize_s": float(asr.get("recognize_s") or 0.0),
        "words": len(words), "sentences": len(sentences), "corrections": len(asr.get("corrections") or []),
      },
      "frames": {
        "cosf_total": cosf_total, "cosf_exported": exported, "transcribed": transcribed,
        "cached": max(0, transcribed - requests), "requests": requests, "not_transcribed": not_transcribed,
      },
      "alignment": {
        "sections": len(timeline.get("cosf") or []), "chapters": len(timeline.get("chapters") or []),
        "sentences_assigned": len(sentences),
      },
      "warnings": list(state.get("warnings") or []),
    },
    "cost": {
      "requests": requests, "usd": round(usd, 6),
      "usd_per_frame": round(usd / requests, 6) if requests else 0.0,
      "usd_per_video_hour": round(usd / (duration / 3600.0), 6) if duration else 0.0,
      "tokens_in": tokens_in, "tokens_out": tokens_out,
      "per_request": per_request,
    },
  }
  return retVal


def finalize_package(package, settings):
  """Write transcription.json, remove the work files, and emit the four guards."""
  package = Path(package)
  extracted = package / "_extracted"
  state_path = package / "_pipeline_state.json"
  transcript_path = transcript_path_of(package)
  summary_path = summary_path_of(package)
  transcript_bytes = transcript_path.stat().st_size if transcript_path.exists() else 0
  if transcript_bytes <= 0:
    log("  GUARD: transcript_present FAIL package=" + package.name)
    return "failed"
  log("  GUARD: transcript_present OK bytes=%d" % transcript_bytes)
  write_json_atomic(summary_path, build_summary(package, settings, transcript_bytes))
  written = read_json(summary_path, {}) or {}
  found = 0
  for key in SUMMARY_KEYS:
    if key in written:
      found += 1
  if found != len(SUMMARY_KEYS):
    log("  GUARD: summary_keys FAIL expected=%d actual=%d" % (len(SUMMARY_KEYS), found))
    return "failed"
  log("  GUARD: summary_keys OK expected=%d actual=%d" % (len(SUMMARY_KEYS), found))
  removed_bytes = folder_bytes(extracted)
  if extracted.exists():
    shutil.rmtree(extracted, ignore_errors=True)
  if state_path.exists():
    removed_bytes += state_path.stat().st_size
    state_path.unlink()
  index_path = Path(settings["output_folder"]) / "_url_index.json"
  if index_path.exists() and len(collect_packages(settings["output_folder"], "")) <= 1:
    index_path.unlink()
  if extracted.exists() or state_path.exists():
    log("  GUARD: work_removed FAIL package=" + package.name)
    return "failed"
  log("  GUARD: work_removed OK removed_mb=%.1f" % (removed_bytes / (1024.0 * 1024.0)))
  legacy_transcript = package / (package.name + ".md")
  if legacy_transcript.exists():
    legacy_transcript.unlink()
    log("  Removed the transcript at the package root; the transcript lives in '%s'." % MARKDOWN_FOLDER)
  files = 0
  for item in package.rglob("*"):
    if item.is_file():
      files += 1
  if files != 3:
    log("  GUARD: package_files FAIL expected=3 actual=%d" % files)
    return "failed"
  log("  GUARD: package_files OK expected=3 actual=%d" % files)
  log("  Finalized: '%s' holds the MP4 and '%s' with the transcript and transcription.json." % (package.name, MARKDOWN_FOLDER))
  return "ok"

# ----------------------------------------- END: R13 finalize --------------------------------------------------------------------


if __name__ == "__main__":
  sys.exit(main())
