#!/usr/bin/env python3
"""
discover-models.py - Model discovery, retrieval, search, and benchmark comparison.

Subcommands:
  new      candidates = source models not in the registry (aliases and resellers removed)
  fetch    one model or all models as ModelRecords
  search   local filter over cached ModelRecords
  compare  benchmark table for named models

Read-only: never writes model-registry.json, model-pricing.json,
model-parameter-mapping.json, MODEL_INVENTORY.md, or the local registry.

Usage:
  python discover-models.py new --keys-file keys.txt
  python discover-models.py fetch vendor/model-x --format json
  python discover-models.py search --open-weight --max-params 40000000000
  python discover-models.py compare vendor/model-x vendor/model-y
"""

import argparse, csv, hashlib, io, json, os, re, sys, time
from datetime import date, datetime, timezone
from decimal import Decimal, InvalidOperation
from operator import itemgetter
from pathlib import Path

SKILL_FOLDER = Path(__file__).resolve().parent.parent
DEFAULT_CACHE_FOLDER = Path('_download_gitignore') / 'llm-discover'
KEY_NAMES = ('OPENROUTER_API_KEY', 'ARTIFICIAL_ANALYSIS_API_KEY', 'HF_TOKEN')
RETENTION_KEEP = 3
MAX_AA_PAGES = 5
DEFAULT_MAX_HF_REQUESTS = 50
MAX_COMPARE_MODELS = 20
REQUEST_TIMEOUT = 30
RETRY_WAITS = (2, 4)
MAX_RETRY_AFTER = 60
MAX_SLUG_LENGTH = 128
CLOSEST_MATCH_COUNT = 5

SOURCES = {
  'openrouter': {
    'tier': 0, 'key_name': None, 'required_key': False, 'body_type': 'json',
    'url': 'https://openrouter.ai/api/v1/models?output_modalities=all',
    'attribution': 'Data: OpenRouter (openrouter.ai)'
  },
  'openrouter-endpoints': {
    'tier': 0, 'key_name': None, 'required_key': False, 'body_type': 'json',
    'url_template': 'https://openrouter.ai/api/v1/models/{model}/endpoints',
    'attribution': 'Data: OpenRouter (openrouter.ai)'
  },
  'openrouter-site': {
    'tier': 1, 'key_name': None, 'required_key': False, 'body_type': 'json',
    'url': 'https://openrouter.ai/api/frontend/v1/public/models',
    'attribution': 'Data: OpenRouter (openrouter.ai)'
  },
  'openrouter-benchmarks': {
    'tier': 2, 'key_name': 'OPENROUTER_API_KEY', 'required_key': True, 'body_type': 'json',
    'url': 'https://openrouter.ai/api/v1/benchmarks',
    'attribution': 'Data: OpenRouter (openrouter.ai)'
  },
  'models-dev': {
    'tier': 0, 'key_name': None, 'required_key': False, 'body_type': 'json',
    'url': 'https://models.dev/api.json',
    'attribution': 'Data: models.dev'
  },
  'litellm': {
    'tier': 0, 'key_name': None, 'required_key': False, 'body_type': 'json',
    'url': 'https://raw.githubusercontent.com/BerriAI/litellm/main/model_prices_and_context_window.json',
    'attribution': 'Data: LiteLLM (github.com/BerriAI/litellm)'
  },
  'epoch-eci': {
    'tier': 0, 'key_name': None, 'required_key': False, 'body_type': 'csv',
    'url': 'https://epoch.ai/data/eci_scores.csv',
    'attribution': 'Epoch AI, Epoch Capabilities Index (epoch.ai)'
  },
  'huggingface': {
    'tier': 0, 'key_name': 'HF_TOKEN', 'required_key': False, 'body_type': 'json',
    'url_template': 'https://huggingface.co/api/models/{model}?expand[]=safetensors&expand[]=gguf',
    'attribution': 'Data: Hugging Face (huggingface.co)'
  },
  'openocr': {
    'tier': 0, 'key_name': None, 'required_key': False, 'body_type': 'json',
    'url': 'https://api.open-ocr.com/v1/engines',
    'attribution': 'OpenOCR (open-ocr.com)'
  },
  'artificial-analysis': {
    'tier': 3, 'key_name': 'ARTIFICIAL_ANALYSIS_API_KEY', 'required_key': True, 'body_type': 'json',
    'url': 'https://artificialanalysis.ai/api/v2/language/models/free',
    'attribution': 'Benchmark data: Artificial Analysis (artificialanalysis.ai)'
  }
}

BULK_FALLBACK_ORDER = ('openrouter', 'models-dev', 'litellm')
PRECEDENCE = ('openrouter', 'models-dev', 'litellm')
LITELLM_MODES = ('chat', 'completion', 'responses', 'embedding')

AA_BENCHMARK_FIELDS = {
  'intelligence_index': 'aa_intelligence_index',
  'finance_and_accounting_index': 'aa_finance_and_accounting_index',
  'strategy_and_ops_index': 'aa_strategy_and_ops_index',
  'legal_index': 'aa_legal_index',
  'healthcare_and_medical_index': 'aa_healthcare_and_medical_index',
  'engineering_index': 'aa_engineering_index',
  'economics_index': 'aa_economics_index',
  'cyber_index': 'aa_cyber_index',
  'openness_index': 'aa_openness_index',
  'multilingual_index': 'aa_multilingual_index',
  'decision_index': 'aa_decision_index'
}
RETIRED_AA_FIELDS = ('coding_index', 'agentic_index')
BENCHMARK_NAMES = tuple(AA_BENCHMARK_FIELDS.values()) + ('epoch_eci', 'openocr_hard', 'openocr_easy')

DTYPE_WIDTHS = {'F64': 8, 'F32': 4, 'BF16': 2, 'F16': 2, 'F8_E4M3': 1, 'F8_E5M2': 1, 'I8': 1, 'U8': 1}

MERGE_FIELDS = (
  'name', 'author', 'description', 'context_window', 'max_output', 'input_modalities', 'output_modalities',
  'supports_tools', 'supports_reasoning', 'supports_prompt_caching', 'is_open_weight', 'hugging_face_id',
  'canonical_model_id', 'release_date', 'catalog_added', 'epoch_date', 'deprecation_date', 'successor_model',
  'expiration_date', 'price_input_per_1m', 'price_cached_per_1m', 'price_output_per_1m',
  'parameter_count', 'parameters_by_dtype', 'weight_bytes'
)

OUTPUT_FIELDS = (
  'record_id', 'name', 'author', 'description', 'source_ids', 'canonical_model_id', 'hugging_face_id',
  'is_alias', 'registry_model_id', 'local_registry_id', 'context_window', 'max_output',
  'input_modalities', 'output_modalities', 'supports_tools', 'supports_reasoning', 'supports_prompt_caching',
  'is_open_weight', 'price_input_per_1m', 'price_cached_per_1m', 'price_output_per_1m', 'price_basis',
  'release_date', 'catalog_added', 'deprecation_date', 'successor_model', 'expiration_date',
  'parameter_count', 'parameters_by_dtype', 'weight_bytes', 'benchmarks', 'field_sources', 'conflicts', 'fetched_at'
)

KEY_VALUES = []

class UsageError(Exception):
  """Invalid arguments or an unresolvable model argument."""

class ParseError(Exception):
  """A response body that does not hold the expected shape."""

class MissingDependency(Exception):
  """A package the network path needs is not installed."""

def configure_console():
  for stream in (sys.stdout, sys.stderr):
    reconfigure = getattr(stream, 'reconfigure', None)
    if reconfigure is None:
      continue
    try:
      reconfigure(encoding='utf-8')
    except (ValueError, OSError):
      pass

def redact(text):
  """Replace every loaded key value with *** in any outgoing text."""
  retVal = str(text)
  for value in KEY_VALUES:
    if value:
      retVal = retVal.replace(value, '***')
  return retVal

def log_info(text):
  print(redact(text), file=sys.stderr)

def log_warning(text):
  print(redact('WARNING: ' + str(text)), file=sys.stderr)

def count_label(count, singular, plural=None):
  if count == 1:
    return f'{count} {singular}'
  return f'{count} {plural or singular + "s"}'

class KeyState:
  """Per-run state of one key: presence and a disabled reason, never the value."""

  def __init__(self, name):
    self.name = name
    self.present = False
    self.disabled_reason = None

  @property
  def usable(self):
    return self.present and self.disabled_reason is None

def load_keys(keys_file_path, warn_function):
  """Read NAME=value lines for the three known key names."""
  retVal = {}
  if not keys_file_path:
    warn_function('No --keys-file given -> keyless run')
    return retVal
  path = Path(keys_file_path)
  if not path.exists():
    warn_function(f"Keys file not found: '{path}' -> keyless run")
    return retVal
  try:
    text = path.read_text(encoding='utf-8-sig')
  except OSError as error:
    warn_function(f"Keys file unreadable: '{path}' ({error}) -> keyless run")
    return retVal
  for line_number, line in enumerate(text.splitlines(), start=1):
    stripped = line.strip()
    if not stripped or stripped.startswith('#'):
      continue
    if '=' not in stripped:
      warn_function(f'Keys file line {line_number} ignored (no = sign)')
      continue
    name, value = stripped.split('=', 1)
    name = name.strip()
    value = value.strip()
    if name in KEY_NAMES and value:
      retVal[name] = value
  return retVal

class Response:
  """One HTTP response: status, headers, raw body."""

  def __init__(self, status_code, headers, body):
    self.status_code = status_code
    self.headers = dict(headers or {})
    self.body = body if isinstance(body, bytes) else str(body).encode('utf-8')

  @property
  def text(self):
    return self.body.decode('utf-8', errors='replace')

  def header(self, name):
    for key, value in self.headers.items():
      if key.lower() == name.lower():
        return value
    return None

class SourceFailure:
  """A request that produced no usable response."""

  def __init__(self, reason, message=''):
    self.reason = reason
    self.message = message

  def __str__(self):
    return self.message or self.reason

class HttpTransport:
  """Real transport: imports httpx on first use, refuses to run inside tests."""

  def __init__(self):
    self._client = None

  def get(self, url, headers=None, timeout=REQUEST_TIMEOUT):
    if os.environ.get('LLMDISCOVER_TEST') == '1':
      raise RuntimeError('network access is blocked inside the test suite')
    if self._client is None:
      try:
        import httpx
      except ImportError:
        raise MissingDependency('httpx missing -> install per SETUP.md')
      self._client = httpx.Client(follow_redirects=True)
    response = self._client.get(url, headers=headers or {}, timeout=timeout)
    return Response(response.status_code, dict(response.headers), response.content)

def request_with_retries(transport, url, headers=None, sleep_function=time.sleep):
  """GET with 2 retries on 429, 5xx, and connection errors (LLMDISCOVER-NFR-02)."""
  last_message = ''
  for attempt in range(len(RETRY_WAITS) + 1):
    try:
      response = transport.get(url, headers or {}, REQUEST_TIMEOUT)
    except MissingDependency:
      raise
    except Exception as error:
      last_message = f'{type(error).__name__}: {error}'
      if attempt < len(RETRY_WAITS):
        sleep_function(RETRY_WAITS[attempt])
        continue
      return SourceFailure('connection_error', last_message)
    if response.status_code == 429 or 500 <= response.status_code < 600:
      last_message = f'HTTP {response.status_code}'
      wait = RETRY_WAITS[attempt] if attempt < len(RETRY_WAITS) else None
      retry_after = response.header('Retry-After')
      if retry_after:
        try:
          retry_after_seconds = int(float(retry_after))
        except ValueError:
          retry_after_seconds = None
        if retry_after_seconds is not None:
          if retry_after_seconds > MAX_RETRY_AFTER:
            return SourceFailure('retry_after_too_long', f'Retry-After {retry_after_seconds}s exceeds {MAX_RETRY_AFTER}s')
          wait = retry_after_seconds
      if wait is None:
        return SourceFailure('http_error', last_message)
      sleep_function(wait)
      continue
    return response
  return SourceFailure('http_error', last_message)

def slug_for_path(value):
  """Turn a model ID or parameter into a Windows-safe file name fragment."""
  retVal = str(value).replace('/', '--')
  for character in ':*?"<>|':
    retVal = retVal.replace(character, '_')
  retVal = retVal.strip('. ')
  if len(retVal) > MAX_SLUG_LENGTH - 9:
    digest = hashlib.sha1(retVal.encode('utf-8')).hexdigest()[:8]
    retVal = retVal[:MAX_SLUG_LENGTH - 9] + '-' + digest
  return retVal

class Snapshot:
  """One cached raw response of one source on one day."""

  def __init__(self, path, meta, body, age_days):
    self.path = path
    self.meta = meta
    self.body = body
    self.age_days = age_days

  @property
  def is_stale(self):
    return self.age_days > 0

class SnapshotCache:
  """Daily Snapshot files in one folder, atomic writes, newest 3 kept."""

  def __init__(self, folder, run_date, warn_function):
    self.folder = Path(folder)
    self.run_date = run_date
    self.warn = warn_function
    self.writable = True

  def body_path(self, source_id, parameter=None):
    extension = 'csv' if SOURCES[source_id]['body_type'] == 'csv' else 'json'
    name = f'{self.run_date.isoformat()}_{source_id}'
    if parameter:
      name += '_' + slug_for_path(parameter)
    return self.folder / f'{name}.{extension}'

  def meta_path(self, body_path):
    return body_path.with_suffix('.meta.json')

  def write_snapshot(self, source_id, parameter, body_bytes, meta):
    if not self.writable:
      return None
    body_path = self.body_path(source_id, parameter)
    meta_path = self.meta_path(body_path)
    try:
      self.folder.mkdir(parents=True, exist_ok=True)
      self._atomic_write(body_path, body_bytes)
      self._atomic_write(meta_path, json.dumps(meta, indent=1, ensure_ascii=False).encode('utf-8'))
    except OSError as error:
      self.writable = False
      self.warn(f"Cache folder not writable ('{self.folder}'): {error} -> no Snapshot saved")
      return None
    return body_path

  def _atomic_write(self, path, data):
    temporary = path.with_name(f'.tmp_{os.getpid()}_{path.name}')
    temporary.write_bytes(data)
    os.replace(temporary, path)

  def find_same_day(self, source_id, parameter=None):
    return self._load(self.body_path(source_id, parameter), 0)

  def find_newest(self, source_id, parameter=None):
    extension = 'csv' if SOURCES[source_id]['body_type'] == 'csv' else 'json'
    prefix = source_id if not parameter else f'{source_id}_{slug_for_path(parameter)}'
    if not self.folder.exists():
      return None
    paths = []
    for path in self.folder.glob(f'*_{prefix}.{extension}'):
      if '.tmp_' in path.name:
        continue
      if self._read_meta(path) is None:
        continue
      paths.append(path)
    paths.sort(reverse=True)
    for path in paths:
      return self._load(path, self._age_days(path))
    return None

  def _load(self, body_path, age_days):
    meta = self._read_meta(body_path)
    if meta is None:
      return None
    try:
      body = body_path.read_bytes()
    except OSError:
      return None
    return Snapshot(body_path, meta, body, age_days)

  def _read_meta(self, body_path):
    meta_path = self.meta_path(body_path)
    if not meta_path.exists():
      return None
    try:
      return json.loads(meta_path.read_text(encoding='utf-8'))
    except (OSError, ValueError):
      return None

  def _age_days(self, body_path):
    try:
      file_date = date.fromisoformat(body_path.name[:10])
    except ValueError:
      return 999
    return (self.run_date - file_date).days

  def apply_retention(self, source_id, parameter=None, skip_delete=False):
    """Keep the newest 3 Snapshots per source and parameter value; drop old temp files."""
    if not self.folder.exists():
      return
    extension = 'csv' if SOURCES[source_id]['body_type'] == 'csv' else 'json'
    prefix = source_id if not parameter else f'{source_id}_{slug_for_path(parameter)}'
    paths = []
    for path in self.folder.glob(f'*_{prefix}.{extension}'):
      if '.tmp_' in path.name:
        continue
      paths.append(path)
    paths.sort(reverse=True)
    if not skip_delete:
      for path in paths[RETENTION_KEEP:]:
        try:
          path.unlink()
          self.meta_path(path).unlink(missing_ok=True)
        except OSError:
          pass
    cutoff = time.time() - 86400
    for path in self.folder.glob('*'):
      if '.tmp_' not in path.name:
        continue
      try:
        if path.stat().st_mtime < cutoff:
          path.unlink()
      except OSError:
        pass

def describe_body(text):
  if text.lstrip().startswith('<'):
    return 'text/html'
  return 'application/json'

def parse_body(source_id, body_bytes):
  """Parse a body and check its top-level shape; a bad body raises ParseError."""
  text = body_bytes.decode('utf-8-sig', errors='replace')
  if SOURCES[source_id]['body_type'] == 'csv':
    header = text.lstrip('\ufeff').split('\n', 1)[0]
    if 'Model' not in header:
      raise ParseError(f"CSV header does not name the Model column ({text[:80]!r})")
    return text
  try:
    parsed = json.loads(text)
  except ValueError:
    raise ParseError(f"{describe_body(text)}, {text[:80]!r}")
  if source_id in ('openrouter', 'openrouter-benchmarks', 'openrouter-endpoints'):
    if not isinstance(parsed, dict) or not isinstance(parsed.get('data'), list):
      raise ParseError(f"no 'data' list ({text[:80]!r})")
  elif source_id in ('models-dev', 'litellm', 'huggingface', 'openrouter-site'):
    if not isinstance(parsed, dict) or not parsed:
      raise ParseError(f"no object body ({text[:80]!r})")
  elif source_id == 'artificial-analysis':
    if not isinstance(parsed, dict) or not any(isinstance(parsed.get(key), list) for key in ('data', 'models', 'results')):
      raise ParseError(f"no model list ({text[:80]!r})")
  elif source_id == 'openocr':
    if not isinstance(parsed, (list, dict)):
      raise ParseError(f"no engine list ({text[:80]!r})")
  return parsed

def parse_huggingface_list(body_bytes):
  text = body_bytes.decode('utf-8-sig', errors='replace')
  try:
    parsed = json.loads(text)
  except ValueError:
    raise ParseError(f"{describe_body(text)}, {text[:80]!r}")
  if not isinstance(parsed, list):
    raise ParseError(f"no repository list ({text[:80]!r})")
  return parsed

def count_records(source_id, parsed):
  if source_id == 'openrouter':
    return len(parsed.get('data') or [])
  if source_id == 'models-dev':
    total = 0
    for provider in parsed.values():
      if isinstance(provider, dict):
        total += len(provider.get('models') or {})
    return total
  if source_id == 'litellm':
    return len(parsed)
  if source_id == 'epoch-eci':
    return max(len(parsed.strip().splitlines()) - 1, 0)
  if source_id == 'huggingface':
    return 1
  if source_id == 'openocr':
    return len(parsed if isinstance(parsed, list) else (parsed.get('engines') or parsed.get('data') or []))
  if source_id == 'artificial-analysis':
    return len(parsed.get('data') or parsed.get('models') or parsed.get('results') or [])
  if source_id == 'openrouter-benchmarks':
    return len(parsed.get('data') or [])
  if source_id == 'openrouter-site':
    return len(((parsed.get('data') or {}).get('models')) or [])
  if source_id == 'openrouter-endpoints':
    return len(parsed.get('data') or [])
  return 0

def build_url(source_id, parameter=None):
  source = SOURCES[source_id]
  if parameter and source.get('url_template'):
    return source['url_template'].format(model=parameter)
  return source['url']

def build_headers(source_id, context):
  source = SOURCES[source_id]
  key_name = source['key_name']
  if not key_name:
    return {}
  state = context.key_states.get(key_name)
  if state is None or not state.usable:
    return {}
  value = context.keys.get(key_name)
  if not value:
    return {}
  if source_id == 'artificial-analysis':
    return {'x-api-key': value}
  return {'Authorization': f'Bearer {value}'}

class SourceResult:
  """Outcome of resolving one source for one run."""

  def __init__(self, source_id, records=None, status='failed', stale_days=0, meta=None, parameter=None):
    self.source_id = source_id
    self.records = records
    self.status = status
    self.stale_days = stale_days
    self.meta = meta or {}
    self.parameter = parameter

  @property
  def supplied(self):
    return self.status in ('fresh', 'same_day', 'stale')

def announce(index, total, source_id, parameter=None):
  suffix = f' ({parameter})' if parameter else ''
  log_info(f'[ {index} / {total} ] Source \'{source_id}\'{suffix}...')

def request_artificial_analysis(context):
  """Read the free language-models list, at most MAX_AA_PAGES pages, merged into one body."""
  url = SOURCES['artificial-analysis']['url']
  merged = []
  meta = {}
  reset = None
  remaining = None
  for page in range(1, MAX_AA_PAGES + 1):
    page_url = url if page == 1 else f'{url}?page={page}'
    response = request_with_retries(context.transport, page_url, build_headers('artificial-analysis', context), context.sleep_function)
    if isinstance(response, SourceFailure):
      return response
    if response.status_code in (401, 403, 410) or response.status_code >= 400:
      return response
    try:
      body = json.loads(response.text)
    except ValueError:
      return SourceFailure('parse_error', f"{describe_body(response.text)}, {response.text[:80]!r}")
    merged.extend(body.get('data') or body.get('models') or body.get('results') or [])
    meta = body.get('meta') or {}
    remaining = response.header('X-RateLimit-Remaining')
    reset = response.header('X-RateLimit-Reset')
    pagination = body.get('pagination') or {}
    if not pagination.get('has_more'):
      break
    if page == MAX_AA_PAGES:
      log_warning(f'page limit reached ({MAX_AA_PAGES} pages) -> keeping the pages read')
      break
  merged_body = json.dumps({'data': merged, 'meta': meta}, ensure_ascii=False).encode('utf-8')
  return {'body': merged_body, 'reset': reset, 'remaining': remaining}

def resolve_source(context, source_id, parameter=None):
  """Resolve one source per LLMDISCOVER-SP01 Section 8.1."""
  source = SOURCES[source_id]
  previous = context.cache.find_newest(source_id, parameter)
  if context.offline:
    if previous is None:
      context.warn(f"Source '{source_id}' has no Snapshot and --offline forbids requests")
      return SourceResult(source_id, status='failed', parameter=parameter)
    try:
      parsed = parse_body(source_id, previous.body)
    except ParseError as error:
      context.warn(f"Snapshot {previous.path.name} does not parse ({error})")
      return SourceResult(source_id, status='failed', parameter=parameter)
    log_info(f'  Snapshot {previous.path.name} used (offline, {"STALE, " if previous.is_stale else ""}{count_label(previous.age_days, "day")}).')
    return SourceResult(source_id, records=parsed, status='stale' if previous.is_stale else 'same_day', stale_days=previous.age_days, meta=previous.meta, parameter=parameter)
  if not context.refresh:
    same_day = context.cache.find_same_day(source_id, parameter)
    if same_day is not None:
      try:
        parsed = parse_body(source_id, same_day.body)
      except ParseError:
        parsed = None
      if parsed is not None:
        log_info(f"  Same-day Snapshot used, {count_label(same_day.meta.get('record_count', 0), 'entry', 'entries')}, 0 requests.")
        return SourceResult(source_id, records=parsed, status='same_day', meta=same_day.meta, parameter=parameter)
  key_name = source['key_name']
  key_state = context.key_states.get(key_name) if key_name else None
  if source['required_key'] and (key_state is None or not key_state.usable):
    reason = 'absent' if key_state is None or not key_state.present else key_state.disabled_reason
    log_info(f"  Source '{source_id}' skipped (key {key_name} {reason}).")
    return SourceResult(source_id, status='skipped_no_key', parameter=parameter)
  if source_id == 'artificial-analysis' and previous is not None:
    reset = previous.meta.get('rate_limit_reset')
    if reset:
      try:
        reset_time = float(reset)
      except (TypeError, ValueError):
        reset_time = 0
      if context.run_datetime.timestamp() < reset_time:
        log_info(f"  Source 'artificial-analysis' skipped: rate limit resets at {datetime.fromtimestamp(reset_time).isoformat()}")
        return SourceResult(source_id, status='skipped_rate_limit', parameter=parameter)
  url = build_url(source_id, parameter)
  if source_id == 'artificial-analysis':
    outcome = request_artificial_analysis(context)
    if isinstance(outcome, SourceFailure):
      context.warn(f"Source '{source_id}' failed: {outcome}")
      return fallback_or_fail(context, source_id, parameter)
    if isinstance(outcome, Response):
      response = outcome
      reset = None
      remaining = None
    else:
      response = Response(200, {}, outcome['body'])
      reset = outcome['reset']
      remaining = outcome['remaining']
  else:
    reset = None
    remaining = None
    response = request_with_retries(context.transport, url, build_headers(source_id, context), context.sleep_function)
    if isinstance(response, SourceFailure):
      context.warn(f"Source '{source_id}' failed: {response}")
      return fallback_or_fail(context, source_id, parameter)
  if response.status_code == 410:
    context.warn(f"Source '{source_id}' answered HTTP 410: {response.text[:120]} -> source skipped")
    return SourceResult(source_id, status='failed', parameter=parameter)
  if response.status_code in (401, 403):
    if source_id == 'artificial-analysis' and response.status_code == 403:
      context.warn("Source 'artificial-analysis' skipped: plan_excludes_endpoint (HTTP 403)")
      return SourceResult(source_id, status='skipped_plan', parameter=parameter)
    if source_id == 'huggingface':
      if key_state is not None and key_state.present:
        retry = request_with_retries(context.transport, url, {}, context.sleep_function)
        if not isinstance(retry, SourceFailure) and retry.status_code == 200:
          key_state.disabled_reason = f'http_{response.status_code}'
          context.warn(f"Key {key_state.name} disabled for this run (HTTP {response.status_code}); keyless retry succeeded")
          response = retry
        else:
          context.warn(f"Repository '{parameter}' is gated (HTTP {response.status_code}) -> footprint null")
          return SourceResult(source_id, status='failed', parameter=parameter)
      else:
        context.warn(f"Repository '{parameter}' is gated (HTTP {response.status_code}) -> footprint null")
        return SourceResult(source_id, status='failed', parameter=parameter)
    else:
      if key_state is not None and key_state.present:
        key_state.disabled_reason = f'http_{response.status_code}'
        context.warn(f"Key {key_state.name} disabled for this run (HTTP {response.status_code})")
      context.warn(f"Source '{source_id}' answered HTTP {response.status_code} -> source skipped")
      return SourceResult(source_id, status='skipped_no_key', parameter=parameter)
  if response.status_code >= 400:
    context.warn(f"Source '{source_id}' answered HTTP {response.status_code}")
    return fallback_or_fail(context, source_id, parameter)
  try:
    parsed = parse_body(source_id, response.body)
  except ParseError as error:
    context.warn(f'Body does not parse ({error}) -> no Snapshot saved')
    return fallback_or_fail(context, source_id, parameter)
  meta = {
    'source_id': source_id, 'url': url, 'fetched_at': context.fetched_at(),
    'http_status': response.status_code, 'bytes': len(response.body),
    'request_params': {'parameter': parameter} if parameter else {},
    'record_count': count_records(source_id, parsed)
  }
  if source_id == 'openrouter' and isinstance(parsed, dict) and parsed.get('total_count') is not None:
    meta['total_count'] = parsed['total_count']
  if reset:
    meta['rate_limit_reset'] = reset
  if remaining is not None:
    meta['rate_limit_remaining'] = remaining
  body_path = context.cache.write_snapshot(source_id, parameter, response.body, meta)
  if body_path is not None:
    meta['snapshot'] = body_path.name
    log_info(f"  Downloaded {len(response.body):,} bytes, {count_label(meta['record_count'], 'entry', 'entries')}. Snapshot {body_path.name}")
  truncated = False
  if meta.get('total_count') and meta['record_count'] < meta['total_count']:
    context.warn(f"possible truncated response: {meta['record_count']} of {meta['total_count']} records")
    truncated = True
  if previous is not None and previous.meta.get('record_count'):
    previous_count = previous.meta['record_count']
    if previous_count > 0 and meta['record_count'] < previous_count * 0.5:
      context.warn(f"possible truncated response: {meta['record_count']} records against {previous_count} in the last Snapshot")
      truncated = True
  if truncated:
    context.partial_reasons.append(f'{source_id}: possible truncated response')
  context.cache.apply_retention(source_id, parameter, skip_delete=truncated)
  return SourceResult(source_id, records=parsed, status='fresh', meta=meta, parameter=parameter)

def fallback_or_fail(context, source_id, parameter=None):
  """Use an older Snapshot as STALE, else report a failure."""
  snapshot = context.cache.find_newest(source_id, parameter)
  if snapshot is None:
    return SourceResult(source_id, status='failed', parameter=parameter)
  try:
    parsed = parse_body(source_id, snapshot.body)
  except ParseError as error:
    context.warn(f"Snapshot {snapshot.path.name} does not parse ({error})")
    return SourceResult(source_id, status='failed', parameter=parameter)
  context.warn(f"Using Snapshot {snapshot.path.name} (STALE, {count_label(snapshot.age_days, 'day')})")
  return SourceResult(source_id, records=parsed, status='stale', stale_days=snapshot.age_days, meta=snapshot.meta, parameter=parameter)

def resolve_bulk_chain(context, requested_sources, total=None):
  """Resolve the requested bulk sources; when all fail, the next fallback source replaces them."""
  total = total or len(requested_sources)
  retVal = []
  for index, source_id in enumerate(requested_sources, start=1):
    announce(index, total, source_id)
    retVal.append(resolve_source(context, source_id))
  if any(result.supplied for result in retVal):
    return retVal
  for source_id in BULK_FALLBACK_ORDER:
    if source_id in requested_sources:
      continue
    context.warn(f"No requested bulk source answered -> fallback source '{source_id}'")
    announce(len(retVal) + 1, total + 1, source_id)
    result = resolve_source(context, source_id)
    retVal.append(result)
    if result.supplied:
      return retVal
  return retVal

def resolve_huggingface_author(context, author):
  """The 20 newest weight repositories of one author, as partial records."""
  parameter = f'author-{author}'
  url = f'https://huggingface.co/api/models?author={author}&sort=lastModified&limit=20'
  previous = context.cache.find_newest('huggingface', parameter)
  if context.offline:
    if previous is None:
      context.warn(f"Author '{author}' has no Snapshot and --offline forbids requests")
      return SourceResult('huggingface', status='failed', parameter=parameter)
    repositories = parse_huggingface_list(previous.body)
    log_info(f'  Snapshot {previous.path.name} used (offline, {"STALE, " if previous.is_stale else ""}{count_label(previous.age_days, "day")}).')
    return SourceResult('huggingface', records=repositories, status='stale' if previous.is_stale else 'same_day', stale_days=previous.age_days, meta=previous.meta, parameter=parameter)
  if not context.refresh:
    same_day = context.cache.find_same_day('huggingface', parameter)
    if same_day is not None:
      log_info(f"  Same-day Snapshot used, {count_label(same_day.meta.get('record_count', 0), 'entry', 'entries')}, 0 requests.")
      return SourceResult('huggingface', records=parse_huggingface_list(same_day.body), status='same_day', meta=same_day.meta, parameter=parameter)
  response = request_with_retries(context.transport, url, build_headers('huggingface', context), context.sleep_function)
  if isinstance(response, SourceFailure):
    context.warn(f"Author '{author}' failed: {response}")
    return SourceResult('huggingface', status='failed', parameter=parameter)
  if response.status_code >= 400:
    context.warn(f"Author '{author}' answered HTTP {response.status_code}")
    return SourceResult('huggingface', status='failed', parameter=parameter)
  try:
    repositories = parse_huggingface_list(response.body)
  except ParseError as error:
    context.warn(f'Body does not parse ({error}) -> no Snapshot saved')
    return SourceResult('huggingface', status='failed', parameter=parameter)
  meta = {
    'source_id': 'huggingface', 'url': url, 'fetched_at': context.fetched_at(),
    'http_status': response.status_code, 'bytes': len(response.body),
    'request_params': {'parameter': parameter}, 'record_count': len(repositories)
  }
  body_path = context.cache.write_snapshot('huggingface', parameter, response.body, meta)
  if body_path is not None:
    meta['snapshot'] = body_path.name
    log_info(f"  Downloaded {len(response.body):,} bytes, {count_label(len(repositories), 'repository', 'repositories')}. Snapshot {body_path.name}")
  context.cache.apply_retention('huggingface', parameter)
  return SourceResult('huggingface', records=repositories, status='fresh', meta=meta, parameter=parameter)

def normalize_id(raw_id, strip_date_stamp=False, keep_variant=False):
  """Normalized ID for matching: lowercase, author removed, variant and separators folded."""
  if not raw_id:
    return ''
  text = str(raw_id).strip().lower()
  if '/' in text:
    text = text.split('/', 1)[1]
  if not keep_variant and ':' in text:
    text = text.split(':', 1)[0]
  for character in ('.', '_'):
    text = text.replace(character, '-')
  if strip_date_stamp:
    text = re.sub(r'-(\d{8}|\d{4}-\d{2}-\d{2})$', '', text)
  return text

def normalize_name(raw_name):
  """Normalized name for match pass 3: vendor prefix removed, separators folded."""
  if not raw_name:
    return ''
  text = str(raw_name)
  marker = text.find(': ')
  if marker >= 0:
    text = text[marker + 2:]
  text = text.lower()
  for character in (' ', '.', '_'):
    text = text.replace(character, '-')
  while '--' in text:
    text = text.replace('--', '-')
  return text.strip('-')

def is_rolling_alias(raw_id, raw_name, models_dev_key=None):
  """True when an ID or name carries a moving `latest` token or a models.dev ~ key."""
  if models_dev_key and str(models_dev_key).startswith('~'):
    return True
  for candidate in (raw_id, raw_name, models_dev_key):
    if not candidate:
      continue
    text = str(candidate).lower()
    for separator in (' ', '-', '/', ':'):
      text = text.replace(separator, ' ')
    if 'latest' in text.split():
      return True
  return False

def to_number(value, warnings, source_id):
  """Numeric value or None; a non-numeric string adds one warning."""
  if value is None or isinstance(value, bool):
    return None
  if isinstance(value, (int, float)):
    return value
  text = str(value).strip()
  if text == '':
    return None
  try:
    number = float(text)
  except ValueError:
    warnings.append(f"Non-numeric value '{text}' from '{source_id}' -> null")
    return None
  if number != number:
    return None
  if number.is_integer() and abs(number) < 1e15:
    return int(number)
  return number

def per_token_to_per_million(value):
  """USD per token (decimal string or number) to USD per 1M tokens; -1 and empty give None."""
  if value is None:
    return None
  text = str(value).strip()
  if text in ('', '-1'):
    return None
  try:
    number = Decimal(text)
  except InvalidOperation:
    return None
  if number < 0:
    return None
  return float(number * 1000000)

def unix_to_date(value):
  if value is None:
    return None
  try:
    return datetime.fromtimestamp(int(value), tz=timezone.utc).date().isoformat()
  except (TypeError, ValueError, OSError):
    return None

def benchmark_value(source_id, benchmark, value, as_of, version=None, ci_low=None, ci_high=None, variant=None, attribution=None):
  return {
    'source_id': source_id, 'benchmark': benchmark, 'value': value, 'ci_low': ci_low, 'ci_high': ci_high,
    'variant': variant, 'version': version, 'as_of': as_of,
    'attribution': attribution or SOURCES[source_id]['attribution']
  }

def openrouter_benchmarks(entry, fetched_at):
  retVal = []
  benchmarks = entry.get('benchmarks') or {}
  aa = benchmarks.get('artificial_analysis') or {}
  for field_name, benchmark_name in AA_BENCHMARK_FIELDS.items():
    value = to_number(aa.get(field_name), [], 'openrouter')
    if value is None:
      continue
    retVal.append(benchmark_value('openrouter', benchmark_name, value, fetched_at, attribution=SOURCES['artificial-analysis']['attribution']))
  design = benchmarks.get('design_arena') or []
  if isinstance(design, dict):
    design = [design]
  for row in design:
    if not isinstance(row, dict):
      continue
    arena = row.get('arena') or row.get('field') or 'score'
    value = to_number(row.get('elo') if 'elo' in row else row.get('value'), [], 'openrouter')
    if value is None:
      continue
    retVal.append(benchmark_value('openrouter', f'design_arena_{arena}', value, fetched_at, variant=row.get('category'), attribution='Design Arena via OpenRouter'))
  return retVal

def normalize_openrouter(records, fetched_at):
  retVal = []
  for entry in records:
    raw_id = str(entry.get('id') or '')
    if not raw_id:
      continue
    pricing = entry.get('pricing') or {}
    architecture = entry.get('architecture') or {}
    top_provider = entry.get('top_provider') or {}
    supported = entry.get('supported_parameters') or []
    retVal.append({
      'record_id': raw_id, 'name': entry.get('name'), 'author': raw_id.split('/')[0] if '/' in raw_id else None,
      'description': entry.get('description'), 'source_ids': {'openrouter': raw_id},
      'context_window': entry.get('context_length'), 'max_output': top_provider.get('max_completion_tokens'),
      'input_modalities': architecture.get('input_modalities'), 'output_modalities': architecture.get('output_modalities'),
      'supports_tools': 'tools' in supported, 'supports_reasoning': 'reasoning' in supported,
      'is_open_weight': entry.get('is_open_weight'), 'hugging_face_id': entry.get('hugging_face_id'),
      'catalog_added': unix_to_date(entry.get('created')), 'expiration_date': entry.get('expiration_date'),
      'price_input_per_1m': per_token_to_per_million(pricing.get('prompt')),
      'price_cached_per_1m': per_token_to_per_million(pricing.get('input_cache_read')),
      'price_output_per_1m': per_token_to_per_million(pricing.get('completion')),
      'benchmarks': openrouter_benchmarks(entry, fetched_at),
      'is_alias': is_rolling_alias(raw_id, entry.get('name')),
      'variant_group': normalize_id(raw_id), '_variant_key': normalize_id(raw_id, keep_variant=True),
      '_source': 'openrouter'
    })
  return retVal

def dedupe_models_dev(partials):
  """Collapse reseller copies that share one canonical_model_id; keep the first-party entry."""
  groups = {}
  order = []
  for partial in partials:
    key = partial.get('canonical_model_id') or partial['record_id']
    if key not in groups:
      groups[key] = []
      order.append(key)
    groups[key].append(partial)
  retVal = []
  for key in order:
    group = groups[key]
    if len(group) == 1:
      retVal.append(group[0])
      continue
    author = key.split('/')[0].lower() if '/' in key else ''
    chosen = None
    for partial in group:
      if (partial.get('_provider_key') or '').lower() == author:
        chosen = partial
        break
    retVal.append(chosen or group[0])
  return retVal

def normalize_models_dev(provider_map, fetched_at):
  retVal = []
  for provider_key, provider in provider_map.items():
    if not isinstance(provider, dict):
      continue
    models = provider.get('models') or {}
    for model_key, entry in models.items():
      if not isinstance(entry, dict):
        continue
      canonical = entry.get('canonical_model_id') or f'{provider_key}/{model_key}'
      limit = entry.get('limit') or {}
      modalities = entry.get('modalities') or {}
      cost = entry.get('cost') or {}
      retVal.append({
        'record_id': canonical, 'name': entry.get('name'), 'author': provider_key,
        'source_ids': {'models-dev': f'{provider_key}/{model_key}'}, 'canonical_model_id': canonical,
        'context_window': limit.get('context'), 'max_output': limit.get('output'),
        'input_modalities': modalities.get('input'), 'output_modalities': modalities.get('output'),
        'supports_tools': entry.get('tool_call'), 'supports_reasoning': entry.get('reasoning'),
        'is_open_weight': entry.get('open_weights'), 'release_date': entry.get('release_date'),
        'price_input_per_1m': to_number(cost.get('input'), [], 'models-dev'),
        'price_cached_per_1m': to_number(cost.get('cache_read'), [], 'models-dev'),
        'price_output_per_1m': to_number(cost.get('output'), [], 'models-dev'),
        'benchmarks': [], 'is_alias': is_rolling_alias(model_key, entry.get('name'), models_dev_key=model_key),
        'variant_group': normalize_id(canonical), '_variant_key': normalize_id(canonical, keep_variant=True),
        '_source': 'models-dev', '_provider_key': provider_key
      })
  return dedupe_models_dev(retVal)

def normalize_litellm(price_map, fetched_at):
  retVal = []
  for key, entry in price_map.items():
    if not isinstance(entry, dict):
      continue
    mode = entry.get('mode')
    if mode is not None and mode not in LITELLM_MODES:
      continue
    retVal.append({
      'record_id': key, 'name': None, 'author': entry.get('litellm_provider') or (key.split('/')[0] if '/' in key else None),
      'source_ids': {'litellm': key},
      'context_window': entry.get('max_input_tokens'), 'max_output': entry.get('max_output_tokens'),
      'input_modalities': entry.get('supported_modalities'), 'output_modalities': entry.get('supported_output_modalities'),
      'supports_tools': entry.get('supports_function_calling'), 'supports_reasoning': entry.get('supports_reasoning'),
      'supports_prompt_caching': entry.get('supports_prompt_caching'),
      'deprecation_date': entry.get('deprecation_date'), 'successor_model': entry.get('successor_model'),
      'price_input_per_1m': per_token_to_per_million(entry.get('input_cost_per_token')),
      'price_cached_per_1m': per_token_to_per_million(entry.get('cache_read_input_token_cost')),
      'price_output_per_1m': per_token_to_per_million(entry.get('output_cost_per_token')),
      'benchmarks': [], 'is_alias': is_rolling_alias(key, None),
      'variant_group': normalize_id(key), '_variant_key': normalize_id(key, keep_variant=True),
      '_source': 'litellm'
    })
  return retVal

def normalize_epoch(csv_text, fetched_at):
  """Epoch ECI CSV by header name; a missing Model or eci column raises ParseError."""
  reader = csv.DictReader(io.StringIO(csv_text.lstrip('\ufeff')))
  fieldnames = [str(name).strip() for name in (reader.fieldnames or [])]
  if 'Model' not in fieldnames or 'eci' not in fieldnames:
    raise ParseError(f'Epoch CSV lacks required columns (found: {fieldnames})')
  retVal = []
  for row in reader:
    cleaned = {}
    for key, value in row.items():
      cleaned[str(key or '').strip()] = str(value or '').strip()
    model = cleaned.get('Model')
    if not model:
      continue
    value = to_number(cleaned.get('eci'), [], 'epoch-eci')
    if value is None:
      continue
    benchmarks = [benchmark_value(
      'epoch-eci', 'epoch_eci', value, cleaned.get('date') or fetched_at,
      ci_low=to_number(cleaned.get('eci_ci_low'), [], 'epoch-eci'),
      ci_high=to_number(cleaned.get('eci_ci_high'), [], 'epoch-eci')
    )]
    versions = [item.strip() for item in (cleaned.get('model_versions') or '').split(',') if item.strip()]
    retVal.append({
      'record_id': model, 'name': cleaned.get('Display name') or model, 'author': cleaned.get('Organization'),
      'source_ids': {'epoch-eci': model}, 'benchmarks': benchmarks, 'epoch_date': cleaned.get('date'),
      'epoch_versions': versions, 'is_alias': is_rolling_alias(model, cleaned.get('Display name')),
      'variant_group': normalize_id(model), '_variant_key': normalize_id(model, keep_variant=True),
      '_source': 'epoch-eci'
    })
  return retVal

def normalize_huggingface(repo_info, fetched_at):
  """Footprint of one published checkpoint: parameter count, dtypes, weight bytes."""
  safetensors = repo_info.get('safetensors') or {}
  parameters = safetensors.get('parameters') or {}
  parameter_count = to_number(safetensors.get('total'), [], 'huggingface')
  if parameter_count is None:
    parameter_count = to_number((repo_info.get('gguf') or {}).get('total'), [], 'huggingface')
  weight_bytes = None
  if parameters:
    total_bytes = 0
    known = True
    for dtype, count in parameters.items():
      width = DTYPE_WIDTHS.get(str(dtype).upper())
      number = to_number(count, [], 'huggingface')
      if width is None or number is None:
        known = False
        break
      total_bytes += number * width
    if known:
      weight_bytes = int(total_bytes)
  return {
    'parameter_count': int(parameter_count) if parameter_count is not None else None,
    'parameters_by_dtype': parameters or None, 'weight_bytes': weight_bytes
  }

def normalize_huggingface_list(repositories, fetched_at):
  """The author repository list: one partial record per repository, no footprint yet."""
  retVal = []
  for repository in repositories:
    if not isinstance(repository, dict):
      continue
    repo_id = repository.get('id') or repository.get('modelId')
    if not repo_id:
      continue
    last_modified = str(repository.get('lastModified') or '')
    retVal.append({
      'record_id': repo_id, 'name': repo_id, 'author': repo_id.split('/')[0] if '/' in repo_id else None,
      'source_ids': {'huggingface': repo_id}, 'hugging_face_id': repo_id,
      'catalog_added': last_modified[:10] if len(last_modified) >= 10 else None,
      'benchmarks': [], 'is_alias': is_rolling_alias(repo_id, None),
      'variant_group': normalize_id(repo_id), '_variant_key': normalize_id(repo_id, keep_variant=True),
      '_source': 'huggingface'
    })
  return retVal

def normalize_openocr(engines, fetched_at):
  retVal = []
  if not isinstance(engines, list):
    return retVal
  for engine in engines:
    if not isinstance(engine, dict):
      continue
    canonical = engine.get('canonical_model_id')
    if not canonical:
      continue
    scores = engine.get('benchmark') if isinstance(engine.get('benchmark'), dict) else engine
    measured_at = scores.get('measured_at') or engine.get('measured_at') or fetched_at
    benchmarks = []
    for field_name, benchmark_name in (('hard_score', 'openocr_hard'), ('easy_score', 'openocr_easy')):
      value = to_number(scores.get(field_name), [], 'openocr')
      if value is None:
        continue
      benchmarks.append(benchmark_value('openocr', benchmark_name, value, measured_at))
    retVal.append({
      'record_id': canonical, 'canonical_model_id': canonical, 'source_ids': {'openocr': canonical},
      'benchmarks': benchmarks, 'is_alias': False, 'variant_group': normalize_id(canonical),
      '_variant_key': normalize_id(canonical, keep_variant=True), '_source': 'openocr'
    })
  return retVal

def normalize_benchmark_sources(source_id, body, fetched_at):
  """openrouter-benchmarks, artificial-analysis, and openrouter-site into BenchmarkValues."""
  retVal = []
  if source_id == 'openrouter-benchmarks':
    meta = body.get('meta') or {}
    as_of = meta.get('as_of') or fetched_at
    version = meta.get('version')
    attribution = meta.get('citation') or SOURCES[source_id]['attribution']
    rows = body.get('data')
    if not isinstance(rows, list):
      return retVal
    for row in rows:
      model = row.get('model') or row.get('model_id')
      benchmark = row.get('benchmark')
      value = to_number(row.get('score'), [], source_id)
      if not model or not benchmark or value is None:
        continue
      benchmark_name = AA_BENCHMARK_FIELDS.get(benchmark, benchmark)
      retVal.append({
        'record_id': model, 'source_ids': {source_id: model}, 'benchmarks': [
          benchmark_value(source_id, benchmark_name, value, as_of, version=version, attribution=attribution)
        ], 'is_alias': False, 'variant_group': normalize_id(model),
        '_variant_key': normalize_id(model, keep_variant=True), '_source': source_id
      })
    return retVal
  if source_id == 'artificial-analysis':
    meta = body.get('meta') or {}
    as_of = meta.get('as_of') or fetched_at
    version = meta.get('version')
    rows = body.get('data') or body.get('models') or body.get('results') or []
    if not isinstance(rows, list):
      return retVal
    for row in rows:
      model = row.get('id') or row.get('slug') or row.get('model')
      if not model:
        continue
      benchmarks = []
      evaluations = row.get('evaluations') or row.get('benchmarks') or {}
      for key, raw_value in evaluations.items():
        field_name = str(key).replace('artificial_analysis_', '')
        benchmark_name = AA_BENCHMARK_FIELDS.get(field_name)
        if benchmark_name is None:
          continue
        value = to_number(raw_value, [], source_id)
        if value is None:
          continue
        benchmarks.append(benchmark_value(source_id, benchmark_name, value, as_of, version=version))
      if not benchmarks:
        continue
      retVal.append({
        'record_id': model, 'source_ids': {source_id: model}, 'benchmarks': benchmarks, 'is_alias': False,
        'variant_group': normalize_id(model), '_variant_key': normalize_id(model, keep_variant=True), '_source': source_id
      })
    return retVal
  data = body.get('data')
  models = data.get('models') if isinstance(data, dict) else data
  if not isinstance(models, list):
    return retVal
  for row in models:
    model = row.get('slug') or row.get('id')
    if not model:
      continue
    benchmarks = []
    aa = (row.get('benchmarks') or {}).get('artificial_analysis') or {}
    for field_name, payload in aa.items():
      benchmark_name = AA_BENCHMARK_FIELDS.get(field_name)
      if benchmark_name is None:
        continue
      variant = None
      raw_value = payload
      if isinstance(payload, dict):
        variant = 'high' if 'high' in payload else None
        raw_value = payload.get('high') if 'high' in payload else payload.get('value')
      value = to_number(raw_value, [], source_id)
      if value is None:
        continue
      benchmarks.append(benchmark_value(source_id, benchmark_name, value, fetched_at, variant=variant))
    if not benchmarks:
      continue
    retVal.append({
      'record_id': model, 'source_ids': {source_id: model}, 'benchmarks': benchmarks, 'is_alias': False,
      'variant_group': normalize_id(model), '_variant_key': normalize_id(model, keep_variant=True), '_source': source_id
    })
  return retVal

def normalize_source(source_id, records, fetched_at):
  if source_id == 'openrouter':
    entries = records.get('data') if isinstance(records, dict) else records
    return normalize_openrouter(entries or [], fetched_at)
  if source_id == 'models-dev':
    return normalize_models_dev(records, fetched_at)
  if source_id == 'litellm':
    return normalize_litellm(records, fetched_at)
  if source_id == 'epoch-eci':
    return normalize_epoch(records, fetched_at)
  if source_id == 'openocr':
    engines = records if isinstance(records, list) else (records.get('engines') or records.get('data') or [])
    return normalize_openocr(engines, fetched_at)
  if source_id == 'huggingface':
    if isinstance(records, list):
      return normalize_huggingface_list(records, fetched_at)
    return []
  return normalize_benchmark_sources(source_id, records, fetched_at)

def are_authors_compatible(cluster, partial, openrouter_authors):
  """Two partials join when authors match, one is missing, or one is a lab slug alias."""
  partial_author = (partial.get('author') or '').lower()
  if not partial_author:
    return True
  for member in cluster:
    member_author = (member.get('author') or '').lower()
    if not member_author:
      return True
    if member_author == partial_author:
      return True
    if partial_author not in openrouter_authors or member_author not in openrouter_authors:
      return True
  return False

def precedence_index(partial):
  source_id = partial['_source']
  if source_id in PRECEDENCE:
    return PRECEDENCE.index(source_id)
  return len(PRECEDENCE)

def merge_cluster(cluster):
  """Merge partial records of one model into one ModelRecord with provenance and conflicts."""
  ordered = sorted(cluster, key=precedence_index)
  values = {}
  for field in MERGE_FIELDS:
    values[field] = None
  field_sources = {}
  conflicts = []
  source_ids = {}
  benchmarks = []
  benchmark_keys = set()
  fetched_at = {}
  record_id = None
  variant_group = None
  is_alias = False
  for partial in ordered:
    source_id = partial['_source']
    if record_id is None and partial.get('record_id'):
      record_id = partial['record_id']
    if variant_group is None and partial.get('variant_group'):
      variant_group = partial['variant_group']
    if partial.get('is_alias'):
      is_alias = True
    for field in MERGE_FIELDS:
      value = partial.get(field)
      if value is None:
        continue
      if values[field] is None:
        values[field] = value
        field_sources[field] = source_id
      elif values[field] != value and field_sources.get(field) != source_id:
        existing = None
        for conflict in conflicts:
          if conflict['field'] == field:
            existing = conflict
            break
        if existing is None:
          existing = {'field': field, 'values': {field_sources.get(field): values[field]}}
          conflicts.append(existing)
        existing['values'][source_id] = value
    for source_key, value in (partial.get('source_ids') or {}).items():
      if source_key not in source_ids:
        source_ids[source_key] = value
        continue
      existing_value = source_ids[source_key]
      if existing_value == value:
        continue
      if isinstance(existing_value, list):
        if value not in existing_value:
          existing_value.append(value)
      else:
        source_ids[source_key] = [existing_value, value]
    for value in partial.get('benchmarks') or []:
      key = f"{value['benchmark']}|{value['source_id']}|{value['version'] or ''}|{value['variant'] or ''}"
      if key in benchmark_keys:
        continue
      benchmark_keys.add(key)
      benchmarks.append(value)
    fetched_at[source_id] = partial.get('_fetched_at')
  first_seen = None
  for candidate in (values.get('catalog_added'), values.get('release_date'), values.get('epoch_date')):
    if candidate and (first_seen is None or candidate < first_seen):
      first_seen = candidate
  record = {}
  for field in OUTPUT_FIELDS:
    record[field] = None
  record['record_id'] = record_id
  for field in MERGE_FIELDS:
    if field == 'epoch_date':
      continue
    record[field] = values[field]
  record['source_ids'] = source_ids
  record['is_alias'] = is_alias
  has_price = any(values.get(field) is not None for field in ('price_input_per_1m', 'price_cached_per_1m', 'price_output_per_1m'))
  record['price_basis'] = 'hosted_reference' if has_price else None
  record['benchmarks'] = benchmarks
  field_sources.pop('epoch_date', None)
  record['field_sources'] = field_sources
  record['conflicts'] = conflicts
  record['fetched_at'] = fetched_at
  record['registry_model_id'] = None
  record['local_registry_id'] = None
  record['registry_match_problem'] = None
  record['variant_group'] = variant_group
  record['first_seen'] = first_seen
  return record

def merge_records(partials_by_source):
  """Join partial records by normalized ID, then by author compatibility."""
  groups = {}
  order = []
  for source_id in partials_by_source:
    for partial in partials_by_source[source_id]:
      key = partial.get('_variant_key') or normalize_id(partial.get('record_id') or '')
      if key not in groups:
        groups[key] = []
        order.append(key)
      groups[key].append(partial)
  openrouter_authors = set()
  for partial in partials_by_source.get('openrouter') or []:
    author = (partial.get('author') or '').lower()
    if author:
      openrouter_authors.add(author)
  retVal = []
  for key in order:
    clusters = []
    for partial in groups[key]:
      placed = False
      for cluster in clusters:
        if are_authors_compatible(cluster, partial, openrouter_authors):
          cluster.append(partial)
          placed = True
          break
      if not placed:
        clusters.append([partial])
    for cluster in clusters:
      retVal.append(merge_cluster(cluster))
  return retVal

def build_records(context, source_results):
  partials_by_source = {}
  for result in source_results:
    if not result.supplied:
      continue
    try:
      partials = normalize_source(result.source_id, result.records, context.fetched_at())
    except ParseError as error:
      context.warn(f"Source '{result.source_id}' could not be normalized ({error})")
      continue
    for partial in partials:
      partial['_fetched_at'] = (result.meta or {}).get('fetched_at') or context.fetched_at()
    partials_by_source[result.source_id] = partials
  return merge_records(partials_by_source)

class RegistryIndex:
  """Read-only lookup over model-registry.json and the optional local registry."""

  def __init__(self):
    self.models = []
    self.providers = set()
    self.updated = None
    self.prefixes = []
    self.by_id = {}
    self.by_id_no_date = {}
    self.by_name = {}
    self.local_models = []
    self.local_by_id = {}
    self.local_by_id_no_date = {}
    self.local_by_name = {}

def build_registry_index(registry_body, local_body=None):
  index = RegistryIndex()
  index.updated = registry_body.get('_updated')
  for row in registry_body.get('models') or []:
    model_id = row.get('model_id')
    if not model_id:
      continue
    index.models.append(row)
    provider = row.get('provider')
    if provider:
      index.providers.add(str(provider).lower())
    index.by_id.setdefault(normalize_id(model_id), []).append(model_id)
    index.by_id_no_date.setdefault(normalize_id(model_id, strip_date_stamp=True), []).append(model_id)
    name = row.get('name')
    if name:
      index.by_name.setdefault(normalize_name(name), []).append(model_id)
  for row in registry_body.get('model_id_startswith') or []:
    prefix = row.get('prefix')
    if prefix:
      index.prefixes.append(prefix)
  if local_body:
    index.local_models = local_body.get('models') or []
    for row in index.local_models:
      model_id = row.get('model_id')
      if not model_id:
        continue
      index.local_by_id.setdefault(normalize_id(model_id), []).append(model_id)
      index.local_by_id_no_date.setdefault(normalize_id(model_id, strip_date_stamp=True), []).append(model_id)
      name = row.get('name')
      if name:
        index.local_by_name.setdefault(normalize_name(name), []).append(model_id)
  return index

def load_registry_index(skill_folder, warn_function):
  path = Path(skill_folder) / 'model-registry.json'
  if not path.exists():
    warn_function(f"model-registry.json not found in '{skill_folder}' -> registry fields stay null")
    return None
  try:
    body = json.loads(path.read_text(encoding='utf-8'))
  except (OSError, ValueError) as error:
    warn_function(f'model-registry.json unreadable ({error}) -> registry fields stay null')
    return None
  local_body = None
  local_path = Path(skill_folder) / 'model-registry-local.json'
  if local_path.exists():
    try:
      local_body = json.loads(local_path.read_text(encoding='utf-8'))
    except (OSError, ValueError):
      local_body = None
  return build_registry_index(body, local_body)

def find_match(record_id, name, by_id, by_id_no_date, by_name):
  """Three match passes; several hits in one pass count as ambiguous."""
  passes = [
    by_id.get(normalize_id(record_id), []),
    by_id_no_date.get(normalize_id(record_id, strip_date_stamp=True), []),
    by_name.get(normalize_name(name), []) if name else []
  ]
  for hits in passes:
    unique = sorted(set(hits))
    if len(unique) == 1:
      return unique[0], None
    if len(unique) > 1:
      return None, 'ambiguous'
  return None, None

def match_registry(records, registry_index):
  """Fill registry_model_id and local_registry_id; never match a prefix row."""
  if registry_index is None:
    return records
  for record in records:
    record_id = record.get('record_id') or ''
    name = record.get('name')
    registry_id, problem = find_match(record_id, name, registry_index.by_id, registry_index.by_id_no_date, registry_index.by_name)
    record['registry_model_id'] = registry_id
    record['registry_match_problem'] = problem
    local_id, local_problem = find_match(record_id, name, registry_index.local_by_id, registry_index.local_by_id_no_date, registry_index.local_by_name)
    record['local_registry_id'] = local_id
    if local_problem and not problem:
      record['registry_match_problem'] = local_problem
  return records

class Context:
  """Everything one run needs: keys, cache, transport, warnings, source outcomes."""

  def __init__(self, args, run_datetime, transport):
    self.args = args
    self.run_datetime = run_datetime
    self.transport = transport or HttpTransport()
    self.warnings = []
    self.partial_reasons = []
    self.keys = {}
    self.key_states = {}
    self.sleep_function = time.sleep
    self.source_results = {}
    self.attribution = []
    self.offline = bool(getattr(args, 'offline', False))
    self.refresh = bool(getattr(args, 'refresh', False))
    self.undocumented = bool(getattr(args, 'undocumented', False))
    cache_folder = getattr(args, 'cache_folder', None)
    self.cache = SnapshotCache(Path(cache_folder) if cache_folder else DEFAULT_CACHE_FOLDER, run_datetime.date(), self.warn)

  def warn(self, text):
    self.warnings.append(text)
    log_warning(text)

  def fetched_at(self):
    return self.run_datetime.isoformat()

  def record(self, result):
    """Track a source outcome for the RESULT line; parameterized lookups stay out."""
    if result.parameter is None:
      self.source_results[result.source_id] = result
    return result

def parse_sources(value):
  if not value:
    return []
  retVal = []
  for item in str(value).split(','):
    source_id = item.strip()
    if not source_id:
      continue
    if source_id not in SOURCES:
      raise UsageError(f"Unknown source '{source_id}'. Known sources: {', '.join(sorted(SOURCES))}")
    retVal.append(source_id)
  return retVal

def resolve_sources_for(context, source_ids):
  bulk = [source_id for source_id in source_ids if source_id in BULK_FALLBACK_ORDER]
  others = [source_id for source_id in source_ids if source_id not in BULK_FALLBACK_ORDER]
  total = len(source_ids)
  results = []
  if bulk:
    results.extend(resolve_bulk_chain(context, bulk, total))
  for offset, source_id in enumerate(others, start=len(bulk) + 1):
    announce(offset, total, source_id)
    results.append(resolve_source(context, source_id))
  for result in results:
    context.record(result)
  return results

def parse_since(value, run_date):
  if value == 'all':
    return None
  try:
    parsed = date.fromisoformat(value)
  except ValueError:
    raise UsageError(f"--since needs YYYY-MM-DD or 'all', got '{value}'")
  if parsed > run_date:
    raise UsageError(f'--since {value} is later than today')
  return value

def benchmark_value_of(record, name):
  for value in record.get('benchmarks') or []:
    if value['benchmark'] == name and value['value'] is not None:
      return value['value']
  return None

def parse_min_benchmark(spec):
  if '=' not in spec:
    raise UsageError(f"--min-benchmark needs NAME=VALUE, got '{spec}'. Valid names: {', '.join(BENCHMARK_NAMES)}")
  name, value = spec.split('=', 1)
  name = name.strip()
  if name not in BENCHMARK_NAMES and not name.startswith('design_arena_') and not name.startswith('openocr_'):
    raise UsageError(f"Unknown benchmark '{name}'. Valid names: {', '.join(BENCHMARK_NAMES)}")
  try:
    number = float(value)
  except ValueError:
    raise UsageError(f"--min-benchmark value must be numeric, got '{value}'")
  return name, number

def needs_openocr(args):
  for spec in args.min_benchmark or []:
    name = spec.split('=', 1)[0].strip()
    if name.startswith('openocr_'):
      return True
  return False

def parse_min_benchmark_specs(specs):
  retVal = []
  for spec in specs or []:
    retVal.append(parse_min_benchmark(spec))
  return retVal

def has_footprint_filter(args):
  return args.min_params is not None or args.max_params is not None or args.max_weight_gb is not None

def record_passes_filters(record, args, benchmark_minimums):
  """Every filter except footprint; footprint filters run after the Hugging Face lookup."""
  if args.query:
    needle = args.query.lower()
    haystack = ' '.join([
      str(record.get('name') or ''), str(record.get('record_id') or ''), str(record.get('description') or '')
    ]).lower()
    if needle not in haystack:
      return False
  if args.min_context is not None:
    if record.get('context_window') is None or record['context_window'] < args.min_context:
      return False
  if args.tools and record.get('supports_tools') is not True:
    return False
  if args.reasoning and record.get('supports_reasoning') is not True:
    return False
  if args.open_weight and record.get('is_open_weight') is not True:
    return False
  if args.max_input_price is not None:
    if record.get('price_input_per_1m') is None or record['price_input_per_1m'] > args.max_input_price:
      return False
  if args.max_output_price is not None:
    if record.get('price_output_per_1m') is None or record['price_output_per_1m'] > args.max_output_price:
      return False
  for modality in args.input_modality or []:
    if modality not in (record.get('input_modalities') or []):
      return False
  for modality in args.output_modality or []:
    if modality not in (record.get('output_modalities') or []):
      return False
  if args.in_registry and not (record.get('registry_model_id') or record.get('local_registry_id')):
    return False
  if args.not_in_registry and (record.get('registry_model_id') or record.get('local_registry_id')):
    return False
  if args.min_eci is not None:
    value = benchmark_value_of(record, 'epoch_eci')
    if value is None or value < args.min_eci:
      return False
  for name, minimum in benchmark_minimums:
    value = benchmark_value_of(record, name)
    if value is None or value < minimum:
      return False
  return True

def record_passes_footprint_filters(record, args):
  if args.min_params is not None:
    if record.get('parameter_count') is None or record['parameter_count'] < args.min_params:
      return False
  if args.max_params is not None:
    if record.get('parameter_count') is None or record['parameter_count'] > args.max_params:
      return False
  if args.max_weight_gb is not None:
    if args.precision_bits:
      if record.get('parameter_count') is None:
        return False
      if record['parameter_count'] * args.precision_bits / 8 > args.max_weight_gb * 1e9:
        return False
    else:
      if record.get('weight_bytes') is None:
        return False
      if record['weight_bytes'] > args.max_weight_gb * 1e9:
        return False
  return True

def sort_records(records, field, descending):
  """Sort by field with null values last in both directions."""
  with_value = []
  without_value = []
  for record in records:
    if record.get(field) is None:
      without_value.append(record)
    else:
      with_value.append(record)
  with_value.sort(key=itemgetter(field), reverse=bool(descending))
  without_value.sort(key=itemgetter('record_id'))
  return with_value + without_value

def edit_distance(left, right):
  if left == right:
    return 0
  if not left:
    return len(right)
  if not right:
    return len(left)
  previous = list(range(len(right) + 1))
  for left_index, left_character in enumerate(left, start=1):
    current = [left_index]
    for right_index, right_character in enumerate(right, start=1):
      cost = 0 if left_character == right_character else 1
      current.append(min(previous[right_index] + 1, current[right_index - 1] + 1, previous[right_index - 1] + cost))
    previous = current
  return previous[-1]

def closest_records(argument, records):
  normalized = normalize_id(argument)
  scored = []
  for record in records:
    scored.append((edit_distance(normalized, normalize_id(record['record_id'])), record['record_id']))
  scored.sort()
  retVal = []
  for distance, record_id in scored[:CLOSEST_MATCH_COUNT]:
    retVal.append(record_id)
  return retVal

def find_model_matches(argument, records):
  """Exact record_id, then registry model_id, then normalized ID."""
  lowered = argument.lower()
  retVal = []
  for record in records:
    if str(record['record_id']).lower() == lowered:
      retVal.append(record)
  if retVal:
    return retVal
  for record in records:
    if record.get('registry_model_id') and str(record['registry_model_id']).lower() == lowered:
      retVal.append(record)
  if retVal:
    return retVal
  normalized = normalize_id(argument)
  for record in records:
    if normalize_id(record['record_id']) == normalized:
      retVal.append(record)
  return retVal

def resolve_model_arguments(arguments, records):
  """All-or-nothing resolution: one unknown or ambiguous argument fails the call."""
  resolved = []
  problems = []
  for argument in arguments:
    matches = find_model_matches(argument, records)
    if len(matches) == 1:
      resolved.append(matches[0])
      continue
    if len(matches) > 1:
      problems.append({'argument': argument, 'reason': 'ambiguous', 'matches': [record['record_id'] for record in matches]})
      continue
    problems.append({'argument': argument, 'reason': 'unknown', 'closest': closest_records(argument, records)})
  return resolved, problems

def report_argument_problems(problems):
  for problem in problems:
    if problem['reason'] == 'ambiguous':
      log_warning(f"Model argument '{problem['argument']}' is ambiguous -> {len(problem['matches'])} matches: {', '.join(problem['matches'])}")
    else:
      closest = ', '.join(problem['closest']) or 'none'
      log_warning(f"Model argument '{problem['argument']}' is unknown -> closest: {closest}")

def apply_footprint(context, records, max_requests):
  """Request Hugging Face footprint for records with a repository, within the cap."""
  requested = 0
  capped = 0
  gated = 0
  total = len(records)
  for record in records:
    hf_id = record.get('hugging_face_id')
    if not hf_id:
      continue
    if requested >= max_requests:
      capped += 1
      continue
    requested += 1
    announce(requested, total, 'huggingface', hf_id)
    result = resolve_source(context, 'huggingface', parameter=hf_id)
    if not result.supplied:
      gated += 1
      continue
    partial = normalize_huggingface(result.records, context.fetched_at())
    for field in ('parameter_count', 'parameters_by_dtype', 'weight_bytes'):
      if partial.get(field) is not None:
        record[field] = partial[field]
        record['field_sources'][field] = 'huggingface'
  if capped:
    log_info(f'  {count_label(capped, "record")} not checked (cap {max_requests}).')
  return {'requested': requested, 'capped': capped, 'gated': gated}

def apply_endpoints(context, record):
  result = resolve_source(context, 'openrouter-endpoints', parameter=record['record_id'])
  if not result.supplied:
    return record
  endpoints = []
  for entry in result.records.get('data') or []:
    endpoints.append({
      'provider': entry.get('provider_name') or entry.get('provider'),
      'context_length': entry.get('context_length'),
      'quantization': entry.get('quantization'),
      'price_input_per_1m': per_token_to_per_million((entry.get('pricing') or {}).get('prompt')),
      'price_output_per_1m': per_token_to_per_million((entry.get('pricing') or {}).get('completion'))
    })
  record['endpoints'] = endpoints
  return record

def apply_category(context, records, category):
  """Intersect the local result with the OpenRouter usage shortlist of one category."""
  result = resolve_source(context, 'openrouter', parameter=f'category-{category}')
  context.record(result)
  if not result.supplied:
    context.warn(f"Category '{category}' could not be read -> filter ignored")
    return records
  allowed = set()
  for entry in result.records.get('data') or []:
    allowed.add(str(entry.get('id') or '').lower())
  return [record for record in records if str(record['record_id']).lower() in allowed]

def candidate_from_record(record):
  return {
    'record_id': record['record_id'], 'name': record.get('name'), 'author': record.get('author'),
    'found_by': sorted((record.get('source_ids') or {}).keys()), 'first_seen': record.get('first_seen'),
    'reason': 'not_in_registry', 'source_ids': record.get('source_ids')
  }

def collect_retirements(records):
  retVal = []
  for record in records:
    registry_id = record.get('registry_model_id')
    if not registry_id:
      continue
    if record.get('expiration_date'):
      retVal.append({
        'registry_model_id': registry_id, 'signal': 'expiration_date', 'date': record['expiration_date'],
        'successor_model': record.get('successor_model'), 'source_id': record['field_sources'].get('expiration_date')
      })
    if record.get('deprecation_date'):
      retVal.append({
        'registry_model_id': registry_id, 'signal': 'deprecation_date', 'date': record['deprecation_date'],
        'successor_model': record.get('successor_model'), 'source_id': record['field_sources'].get('deprecation_date')
      })
  return retVal

def column_sort_key(column):
  return (column['benchmark'], column['source_id'], column['version'] or '')

def build_benchmark_columns(records, selected_benchmarks=None):
  columns = []
  seen = set()
  for record in records:
    for value in record.get('benchmarks') or []:
      if selected_benchmarks and value['benchmark'] not in selected_benchmarks:
        continue
      key = f"{value['benchmark']}|{value['source_id']}|{value['version'] or ''}"
      if key in seen:
        continue
      seen.add(key)
      label = value['benchmark']
      if value['version']:
        label += f" ({value['version']})"
      columns.append({
        'key': key, 'benchmark': value['benchmark'], 'source_id': value['source_id'],
        'version': value['version'], 'label': label
      })
  columns.sort(key=column_sort_key)
  return columns

def hash_files(folder, names):
  retVal = {}
  for name in names:
    path = Path(folder) / name
    if path.exists():
      retVal[name] = hashlib.sha256(path.read_bytes()).hexdigest()
  return retVal

def first_seen_of_candidate(candidate):
  return candidate['first_seen'] or ''

class SubcommandResult:
  """What one subcommand produced: rows, exit code, and optional sections."""

  def __init__(self, results=None, exit_code=0, retirements=None, columns=None, attribution=None):
    self.results = results or []
    self.exit_code = exit_code
    self.retirements = retirements
    self.columns = columns
    self.attribution = attribution or []

def run_new(context, args):
  registry_index = load_registry_index(SKILL_FOLDER, context.warn)
  if registry_index is None:
    context.warn('new needs model-registry.json -> exit 1')
    return SubcommandResult(exit_code=1)
  sources = parse_sources(args.sources) or ['openrouter', 'models-dev', 'epoch-eci']
  if args.retirements and 'litellm' not in sources:
    sources.append('litellm')
  results = resolve_sources_for(context, sources)
  authors = [item.strip() for item in (args.hf_authors or '').split(',') if item.strip()]
  for offset, author in enumerate(authors, start=1):
    announce(len(sources) + offset, len(sources) + len(authors), 'huggingface', f'author-{author}')
    results.append(resolve_huggingface_author(context, author))
  records = build_records(context, results)
  match_registry(records, registry_index)
  scope = set(registry_index.providers)
  for record in records:
    if record.get('registry_model_id') and record.get('author'):
      scope.add(str(record['author']).lower())
  window_start = parse_since(args.since, context.run_datetime.date()) if args.since else registry_index.updated
  candidates = []
  seen_groups = set()
  for record in records:
    if record.get('registry_model_id') or record.get('local_registry_id'):
      continue
    if record.get('is_alias') and not args.include_aliases:
      continue
    if not args.all_providers and str(record.get('author') or '').lower() not in scope:
      continue
    if window_start and record.get('first_seen') and record['first_seen'] < window_start:
      continue
    group = record.get('variant_group') or record['record_id']
    if group in seen_groups:
      continue
    seen_groups.add(group)
    candidates.append(candidate_from_record(record))
  candidates.sort(key=itemgetter('record_id'))
  candidates.sort(key=first_seen_of_candidate, reverse=True)
  retirements = collect_retirements(records) if args.retirements else None
  log_info(f"Candidates: {count_label(len(candidates), 'candidate')} (window {window_start or 'all'}, scope {'all providers' if args.all_providers else 'registry providers'}).")
  return SubcommandResult(results=candidates, exit_code=0, retirements=retirements)

def run_fetch(context, args):
  sources = parse_sources(args.sources) or ['openrouter']
  results = resolve_sources_for(context, sources)
  records = build_records(context, results)
  match_registry(records, load_registry_index(SKILL_FOLDER, context.warn))
  if args.all:
    selected = list(records)
  else:
    if not args.models:
      raise UsageError('fetch needs at least one model or --all')
    selected, problems = resolve_model_arguments(args.models, records)
    if problems:
      report_argument_problems(problems)
      return SubcommandResult(exit_code=1)
  if args.endpoints:
    if len(selected) > 1:
      raise UsageError('--endpoints works in single mode only')
    apply_endpoints(context, selected[0])
  if args.footprint:
    apply_footprint(context, selected, args.max_hf_requests)
  log_info(f'Records: {count_label(len(selected), "record")}.')
  return SubcommandResult(results=selected, exit_code=0)

def run_search(context, args):
  benchmark_minimums = parse_min_benchmark_specs(args.min_benchmark)
  sources = ['openrouter']
  if args.min_eci is not None:
    sources.append('epoch-eci')
  if needs_openocr(args):
    sources.append('openocr')
  results = resolve_sources_for(context, sources)
  records = build_records(context, results)
  match_registry(records, load_registry_index(SKILL_FOLDER, context.warn))
  kept = []
  for record in records:
    if record_passes_filters(record, args, benchmark_minimums):
      kept.append(record)
  if args.category:
    kept = apply_category(context, kept, args.category)
  if has_footprint_filter(args):
    stats = apply_footprint(context, kept, args.max_hf_requests)
    matched = []
    excluded_null = 0
    for record in kept:
      if record_passes_footprint_filters(record, args):
        matched.append(record)
      elif record.get('parameter_count') is None and record.get('weight_bytes') is None:
        excluded_null += 1
    kept = matched
    log_info(f'Footprint filter: {len(kept)} match, {excluded_null} excluded with null footprint, {count_label(stats["capped"], "record")} not checked (cap {args.max_hf_requests}).')
  kept = sort_records(kept, args.sort, args.desc)
  if args.limit:
    kept = kept[:args.limit]
  log_info(f'Search: {count_label(len(kept), "result")}.')
  return SubcommandResult(results=kept, exit_code=0)

def run_compare(context, args):
  if not args.models or len(args.models) > MAX_COMPARE_MODELS:
    raise UsageError(f'compare needs 1 to {MAX_COMPARE_MODELS} models, got {len(args.models)}')
  sources = ['openrouter', 'epoch-eci', 'openocr']
  if args.openrouter_benchmarks:
    sources.append('openrouter-benchmarks')
  if args.artificial_analysis:
    sources.append('artificial-analysis')
  if args.undocumented:
    sources.append('openrouter-site')
  results = resolve_sources_for(context, sources)
  records = build_records(context, results)
  match_registry(records, load_registry_index(SKILL_FOLDER, context.warn))
  selected, problems = resolve_model_arguments(args.models, records)
  if problems:
    report_argument_problems(problems)
    return SubcommandResult(exit_code=1)
  selected_benchmarks = None
  if args.benchmarks:
    selected_benchmarks = [item.strip() for item in args.benchmarks.split(',') if item.strip()]
  columns = build_benchmark_columns(selected, selected_benchmarks)
  column_keys = set()
  for column in columns:
    column_keys.add(column['key'])
  rows = []
  attribution = []
  for record in selected:
    values = {}
    for column in columns:
      values[column['key']] = None
    for value in record.get('benchmarks') or []:
      key = f"{value['benchmark']}|{value['source_id']}|{value['version'] or ''}"
      if key not in column_keys:
        continue
      values[key] = value['value']
      if value['attribution'] not in attribution:
        attribution.append(value['attribution'])
    rows.append({'record_id': record['record_id'], 'name': record.get('name'), 'values': values})
  context.attribution = attribution
  log_info(f'Compare: {count_label(len(rows), "model")}, {count_label(len(columns), "column")}.')
  return SubcommandResult(results=rows, exit_code=0, columns=columns, attribution=attribution)

def format_value(value):
  if value is None:
    return '-'
  if isinstance(value, bool):
    return 'true' if value else 'false'
  if isinstance(value, float):
    return f'{value:g}'
  return str(value)

def render_new(result):
  lines = [f'Candidates ({len(result.results)}):']
  lines.append('  first_seen  record_id  name  found_by')
  for candidate in result.results:
    lines.append(f"  {format_value(candidate['first_seen'])}  {candidate['record_id']}  {format_value(candidate['name'])}  {', '.join(candidate['found_by'])}")
  if result.retirements:
    lines.append('')
    lines.append(f'Retirements ({len(result.retirements)}):')
    for item in result.retirements:
      lines.append(f"  {item['registry_model_id']}  {item['signal']}  {format_value(item['date'])}  successor {format_value(item['successor_model'])}")
  return '\n'.join(lines)

def render_fetch(result):
  lines = []
  for record in result.results:
    lines.append(f"{record['record_id']}  {format_value(record.get('name'))}")
    lines.append(f"  author {format_value(record.get('author'))}  context {format_value(record.get('context_window'))}  max_output {format_value(record.get('max_output'))}")
    lines.append(f"  price_in {format_value(record.get('price_input_per_1m'))}  price_out {format_value(record.get('price_output_per_1m'))}  basis {format_value(record.get('price_basis'))}")
    lines.append(f"  release {format_value(record.get('release_date'))}  catalog {format_value(record.get('catalog_added'))}  params {format_value(record.get('parameter_count'))}")
    lines.append(f"  registry {format_value(record.get('registry_model_id'))}  sources {', '.join((record.get('source_ids') or {}).keys())}")
  return '\n'.join(lines)

def render_search(result):
  lines = [f'Results ({len(result.results)}):']
  lines.append('  record_id  context  price_in  price_out  params  open_weight')
  for record in result.results:
    cells = [
      record['record_id'], format_value(record.get('context_window')),
      format_value(record.get('price_input_per_1m')), format_value(record.get('price_output_per_1m')),
      format_value(record.get('parameter_count')), format_value(record.get('is_open_weight'))
    ]
    lines.append('  ' + '  '.join(cells))
  return '\n'.join(lines)

def render_compare(result):
  columns = result.columns or []
  lines = ['  model  ' + '  '.join(column['label'] for column in columns)]
  for row in result.results:
    cells = []
    for column in columns:
      cells.append(format_value(row['values'].get(column['key'])))
    lines.append(f"  {row['record_id']}  " + '  '.join(cells))
  if result.attribution:
    lines.append('')
    for line in result.attribution:
      lines.append(line)
  return '\n'.join(lines)

def render_text(subcommand, result):
  if subcommand == 'new':
    return render_new(result)
  if subcommand == 'fetch':
    return render_fetch(result)
  if subcommand == 'search':
    return render_search(result)
  return render_compare(result)

def render_csv(subcommand, result):
  buffer = io.StringIO()
  writer = csv.writer(buffer, lineterminator='\n')
  if subcommand == 'compare':
    columns = result.columns or []
    writer.writerow(['record_id'] + [column['key'] for column in columns])
    for row in result.results:
      writer.writerow([row['record_id']] + [format_value(row['values'].get(column['key'])) for column in columns])
    return buffer.getvalue().rstrip('\n')
  writer.writerow(['record_id', 'name', 'author', 'context_window', 'max_output', 'price_input_per_1m', 'price_output_per_1m', 'is_open_weight', 'release_date', 'catalog_added'])
  for record in result.results:
    writer.writerow([
      record.get('record_id'), format_value(record.get('name')), format_value(record.get('author')),
      format_value(record.get('context_window')), format_value(record.get('max_output')),
      format_value(record.get('price_input_per_1m')), format_value(record.get('price_output_per_1m')),
      format_value(record.get('is_open_weight')), format_value(record.get('release_date')), format_value(record.get('catalog_added'))
    ])
  return buffer.getvalue().rstrip('\n')

def build_envelope(context, subcommand, result):
  sources = []
  for source_result in context.source_results.values():
    sources.append({
      'source_id': source_result.source_id,
      'fetched_at': (source_result.meta or {}).get('fetched_at'),
      'stale': source_result.status == 'stale',
      'snapshot': (source_result.meta or {}).get('snapshot')
    })
  payload = {
    'subcommand': subcommand, 'generated_at': context.fetched_at(), 'sources': sources,
    'keys': {name: state.present for name, state in context.key_states.items()},
    'results': result.results, 'warnings': context.warnings, 'attribution': result.attribution
  }
  if result.retirements is not None:
    payload['retirements'] = result.retirements
  if result.columns is not None:
    payload['columns'] = result.columns
  return payload

def write_output(context, subcommand, result, args):
  output_format = args.format or ('json' if subcommand == 'fetch' else 'text')
  payload = build_envelope(context, subcommand, result)
  if args.output_file:
    path = Path(args.output_file)
    if not path.parent.exists():
      raise UsageError(f"Output folder does not exist: '{path.parent}'")
    path.write_text(json.dumps(payload, indent=1, ensure_ascii=False), encoding='utf-8')
  if output_format == 'json':
    print(json.dumps(payload, indent=1, ensure_ascii=False))
  elif output_format == 'csv':
    print(render_csv(subcommand, result))
  else:
    print(render_text(subcommand, result))

def result_line(context, subcommand, exit_code, result_count):
  documented = []
  for result in context.source_results.values():
    if SOURCES[result.source_id]['tier'] != 1:
      documented.append(result)
  ok = 0
  stale = 0
  for result in documented:
    if result.supplied:
      ok += 1
    if result.status == 'stale':
      stale += 1
  if exit_code in (1, 2):
    state = 'FAIL'
  elif context.partial_reasons:
    state = 'PARTIAL'
  elif all(result.status in ('fresh', 'same_day') for result in documented):
    state = 'OK'
  else:
    state = 'PARTIAL'
  return f'RESULT: {state} {subcommand} results={result_count} sources={ok}/{len(documented)} stale={stale}'

def build_parser():
  parser = argparse.ArgumentParser(prog='discover-models.py', description='Model discovery, retrieval, search, and benchmark comparison.')
  subparsers = parser.add_subparsers(dest='subcommand', required=True)

  def add_common(subparser):
    subparser.add_argument('--keys-file', default=None, help='NAME=value file with OPENROUTER_API_KEY, ARTIFICIAL_ANALYSIS_API_KEY, HF_TOKEN')
    subparser.add_argument('--cache-folder', default=None, help='Snapshot folder (default _download_gitignore/llm-discover/)')
    subparser.add_argument('--refresh', action='store_true', help='force new requests for every source of the run')
    subparser.add_argument('--offline', action='store_true', help='use only existing Snapshots, make no request')
    subparser.add_argument('--format', choices=('text', 'json', 'csv'), default=None)
    subparser.add_argument('--output-file', default=None, help='write the JSON form of the result to this path')
    subparser.add_argument('--sources', default=None, help='comma-separated source IDs')

  new_parser = subparsers.add_parser('new', help='list models missing from the registry')
  add_common(new_parser)
  new_parser.add_argument('--hf-authors', default=None, help='comma-separated Hugging Face authors, 20 newest repositories each')
  new_parser.add_argument('--all-providers', action='store_true', help='drop the registry provider scope')
  new_parser.add_argument('--since', default=None, help='YYYY-MM-DD window start, or all')
  new_parser.add_argument('--include-aliases', action='store_true')
  new_parser.add_argument('--retirements', action='store_true', help='add RetirementSignals from OpenRouter and LiteLLM')

  fetch_parser = subparsers.add_parser('fetch', help='download single or bulk model data')
  add_common(fetch_parser)
  fetch_parser.add_argument('models', nargs='*')
  fetch_parser.add_argument('--all', action='store_true')
  fetch_parser.add_argument('--endpoints', action='store_true')
  fetch_parser.add_argument('--footprint', action='store_true')
  fetch_parser.add_argument('--max-hf-requests', type=int, default=DEFAULT_MAX_HF_REQUESTS)

  search_parser = subparsers.add_parser('search', help='search models by purpose, footprint, cost, capability, benchmark, modality')
  add_common(search_parser)
  search_parser.add_argument('--query', default=None)
  search_parser.add_argument('--category', default=None)
  search_parser.add_argument('--min-params', type=float, default=None)
  search_parser.add_argument('--max-params', type=float, default=None)
  search_parser.add_argument('--max-weight-gb', type=float, default=None)
  search_parser.add_argument('--precision-bits', type=float, default=None)
  search_parser.add_argument('--max-input-price', type=float, default=None)
  search_parser.add_argument('--max-output-price', type=float, default=None)
  search_parser.add_argument('--tools', action='store_true')
  search_parser.add_argument('--reasoning', action='store_true')
  search_parser.add_argument('--open-weight', action='store_true')
  search_parser.add_argument('--min-context', type=float, default=None)
  search_parser.add_argument('--min-benchmark', action='append', default=None)
  search_parser.add_argument('--min-eci', type=float, default=None)
  search_parser.add_argument('--input-modality', action='append', default=None)
  search_parser.add_argument('--output-modality', action='append', default=None)
  search_parser.add_argument('--in-registry', action='store_true')
  search_parser.add_argument('--not-in-registry', action='store_true')
  search_parser.add_argument('--sort', default='record_id')
  search_parser.add_argument('--desc', action='store_true')
  search_parser.add_argument('--limit', type=int, default=50)
  search_parser.add_argument('--max-hf-requests', type=int, default=DEFAULT_MAX_HF_REQUESTS)

  compare_parser = subparsers.add_parser('compare', help='compare benchmark data for named models')
  add_common(compare_parser)
  compare_parser.add_argument('models', nargs='*')
  compare_parser.add_argument('--openrouter-benchmarks', action='store_true')
  compare_parser.add_argument('--artificial-analysis', action='store_true')
  compare_parser.add_argument('--undocumented', action='store_true')
  compare_parser.add_argument('--benchmarks', default=None)
  return parser

def main(argv=None, transport=None, now=None):
  configure_console()
  parser = build_parser()
  try:
    args = parser.parse_args(argv)
  except SystemExit as exc:
    return 0 if exc.code == 0 else 1
  if now is None:
    run_datetime = datetime.now().astimezone()
  elif isinstance(now, datetime):
    run_datetime = now if now.tzinfo is not None else now.astimezone()
  else:
    run_datetime = datetime.combine(now, datetime.min.time()).astimezone()
  context = Context(args, run_datetime, transport)
  if context.offline and context.refresh:
    log_warning('--offline together with --refresh is not allowed')
    return 1
  context.keys = load_keys(getattr(args, 'keys_file', None), context.warn)
  KEY_VALUES[:] = list(context.keys.values())
  for name in KEY_NAMES:
    state = KeyState(name)
    state.present = name in context.keys
    context.key_states[name] = state
  log_info('Keys: ' + ', '.join(f'{name} {"present" if state.present else "absent"}' for name, state in context.key_states.items()))
  subcommand = args.subcommand
  try:
    if subcommand == 'new':
      result = run_new(context, args)
    elif subcommand == 'fetch':
      result = run_fetch(context, args)
    elif subcommand == 'search':
      result = run_search(context, args)
    else:
      result = run_compare(context, args)
  except UsageError as error:
    log_warning(str(error))
    log_info(result_line(context, subcommand, 1, 0))
    return 1
  except MissingDependency as error:
    log_warning(str(error))
    log_info(result_line(context, subcommand, 2, 0))
    return 2
  exit_code = result.exit_code
  if exit_code == 0 and not any(source_result.supplied for source_result in context.source_results.values()):
    exit_code = 2
  try:
    write_output(context, subcommand, result, args)
  except UsageError as error:
    log_warning(str(error))
    log_info(result_line(context, subcommand, 1, 0))
    return 1
  log_info(result_line(context, subcommand, exit_code, len(result.results)))
  return exit_code

if __name__ == '__main__':
  sys.exit(main())
