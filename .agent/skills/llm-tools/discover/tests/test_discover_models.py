#!/usr/bin/env python3
"""
test_discover_models.py - Offline test suite for discover-models.py.

Runs without network: a FakeTransport serves trimmed fixtures per source and the
real transport raises inside the suite (LLMDISCOVER-IG-07). The live smoke test
runs only with --live or LLMDISCOVER_LIVE=1.

Usage:
  python test_discover_models.py            # offline suite
  python test_discover_models.py --live     # offline suite plus live smoke test
"""

import contextlib, importlib.util, io, json, os, shutil, sys, tempfile, unittest
from datetime import datetime
from pathlib import Path

os.environ['LLMDISCOVER_TEST'] = '1'

SCRIPT_DIR = Path(__file__).resolve().parent.parent
SCRIPT_PATH = SCRIPT_DIR / 'discover-models.py'
NOW = datetime(2026, 1, 15, 9, 0, 0)
LIVE = '--live' in sys.argv or os.environ.get('LLMDISCOVER_LIVE') == '1'

def load_module(path):
  """Load the hyphenated script as a module."""
  spec = importlib.util.spec_from_file_location('discover_models', path)
  module = importlib.util.module_from_spec(spec)
  spec.loader.exec_module(module)
  return module

discover = load_module(SCRIPT_PATH)

# ---------------------------------------------------------------------------
# Fixtures: trimmed source bodies, generic names
# ---------------------------------------------------------------------------

OPENROUTER_BODY = {
  "data": [
    {
      "id": "vendor/model-x", "name": "Vendor: Model X", "description": "General-purpose model with image input.",
      "context_length": 262144, "created": 1768176000, "expiration_date": None,
      "architecture": {"input_modalities": ["text", "image"], "output_modalities": ["text"]},
      "pricing": {"prompt": "0.0000003", "completion": "0.0000012", "input_cache_read": "0.00000003"},
      "top_provider": {"max_completion_tokens": 65536},
      "supported_parameters": ["tools", "reasoning"],
      "is_open_weight": True, "hugging_face_id": "vendor/Model-X",
      "benchmarks": {
        "artificial_analysis": {"intelligence_index": 41, "coding_index": None, "agentic_index": None, "finance_and_accounting_index": 38},
        "design_arena": [{"arena": "agents", "category": "androidnative", "elo": 1386, "win_rate": 73.6, "rank": 1}]
      }
    },
    {
      "id": "vendor/model-y", "name": "Vendor: Model Y", "description": "Coding model.",
      "context_length": 128000, "created": 1768348800, "expiration_date": None,
      "architecture": {"input_modalities": ["text"], "output_modalities": ["text"]},
      "pricing": {"prompt": "0.000001", "completion": "0.000004", "input_cache_read": "0.0000001"},
      "top_provider": {"max_completion_tokens": 32000},
      "supported_parameters": ["tools"], "is_open_weight": False, "hugging_face_id": None,
      "benchmarks": {"artificial_analysis": {"intelligence_index": 47}}
    },
    {
      "id": "othervendor/model-x", "name": "Other: Model X", "description": "Small model.",
      "context_length": 32000, "created": 1767571200, "expiration_date": None,
      "architecture": {"input_modalities": ["text"], "output_modalities": ["text"]},
      "pricing": {"prompt": "0.0000001", "completion": "0.0000002", "input_cache_read": "0"},
      "top_provider": {"max_completion_tokens": 8000},
      "supported_parameters": [], "is_open_weight": False, "hugging_face_id": None,
      "benchmarks": {}
    },
    {
      "id": "vendor/model-latest", "name": "Vendor: Model Latest", "description": "Rolling alias.",
      "context_length": 128000, "created": 1768348800, "expiration_date": None,
      "architecture": {"input_modalities": ["text"], "output_modalities": ["text"]},
      "pricing": {"prompt": "0.000001", "completion": "0.000004", "input_cache_read": "0"},
      "top_provider": {"max_completion_tokens": 32000},
      "supported_parameters": [], "is_open_weight": False, "hugging_face_id": None,
      "benchmarks": {}
    },
    {
      "id": "vendor/model-old", "name": "Vendor: Model Old", "description": "Retired model.",
      "context_length": 64000, "created": 1748736000, "expiration_date": "2026-02-01",
      "architecture": {"input_modalities": ["text"], "output_modalities": ["text"]},
      "pricing": {"prompt": "-1", "completion": "", "input_cache_read": ""},
      "top_provider": {"max_completion_tokens": 16000},
      "supported_parameters": [], "is_open_weight": False, "hugging_face_id": None,
      "benchmarks": {}
    }
  ]
}

MODELS_DEV_BODY = {
  "openrouter": {
    "id": "openrouter", "name": "OpenRouter",
    "models": {
      "vendor/model-x": {
        "id": "vendor/model-x", "name": "Model X", "canonical_model_id": "vendor/model-x",
        "release_date": "2026-01-10", "limit": {"context": 256000, "output": 64000},
        "modalities": {"input": ["text", "image"], "output": ["text"]},
        "cost": {"input": 0.3, "output": 1.2, "cache_read": 0.03},
        "tool_call": True, "reasoning": True, "open_weights": True
      }
    }
  },
  "vendor": {
    "id": "vendor", "name": "Vendor",
    "models": {
      "model-x": {
        "id": "model-x", "name": "Model X", "canonical_model_id": "vendor/model-x",
        "release_date": "2026-01-10", "limit": {"context": 256000, "output": 64000},
        "modalities": {"input": ["text", "image"], "output": ["text"]},
        "cost": {"input": 0.3, "output": 1.2, "cache_read": 0.03},
        "tool_call": True, "reasoning": True, "open_weights": True
      },
      "model-y": {
        "id": "model-y", "name": "Model Y", "canonical_model_id": "vendor/model-y",
        "release_date": "2026-01-14", "limit": {"context": 128000, "output": 32000},
        "modalities": {"input": ["text"], "output": ["text"]},
        "cost": {"input": 1.0, "output": 4.0, "cache_read": 0.1},
        "tool_call": True, "reasoning": False, "open_weights": False
      }
    }
  },
  "zhipuai": {
    "id": "zhipuai", "name": "Zhipu AI",
    "models": {
      "glm-4.6": {
        "id": "glm-4.6", "name": "GLM 4.6", "canonical_model_id": "zhipuai/glm-4.6",
        "release_date": "2026-01-10", "limit": {"context": 200000, "output": 128000},
        "modalities": {"input": ["text"], "output": ["text"]},
        "cost": {"input": 0.6, "output": 2.2, "cache_read": 0.11},
        "tool_call": True, "reasoning": True, "open_weights": True
      },
      "~glm-latest": {
        "id": "~glm-latest", "name": "GLM Latest", "canonical_model_id": "zhipuai/glm-latest",
        "release_date": "2026-01-12", "limit": {"context": 200000, "output": 128000},
        "modalities": {"input": ["text"], "output": ["text"]},
        "cost": {"input": 0.6, "output": 2.2, "cache_read": 0.11},
        "tool_call": True, "reasoning": True, "open_weights": True
      }
    }
  }
}

LITELLM_BODY = {
  "vendor/model-x": {
    "max_input_tokens": 262144, "max_output_tokens": 65536,
    "input_cost_per_token": 3e-07, "output_cost_per_token": 1.2e-06, "cache_read_input_token_cost": 3e-08,
    "supports_function_calling": True, "supports_reasoning": True, "supports_prompt_caching": True,
    "mode": "chat", "deprecation_date": None, "successor_model": None
  },
  "vendor/model-old": {
    "max_input_tokens": 64000, "max_output_tokens": 16000,
    "input_cost_per_token": 1e-06, "output_cost_per_token": 2e-06, "cache_read_input_token_cost": None,
    "supports_function_calling": False, "supports_reasoning": False, "supports_prompt_caching": None,
    "mode": "chat", "deprecation_date": "2026-02-01", "successor_model": "vendor/model-y"
  },
  "vendor/image-gen": {
    "max_input_tokens": 4096, "max_output_tokens": 0,
    "input_cost_per_token": 0, "output_cost_per_token": 0, "cache_read_input_token_cost": None,
    "supports_function_calling": False, "supports_reasoning": False, "supports_prompt_caching": None,
    "mode": "image_generation", "deprecation_date": None, "successor_model": None
  }
}

EPOCH_CSV = (
  "\ufeffModel,Display name,Organization,model_versions,eci,eci_ci_low,eci_ci_high,date\n"
  "model-y,Model Y,Vendor,model-y,138.2,135.0,141.1,2026-01-14\n"
  "model-z,Model Z,OtherLab,model-z,120.0,118.0,122.0,2026-01-13\n"
)

HUGGINGFACE_BODY = {"id": "vendor/Model-X", "safetensors": {"total": 35000000000, "parameters": {"BF16": 35000000000}}}

OPENOCR_BODY = {"engines": [
  {"canonical_model_id": "vendor/model-x", "hard_score": 71.5, "easy_score": 82.0, "measured_at": "2026-01-02"}
]}

OPENROUTER_BENCHMARKS_BODY = {
  "meta": {"as_of": "2026-01-15", "version": "v3", "citation": "OpenRouter Benchmarks, retrieved 2026-01-15"},
  "data": [{"model": "vendor/model-x", "source": "artificial-analysis", "benchmark": "intelligence_index", "score": 41}]
}

ARTIFICIAL_ANALYSIS_BODY = {
  "data": [{"id": "vendor/model-x", "name": "Model X", "evaluations": {"artificial_analysis_intelligence_index": 41}}],
  "pagination": {"page": 1, "has_more": False}
}

OPENROUTER_SITE_BODY = {
  "data": {"models": [{"slug": "vendor/model-x", "benchmarks": {"artificial_analysis": {"intelligence_index": {"high": 41}}}}]}
}

def json_response(body, status=200, headers=None):
  return discover.Response(status, headers or {}, json.dumps(body, ensure_ascii=False).encode('utf-8'))

def text_response(text, status=200, headers=None):
  return discover.Response(status, headers or {}, text.encode('utf-8'))

class FakeTransport:
  """URL pattern -> Response; counts requests; raises on an unknown URL."""

  def __init__(self, routes=None):
    self.routes = dict(routes or {})
    self.requests = []

  def get(self, url, headers=None, timeout=30):
    self.requests.append((url, dict(headers or {})))
    for pattern, response in self.routes.items():
      if pattern in url:
        if callable(response):
          return response(url)
        return response
    raise RuntimeError(f'unexpected request: {url}')

  def count(self, pattern=''):
    retVal = 0
    for url, headers in self.requests:
      if pattern in url:
        retVal += 1
    return retVal

def default_routes():
  return {
    'openrouter.ai/api/v1/models': json_response(OPENROUTER_BODY),
    'models.dev/api.json': json_response(MODELS_DEV_BODY),
    'model_prices_and_context_window.json': json_response(LITELLM_BODY),
    'epoch.ai/data/eci_scores.csv': text_response(EPOCH_CSV),
    'huggingface.co/api/models': json_response(HUGGINGFACE_BODY),
    'api.open-ocr.com/v1/engines': json_response(OPENOCR_BODY),
    'openrouter.ai/api/v1/benchmarks': json_response(OPENROUTER_BENCHMARKS_BODY),
    'artificialanalysis.ai/api/v2/language/models/free': json_response(ARTIFICIAL_ANALYSIS_BODY),
    'openrouter.ai/api/frontend/v1/public': json_response(OPENROUTER_SITE_BODY)
  }

def run_cli(argv, transport=None, now=NOW):
  out, err = io.StringIO(), io.StringIO()
  with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
    try:
      code = discover.main(argv, transport=transport, now=now)
    except SystemExit as exc:
      code = exc.code if isinstance(exc.code, int) else 1
  return code, out.getvalue(), err.getvalue()

REGISTRY_BODY = {
  "_version": "test", "_updated": "2026-01-01",
  "models": [
    {"provider": "vendor", "model_id": "vendor/model-x", "name": "Model X"},
    {"provider": "vendor", "model_id": "vendor/model-old", "name": "Model Old"}
  ],
  "model_id_startswith": [{"prefix": "vendor/model-"}]
}

class DiscoverTestCase(unittest.TestCase):
  """Base class: temporary skill folder with a registry, temporary cache folder."""

  def setUp(self):
    self.temp = Path(tempfile.mkdtemp(prefix='discover-test-'))
    self.cache = self.temp / 'cache'
    self.skill = self.temp / 'skill'
    self.skill.mkdir()
    self.write_registry()
    self.original_skill_folder = discover.SKILL_FOLDER
    discover.SKILL_FOLDER = self.skill

  def tearDown(self):
    discover.SKILL_FOLDER = self.original_skill_folder
    shutil.rmtree(self.temp, ignore_errors=True)

  def write_registry(self, body=None):
    (self.skill / 'model-registry.json').write_text(json.dumps(body or REGISTRY_BODY), encoding='utf-8')

  def write_keys(self, text):
    path = self.temp / 'keys.txt'
    path.write_text(text, encoding='utf-8')
    return str(path)

  def cli(self, *args, transport=None, now=NOW):
    argv = list(args) + ['--cache-folder', str(self.cache)]
    return run_cli(argv, transport=transport, now=now)

  def transport(self, routes=None):
    merged = default_routes()
    merged.update(routes or {})
    return FakeTransport(merged)

  def cache_files(self):
    if not self.cache.exists():
      return []
    return sorted(p.name for p in self.cache.iterdir())

  def read_json_output(self, out):
    return json.loads(out)

class KeysAndSecurityTests(DiscoverTestCase):
  """Category 1: keys and security (TC-01 to TC-05)."""

  def test_tc01_keys_file_lists_only_known_names(self):
    keys = self.write_keys('OPENROUTER_API_KEY=or-secret\nHF_TOKEN=hf-secret\nUNRELATED_KEY=nope\n')
    code, out, err = self.cli('new', '--keys-file', keys, transport=self.transport())
    self.assertEqual(code, 0)
    self.assertIn('OPENROUTER_API_KEY present', err)
    self.assertIn('HF_TOKEN present', err)
    self.assertIn('ARTIFICIAL_ANALYSIS_API_KEY absent', err)
    self.assertNotIn('UNRELATED_KEY', err)

  def test_tc02_missing_keys_file_runs_keyless(self):
    code, out, err = self.cli('new', '--keys-file', str(self.temp / 'nope.txt'), transport=self.transport())
    self.assertEqual(code, 0)
    self.assertIn('WARNING', err)
    self.assertIn('OPENROUTER_API_KEY absent', err)

  def test_tc03_sentinel_key_never_leaks(self):
    sentinel = 'sk-sentinel-9f3a7c'
    keys = self.write_keys(f'OPENROUTER_API_KEY={sentinel}\nARTIFICIAL_ANALYSIS_API_KEY={sentinel}\nHF_TOKEN={sentinel}\n')
    output_file = self.temp / 'result.json'
    runs = [
      ('new', '--keys-file', keys),
      ('fetch', '--all', '--keys-file', keys, '--format', 'json'),
      ('search', '--query', 'model', '--keys-file', keys),
      ('compare', 'vendor/model-x', '--openrouter-benchmarks', '--artificial-analysis', '--keys-file', keys),
    ]
    for argv in runs:
      code, out, err = self.cli(*argv, transport=self.transport())
      self.assertNotIn(sentinel, out)
      self.assertNotIn(sentinel, err)
    code, out, err = self.cli('fetch', '--all', '--keys-file', keys, '--output-file', str(output_file), transport=self.transport())
    self.assertNotIn(sentinel, output_file.read_text(encoding='utf-8'))
    for name in self.cache_files():
      self.assertNotIn(sentinel, (self.cache / name).read_text(encoding='utf-8'))

  def test_tc04_benchmarks_401_disables_key(self):
    keys = self.write_keys('OPENROUTER_API_KEY=or-secret\n')
    transport = self.transport({'openrouter.ai/api/v1/benchmarks': json_response({'error': 'unauthorized'}, status=401)})
    code, out, err = self.cli('compare', 'vendor/model-x', '--openrouter-benchmarks', '--keys-file', keys, transport=transport)
    self.assertEqual(code, 0)
    self.assertEqual(transport.count('api/v1/benchmarks'), 1)
    self.assertIn('401', err)

  def test_tc05_huggingface_401_retries_keyless(self):
    keys = self.write_keys('HF_TOKEN=hf-secret\n')
    calls = {'count': 0}

    def huggingface_route(url):
      calls['count'] += 1
      if calls['count'] == 1:
        return json_response({'error': 'unauthorized'}, status=401)
      return json_response(HUGGINGFACE_BODY)

    transport = self.transport({'huggingface.co/api/models': huggingface_route})
    code, out, err = self.cli('fetch', 'vendor/model-x', '--footprint', '--format', 'json', '--keys-file', keys, transport=transport)
    self.assertEqual(code, 0)
    record = json.loads(out)['results'][0]
    self.assertEqual(record['parameter_count'], 35000000000)
    self.assertEqual(calls['count'], 2)

    transport = self.transport({'huggingface.co/api/models': json_response({'error': 'forbidden'}, status=403)})
    shutil.rmtree(self.cache, ignore_errors=True)
    code, out, err = self.cli('fetch', 'vendor/model-x', '--footprint', '--format', 'json', '--keys-file', keys, transport=transport)
    self.assertEqual(code, 0)
    record = json.loads(out)['results'][0]
    self.assertIsNone(record['parameter_count'])
    self.assertIn('gated', err)

class TransportCacheFallbackTests(DiscoverTestCase):
  """Category 2: transport, cache, fallback (TC-06 to TC-17)."""

  def test_tc06_retries_with_two_and_four_seconds(self):
    waits = []
    responses = [json_response({}, status=503), json_response({}, status=503), json_response({'ok': True})]
    transport = FakeTransport({'example.test': lambda url: responses.pop(0)})
    result = discover.request_with_retries(transport, 'https://example.test/x', {}, sleep_function=waits.append)
    self.assertEqual(result.status_code, 200)
    self.assertEqual(waits, [2, 4])
    self.assertEqual(transport.count(), 3)

  def test_tc07_retry_after_honored_and_long_wait_skips(self):
    waits = []
    transport = FakeTransport({'example.test': json_response({}, status=429, headers={'Retry-After': '30'})})
    discover.request_with_retries(transport, 'https://example.test/x', {}, sleep_function=waits.append)
    self.assertEqual(waits, [30, 30, 30])

    waits = []
    transport = FakeTransport({'example.test': json_response({}, status=429, headers={'Retry-After': '120'})})
    result = discover.request_with_retries(transport, 'https://example.test/x', {}, sleep_function=waits.append)
    self.assertEqual(waits, [])
    self.assertEqual(transport.count(), 1)
    self.assertIsInstance(result, discover.SourceFailure)

  def test_tc08_second_same_day_run_makes_no_request(self):
    transport = self.transport()
    code, out, err = self.cli('fetch', '--all', '--format', 'json', transport=transport)
    self.assertEqual(code, 0)
    self.assertGreater(transport.count(), 0)
    transport = self.transport()
    code, out, err = self.cli('fetch', '--all', '--format', 'json', transport=transport)
    self.assertEqual(code, 0)
    self.assertEqual(transport.count(), 0)

  def test_tc09_retention_keeps_newest_three(self):
    self.cache.mkdir(parents=True)
    for day in ('2026-01-10', '2026-01-11', '2026-01-12', '2026-01-13'):
      (self.cache / f'{day}_openrouter.json').write_text(json.dumps(OPENROUTER_BODY), encoding='utf-8')
      (self.cache / f'{day}_openrouter.meta.json').write_text(json.dumps({'source_id': 'openrouter', 'record_count': 6}), encoding='utf-8')
    code, out, err = self.cli('fetch', '--all', '--format', 'json', transport=self.transport())
    self.assertEqual(code, 0)
    names = self.cache_files()
    self.assertNotIn('2026-01-10_openrouter.json', names)
    self.assertNotIn('2026-01-11_openrouter.json', names)
    self.assertIn('2026-01-12_openrouter.json', names)
    self.assertIn('2026-01-15_openrouter.json', names)

  def test_tc10_html_body_leaves_no_snapshot(self):
    transport = self.transport({'openrouter.ai/api/v1/models': text_response('<!DOCTYPE html><html><head><title>Just a moment...</title>')})
    code, out, err = self.cli('fetch', '--all', '--format', 'json', transport=transport)
    self.assertIn('does not parse', err)
    self.assertNotIn('2026-01-15_openrouter.json', self.cache_files())
    transport = self.transport()
    code, out, err = self.cli('fetch', '--all', '--format', 'json', transport=transport)
    self.assertEqual(transport.count('openrouter.ai/api/v1/models'), 1)

  def test_tc11_body_without_meta_is_ignored(self):
    self.cache.mkdir(parents=True)
    (self.cache / '2026-01-14_openrouter.json').write_text(json.dumps(OPENROUTER_BODY), encoding='utf-8')
    transport = self.transport()
    code, out, err = self.cli('fetch', '--all', '--format', 'json', transport=transport)
    self.assertEqual(code, 0)
    self.assertEqual(transport.count('openrouter.ai/api/v1/models'), 1)

  def test_tc12_openrouter_failure_falls_back_to_models_dev(self):
    transport = self.transport({'openrouter.ai/api/v1/models': json_response({}, status=500)})
    code, out, err = self.cli('fetch', '--all', '--format', 'json', transport=transport)
    self.assertEqual(code, 0)
    self.assertIn('models-dev', err)
    self.assertIn('RESULT: PARTIAL', err)

  def test_tc13_all_bulk_sources_fail_exits_two(self):
    transport = self.transport({
      'openrouter.ai/api/v1/models': json_response({}, status=500),
      'models.dev/api.json': json_response({}, status=500),
      'model_prices_and_context_window.json': json_response({}, status=500)
    })
    code, out, err = self.cli('fetch', '--all', '--format', 'json', transport=transport)
    self.assertEqual(code, 2)
    self.assertIn('RESULT: FAIL', err)

  def test_tc14_truncated_response_warns(self):
    body = dict(OPENROUTER_BODY)
    body['total_count'] = 800
    transport = self.transport({'openrouter.ai/api/v1/models': json_response(body)})
    code, out, err = self.cli('fetch', '--all', '--format', 'json', transport=transport)
    self.assertEqual(code, 0)
    self.assertIn('possible truncated response', err)
    self.assertIn('RESULT: PARTIAL', err)

  def test_tc15_record_drop_keeps_old_snapshot(self):
    self.cache.mkdir(parents=True)
    big_body = {'data': [dict(OPENROUTER_BODY['data'][0], id=f'vendor/bulk-{index}') for index in range(20)]}
    (self.cache / '2026-01-14_openrouter.json').write_text(json.dumps(big_body), encoding='utf-8')
    (self.cache / '2026-01-14_openrouter.meta.json').write_text(json.dumps({'source_id': 'openrouter', 'record_count': 20}), encoding='utf-8')
    code, out, err = self.cli('fetch', '--all', '--format', 'json', transport=self.transport())
    self.assertEqual(code, 0)
    self.assertIn('possible truncated response', err)
    self.assertIn('2026-01-14_openrouter.json', self.cache_files())

  def test_tc16_offline_uses_stale_and_rejects_refresh(self):
    self.cache.mkdir(parents=True)
    (self.cache / '2026-01-14_openrouter.json').write_text(json.dumps(OPENROUTER_BODY), encoding='utf-8')
    (self.cache / '2026-01-14_openrouter.meta.json').write_text(json.dumps({'source_id': 'openrouter', 'record_count': 6}), encoding='utf-8')
    transport = self.transport()
    code, out, err = self.cli('fetch', '--all', '--format', 'json', '--offline', transport=transport)
    self.assertEqual(code, 0)
    self.assertEqual(transport.count(), 0)
    self.assertIn('STALE', err)
    code, out, err = self.cli('fetch', '--all', '--offline', '--refresh', transport=transport)
    self.assertEqual(code, 1)

  def test_tc17_unwritable_cache_still_outputs(self):
    blocker = self.temp / 'blocker'
    blocker.write_text('not a folder', encoding='utf-8')
    argv = ['fetch', '--all', '--format', 'json', '--cache-folder', str(blocker)]
    code, out, err = run_cli(argv, transport=self.transport(), now=NOW)
    self.assertEqual(code, 0)
    self.assertIn('WARNING', err)
    self.assertGreater(len(json.loads(out)['results']), 0)

class NormalizerMergeTests(DiscoverTestCase):
  """Category 3: normalizers and merge (TC-18 to TC-25)."""

  def test_tc18_openrouter_price_conversion(self):
    code, out, err = self.cli('fetch', 'vendor/model-x', 'vendor/model-old', '--sources', 'openrouter', '--format', 'json', transport=self.transport())
    self.assertEqual(code, 0)
    records = {record['record_id']: record for record in json.loads(out)['results']}
    self.assertAlmostEqual(records['vendor/model-x']['price_input_per_1m'], 0.30)
    self.assertAlmostEqual(records['vendor/model-x']['price_output_per_1m'], 1.20)
    self.assertAlmostEqual(records['vendor/model-x']['price_cached_per_1m'], 0.03)
    self.assertEqual(records['vendor/model-x']['price_basis'], 'hosted_reference')
    self.assertIsNone(records['vendor/model-old']['price_input_per_1m'])
    self.assertIsNone(records['vendor/model-old']['price_output_per_1m'])

  def test_tc19_created_is_catalog_added_only(self):
    code, out, err = self.cli('fetch', 'vendor/model-x', '--sources', 'openrouter', '--format', 'json', transport=self.transport())
    self.assertEqual(code, 0)
    record = json.loads(out)['results'][0]
    self.assertEqual(record['catalog_added'], '2026-01-12')
    self.assertIsNone(record['release_date'])

  def test_tc20_litellm_mode_filter_and_deprecation(self):
    code, out, err = self.cli('fetch', '--all', '--sources', 'litellm', '--format', 'json', transport=self.transport())
    self.assertEqual(code, 0)
    records = {record['record_id']: record for record in json.loads(out)['results']}
    self.assertNotIn('vendor/image-gen', records)
    self.assertEqual(records['vendor/model-old']['deprecation_date'], '2026-02-01')
    self.assertEqual(records['vendor/model-old']['successor_model'], 'vendor/model-y')

  def test_tc21_epoch_csv_bom_and_missing_column(self):
    records = discover.normalize_epoch(EPOCH_CSV, '2026-01-15T09:00:00+01:00')
    self.assertEqual(len(records), 2)
    self.assertEqual(records[0]['benchmarks'][0]['benchmark'], 'epoch_eci')
    self.assertAlmostEqual(records[0]['benchmarks'][0]['value'], 138.2)
    self.assertAlmostEqual(records[0]['benchmarks'][0]['ci_low'], 135.0)
    shuffled = 'eci,Model,date\n138.2,model-y,2026-01-14\n'
    self.assertEqual(len(discover.normalize_epoch(shuffled, '2026-01-15T09:00:00+01:00')), 1)
    with self.assertRaises(discover.ParseError):
      discover.normalize_epoch('Model,date\nmodel-y,2026-01-14\n', '2026-01-15T09:00:00+01:00')

  def test_tc22_huggingface_weight_bytes(self):
    record = discover.normalize_huggingface(HUGGINGFACE_BODY, '2026-01-15T09:00:00+01:00')
    self.assertEqual(record['parameter_count'], 35000000000)
    self.assertEqual(record['weight_bytes'], 70000000000)
    unknown = {'safetensors': {'total': 1000, 'parameters': {'MYSTERY': 1000}}}
    record = discover.normalize_huggingface(unknown, '2026-01-15T09:00:00+01:00')
    self.assertEqual(record['parameter_count'], 1000)
    self.assertIsNone(record['weight_bytes'])

  def test_tc23_precedence_and_conflict(self):
    code, out, err = self.cli('fetch', 'vendor/model-x', '--sources', 'openrouter,models-dev', '--format', 'json', transport=self.transport())
    self.assertEqual(code, 0)
    record = json.loads(out)['results'][0]
    self.assertEqual(record['context_window'], 262144)
    self.assertEqual(record['field_sources']['context_window'], 'openrouter')
    self.assertEqual(record['field_sources']['release_date'], 'models-dev')
    conflicts = {conflict['field']: conflict for conflict in record['conflicts']}
    self.assertIn('context_window', conflicts)
    self.assertEqual(conflicts['context_window']['values']['models-dev'], 256000)

  def test_tc24_reseller_dedup_prefers_first_party(self):
    code, out, err = self.cli('fetch', '--all', '--sources', 'models-dev', '--format', 'json', transport=self.transport())
    self.assertEqual(code, 0)
    records = [record for record in json.loads(out)['results'] if record['canonical_model_id'] == 'vendor/model-x']
    self.assertEqual(len(records), 1)
    self.assertEqual(records[0]['source_ids']['models-dev'], 'vendor/model-x')

  def test_tc25_benchmark_value_contract(self):
    code, out, err = self.cli('fetch', 'vendor/model-x', '--format', 'json', transport=self.transport())
    self.assertEqual(code, 0)
    record = json.loads(out)['results'][0]
    self.assertGreater(len(record['benchmarks']), 0)
    for value in record['benchmarks']:
      self.assertIn('source_id', value)
      self.assertIn('as_of', value)
      self.assertIn('attribution', value)
      self.assertIsNotNone(value['attribution'])
    names = [value['benchmark'] for value in record['benchmarks']]
    self.assertIn('aa_intelligence_index', names)
    self.assertNotIn('aa_coding_index', names)
    self.assertNotIn('aa_agentic_index', names)

class IdentityRegistryTests(DiscoverTestCase):
  """Category 4: identity and registry matching (TC-26 to TC-31)."""

  def test_tc26_id_normalization_and_date_stamp_pass(self):
    self.assertEqual(discover.normalize_id('vendor/model-x.1:free'), 'model-x-1')
    self.assertEqual(discover.normalize_id('vendor/model-x-20260115', strip_date_stamp=True), 'model-x')
    index = discover.build_registry_index({'_updated': '2026-01-01', 'models': [
      {'provider': 'vendor', 'model_id': 'vendor/model-x', 'name': 'Model X'}
    ], 'model_id_startswith': []})
    records = [{'record_id': 'vendor/model-x-20260115', 'name': 'Vendor: Model X', 'author': 'vendor'}]
    discover.match_registry(records, index)
    self.assertEqual(records[0]['registry_model_id'], 'vendor/model-x')

  def test_tc27_name_match_third_pass(self):
    index = discover.build_registry_index({'_updated': '2026-01-01', 'models': [
      {'provider': 'vendor', 'model_id': 'vendor/other-id', 'name': 'Model-X 1'}
    ], 'model_id_startswith': []})
    records = [{'record_id': 'vendor/model-x-1', 'name': 'Vendor: Model X 1', 'author': 'vendor'}]
    discover.match_registry(records, index)
    self.assertEqual(records[0]['registry_model_id'], 'vendor/other-id')

  def test_tc28_ambiguous_registry_match_reports(self):
    index = discover.build_registry_index({'_updated': '2026-01-01', 'models': [
      {'provider': 'vendor', 'model_id': 'vendor/model-x', 'name': 'Model X'},
      {'provider': 'othervendor', 'model_id': 'othervendor/model-x', 'name': 'Model X'}
    ], 'model_id_startswith': []})
    records = [{'record_id': 'vendor/model-x', 'name': 'Vendor: Model X', 'author': 'vendor'}]
    discover.match_registry(records, index)
    self.assertIsNone(records[0]['registry_model_id'])
    self.assertEqual(records[0]['registry_match_problem'], 'ambiguous')

  def test_tc29_prefix_row_is_not_a_match(self):
    code, out, err = self.cli('new', '--format', 'json', transport=self.transport())
    self.assertEqual(code, 0)
    candidates = {candidate['record_id']: candidate for candidate in json.loads(out)['results']}
    self.assertIn('vendor/model-y', candidates)
    self.assertNotIn('vendor/model-x', candidates)

  def test_tc30_rolling_alias_detection(self):
    self.assertTrue(discover.is_rolling_alias('vendor/model-latest', 'Vendor: Model Latest'))
    self.assertTrue(discover.is_rolling_alias('vendor/model-x', 'Model Latest'))
    self.assertTrue(discover.is_rolling_alias('~glm-latest', 'GLM Latest', models_dev_key='~glm-latest'))
    self.assertFalse(discover.is_rolling_alias('vendor/latestmodel', 'Latestmodel'))

  def test_tc31_local_registry_match_is_not_a_candidate(self):
    (self.skill / 'model-registry-local.json').write_text(json.dumps({
      '_updated': '2026-01-01', 'models': [{'provider': 'vendor', 'model_id': 'vendor/model-y', 'name': 'Model Y'}]
    }), encoding='utf-8')
    code, out, err = self.cli('new', '--format', 'json', transport=self.transport())
    self.assertEqual(code, 0)
    candidates = {candidate['record_id']: candidate for candidate in json.loads(out)['results']}
    self.assertNotIn('vendor/model-y', candidates)
    code, out, err = self.cli('fetch', 'vendor/model-y', '--format', 'json', transport=self.transport())
    self.assertEqual(code, 0)
    record = json.loads(out)['results'][0]
    self.assertEqual(record['local_registry_id'], 'vendor/model-y')
    self.assertIsNone(record['registry_model_id'])

class SubcommandTests(DiscoverTestCase):
  """Category 5: subcommands (TC-32 to TC-45)."""

  def test_tc32_new_lists_only_unregistered_in_scope_models(self):
    code, out, err = self.cli('new', '--format', 'json', transport=self.transport())
    self.assertEqual(code, 0)
    candidates = json.loads(out)['results']
    self.assertEqual([candidate['record_id'] for candidate in candidates], ['vendor/model-y'])
    self.assertEqual(sorted(candidates[0]['found_by']), ['epoch-eci', 'models-dev', 'openrouter'])
    self.assertEqual(candidates[0]['first_seen'], '2026-01-14')
    variant = dict(OPENROUTER_BODY['data'][2])
    variant['id'] = 'vendor/model-y:free'
    variant['name'] = 'Vendor: Model Y (free)'
    body = {'data': [OPENROUTER_BODY['data'][2], variant]}
    transport = self.transport({'openrouter.ai/api/v1/models': json_response(body)})
    code, out, err = self.cli('new', '--format', 'json', transport=transport)
    self.assertEqual(code, 0)
    self.assertEqual([candidate['record_id'] for candidate in json.loads(out)['results']], ['vendor/model-y'])

  def test_tc33_new_scope_and_window_switches(self):
    code, out, err = self.cli('new', '--since', 'all', '--all-providers', '--format', 'json', transport=self.transport())
    self.assertEqual(code, 0)
    record_ids = sorted(candidate['record_id'] for candidate in json.loads(out)['results'])
    self.assertEqual(record_ids, ['model-z', 'vendor/model-y', 'zhipuai/glm-4.6'])
    code, out, err = self.cli('new', '--since', '2030-01-01', transport=self.transport())
    self.assertEqual(code, 1)
    code, out, err = self.cli('new', '--since', '01/01/2026', transport=self.transport())
    self.assertEqual(code, 1)

  def test_tc34_registry_missing(self):
    (self.skill / 'model-registry.json').unlink()
    code, out, err = self.cli('new', transport=self.transport())
    self.assertEqual(code, 1)
    code, out, err = self.cli('fetch', 'vendor/model-x', '--format', 'json', transport=self.transport())
    self.assertEqual(code, 0)
    self.assertIn('WARNING', err)
    self.assertIsNone(json.loads(out)['results'][0]['registry_model_id'])

  def test_tc35_retirements(self):
    code, out, err = self.cli('new', '--retirements', '--format', 'json', transport=self.transport())
    self.assertEqual(code, 0)
    retirements = json.loads(out)['retirements']
    signals = sorted((item['registry_model_id'], item['signal']) for item in retirements)
    self.assertEqual(signals, [('vendor/model-old', 'deprecation_date'), ('vendor/model-old', 'expiration_date')])

  def test_tc36_fetch_resolution_and_ambiguity(self):
    code, out, err = self.cli('fetch', 'vendor/model-x', 'vendor/model-y', '--format', 'json', transport=self.transport())
    self.assertEqual(code, 0)
    self.assertEqual(len(json.loads(out)['results']), 2)
    code, out, err = self.cli('fetch', 'vendor/model-x', 'vendor/unknown-model', '--format', 'json', transport=self.transport())
    self.assertEqual(code, 1)
    self.assertIn('closest', err)
    code, out, err = self.cli('fetch', 'model-x', '--format', 'json', transport=self.transport())
    self.assertEqual(code, 1)
    self.assertIn('ambiguous', err)

  def test_tc37_footprint_cap(self):
    body = {'data': [dict(OPENROUTER_BODY['data'][0], id=f'vendor/model-{index}', hugging_face_id=f'vendor/Model-{index}') for index in range(3)]}
    transport = self.transport({'openrouter.ai/api/v1/models': json_response(body)})
    code, out, err = self.cli('fetch', '--all', '--footprint', '--max-hf-requests', '2', '--format', 'json', transport=transport)
    self.assertEqual(code, 0)
    self.assertEqual(transport.count('huggingface.co/api/models'), 2)
    self.assertIn('not checked', err)

  def test_tc38_search_filters(self):
    cases = [
      (['--query', 'model-y'], {'vendor/model-y'}),
      (['--min-context', '200000'], {'vendor/model-x'}),
      (['--tools'], {'vendor/model-x', 'vendor/model-y'}),
      (['--reasoning'], {'vendor/model-x'}),
      (['--open-weight'], {'vendor/model-x'}),
      (['--max-input-price', '0.5'], {'othervendor/model-x', 'vendor/model-x'}),
      (['--input-modality', 'image'], {'vendor/model-x'}),
      (['--in-registry'], {'othervendor/model-x', 'vendor/model-old', 'vendor/model-x'}),
      (['--not-in-registry'], {'vendor/model-latest', 'vendor/model-y'}),
      (['--min-eci', '130'], {'vendor/model-y'}),
      (['--min-benchmark', 'aa_intelligence_index=45'], {'vendor/model-y'}),
      (['--max-params', '40000000000'], {'vendor/model-x'}),
    ]
    for extra, expected in cases:
      code, out, err = self.cli('search', *extra, '--format', 'json', transport=self.transport())
      self.assertEqual(code, 0, f'{extra}: {err}')
      record_ids = {record['record_id'] for record in json.loads(out)['results']}
      self.assertEqual(record_ids, expected, f'filter {extra}')

  def test_tc39_footprint_filter_runs_last_with_cap(self):
    transport = self.transport()
    code, out, err = self.cli('search', '--open-weight', '--max-params', '40000000000', '--format', 'json', transport=transport)
    self.assertEqual(code, 0)
    self.assertEqual(transport.count('huggingface.co/api/models'), 1)
    self.assertIn('excluded with null footprint', err)

  def test_tc40_min_eci_adds_epoch_source(self):
    transport = self.transport()
    code, out, err = self.cli('search', '--min-eci', '100', '--format', 'json', transport=transport)
    self.assertEqual(code, 0)
    self.assertEqual(transport.count('epoch.ai/data/eci_scores.csv'), 1)
    transport = self.transport()
    code, out, err = self.cli('search', '--query', 'model', '--format', 'json', transport=transport)
    self.assertEqual(code, 0)
    self.assertEqual(transport.count('epoch.ai/data/eci_scores.csv'), 0)

  def test_tc41_sort_puts_null_last(self):
    code, out, err = self.cli('search', '--sort', 'price_input_per_1m', '--desc', '--format', 'json', transport=self.transport())
    self.assertEqual(code, 0)
    prices = [record['price_input_per_1m'] for record in json.loads(out)['results']]
    self.assertIsNone(prices[-1])
    self.assertEqual(prices[:-1], sorted(prices[:-1], reverse=True))

  def test_tc60_hf_authors_adds_repositories(self):
    repositories = [
      {'id': 'vendor/Model-New', 'lastModified': '2026-01-13T10:00:00.000Z'},
      {'id': 'vendor/Model-Other', 'lastModified': '2026-01-09T10:00:00.000Z'}
    ]
    transport = self.transport({'huggingface.co/api/models': json_response(repositories)})
    code, out, err = self.cli('new', '--hf-authors', 'vendor', '--format', 'json', transport=transport)
    self.assertEqual(code, 0)
    candidates = {candidate['record_id']: candidate for candidate in json.loads(out)['results']}
    self.assertIn('vendor/Model-New', candidates)
    self.assertEqual(candidates['vendor/Model-New']['found_by'], ['huggingface'])
    self.assertEqual(candidates['vendor/Model-New']['first_seen'], '2026-01-13')
    self.assertEqual(transport.count('author=vendor'), 1)
    transport = self.transport({'huggingface.co/api/models': json_response(repositories)})
    code, out, err = self.cli('new', '--hf-authors', 'vendor', '--format', 'json', transport=transport)
    self.assertEqual(code, 0)
    self.assertEqual(transport.count('author=vendor'), 0)

  def test_tc61_huggingface_gated_without_token(self):
    transport = self.transport({'huggingface.co/api/models': json_response({'error': 'forbidden'}, status=403)})
    code, out, err = self.cli('fetch', 'vendor/model-x', '--footprint', '--format', 'json', transport=transport)
    self.assertEqual(code, 0)
    record = json.loads(out)['results'][0]
    self.assertIsNone(record['parameter_count'])
    self.assertIn('gated', err)

  def test_tc42_compare_columns_and_attribution(self):
    keys = self.write_keys('OPENROUTER_API_KEY=or-secret\n')
    code, out, err = self.cli('compare', 'vendor/model-x', 'vendor/model-y', '--openrouter-benchmarks', '--keys-file', keys, '--format', 'json', transport=self.transport())
    self.assertEqual(code, 0)
    payload = json.loads(out)
    columns = payload['columns']
    column_keys = [column['key'] for column in columns]
    self.assertIn('aa_intelligence_index|openrouter|', column_keys)
    self.assertIn('aa_intelligence_index|openrouter-benchmarks|v3', column_keys)
    self.assertIn('epoch_eci|epoch-eci|', column_keys)
    self.assertIn('openocr_hard|openocr|', column_keys)
    self.assertEqual(len(payload['results']), 2)
    self.assertTrue(any('Artificial Analysis' in line for line in payload['attribution']))
    self.assertTrue(any('Epoch AI' in line for line in payload['attribution']))

  def test_tc43_compare_argument_bounds(self):
    code, out, err = self.cli('compare', transport=self.transport())
    self.assertEqual(code, 1)
    many = [f'vendor/model-{index}' for index in range(21)]
    code, out, err = self.cli('compare', *many, transport=self.transport())
    self.assertEqual(code, 1)

  def test_tc44_artificial_analysis_page_limit_and_reset(self):
    def paged(url):
      page = 1
      if 'page=' in url:
        page = int(url.split('page=')[1].split('&')[0])
      return json_response({'data': [{'id': f'vendor/model-{page}', 'evaluations': {'artificial_analysis_intelligence_index': page}}],
                            'pagination': {'page': page, 'has_more': True}}, headers={'X-RateLimit-Remaining': '0', 'X-RateLimit-Reset': '1900000000'})

    keys = self.write_keys('ARTIFICIAL_ANALYSIS_API_KEY=aa-secret\n')
    transport = self.transport({'artificialanalysis.ai/api/v2/language/models/free': paged})
    code, out, err = self.cli('compare', 'vendor/model-x', '--artificial-analysis', '--keys-file', keys, transport=transport)
    self.assertEqual(code, 0)
    self.assertEqual(transport.count('language/models/free'), 5)
    self.assertIn('page limit reached', err)
    transport = self.transport({'artificialanalysis.ai/api/v2/language/models/free': paged})
    code, out, err = self.cli('compare', 'vendor/model-x', '--artificial-analysis', '--refresh', '--keys-file', keys, transport=transport)
    self.assertEqual(code, 0)
    self.assertEqual(transport.count('language/models/free'), 0)

  def test_tc45_artificial_analysis_403_and_410(self):
    keys = self.write_keys('ARTIFICIAL_ANALYSIS_API_KEY=aa-secret\n')
    transport = self.transport({'artificialanalysis.ai/api/v2/language/models/free': json_response({'error': 'plan'}, status=403)})
    code, out, err = self.cli('compare', 'vendor/model-x', '--artificial-analysis', '--keys-file', keys, transport=transport)
    self.assertEqual(code, 0)
    self.assertIn('plan_excludes_endpoint', err)
    transport = self.transport({'artificialanalysis.ai/api/v2/language/models/free': json_response({'error': 'gone'}, status=410)})
    code, out, err = self.cli('compare', 'vendor/model-x', '--artificial-analysis', '--keys-file', keys, transport=transport)
    self.assertEqual(code, 0)
    self.assertIn('410', err)
    self.assertEqual(transport.count('language/models/free'), 1)

class OutputContractTests(DiscoverTestCase):
  """Category 6: output contract (TC-46 to TC-49)."""

  def test_tc46_json_envelope_and_output_file(self):
    code, out, err = self.cli('fetch', '--all', '--format', 'json', transport=self.transport())
    self.assertEqual(code, 0)
    payload = json.loads(out)
    for key in ('subcommand', 'generated_at', 'sources', 'keys', 'results', 'warnings', 'attribution'):
      self.assertIn(key, payload)
    self.assertEqual(payload['subcommand'], 'fetch')
    output_file = self.temp / 'out' / 'result.json'
    output_file.parent.mkdir()
    code, out, err = self.cli('fetch', '--all', '--format', 'text', '--output-file', str(output_file), transport=self.transport())
    self.assertEqual(code, 0)
    self.assertEqual(json.loads(output_file.read_text(encoding='utf-8'))['subcommand'], 'fetch')
    code, out, err = self.cli('fetch', '--all', '--output-file', str(self.temp / 'missing' / 'x.json'), transport=self.transport())
    self.assertEqual(code, 1)

  def test_tc47_result_line_states(self):
    code, out, err = self.cli('fetch', '--all', '--format', 'json', transport=self.transport())
    self.assertIn('RESULT: OK fetch', err)
    self.assertIn('sources=1/1', err)
    shutil.rmtree(self.cache, ignore_errors=True)
    self.cache.mkdir(parents=True, exist_ok=True)
    (self.cache / '2026-01-14_openrouter.json').write_text(json.dumps(OPENROUTER_BODY), encoding='utf-8')
    (self.cache / '2026-01-14_openrouter.meta.json').write_text(json.dumps({'source_id': 'openrouter', 'record_count': 6}), encoding='utf-8')
    code, out, err = self.cli('fetch', '--all', '--offline', '--format', 'json', transport=self.transport())
    self.assertIn('RESULT: PARTIAL fetch', err)
    self.assertIn('stale=1', err)
    transport = self.transport({'openrouter.ai/api/frontend/v1/public': json_response({}, status=404)})
    code, out, err = self.cli('compare', 'vendor/model-x', '--undocumented', '--format', 'json', transport=transport)
    self.assertIn('RESULT: OK compare', err)
    code, out, err = self.cli('fetch', 'vendor/unknown-model', transport=self.transport())
    self.assertIn('RESULT: FAIL fetch', err)

  def test_tc48_null_rendering(self):
    code, out, err = self.cli('fetch', 'vendor/model-old', '--sources', 'openrouter', '--format', 'text', transport=self.transport())
    self.assertEqual(code, 0)
    self.assertIn('-', out)
    code, out, err = self.cli('fetch', 'vendor/model-old', '--sources', 'openrouter', '--format', 'csv', transport=self.transport())
    self.assertEqual(code, 0)
    self.assertIn(',-', out)
    code, out, err = self.cli('fetch', 'vendor/model-old', '--sources', 'openrouter', '--format', 'json', transport=self.transport())
    self.assertIsNone(json.loads(out)['results'][0]['price_input_per_1m'])

  def test_tc49_utf8_round_trip(self):
    body = {'data': [dict(OPENROUTER_BODY['data'][0], name='Vendor: Modèle Ünïcode')]}
    transport = self.transport({'openrouter.ai/api/v1/models': json_response(body)})
    code, out, err = self.cli('fetch', 'vendor/model-x', '--format', 'json', transport=transport)
    self.assertEqual(code, 0)
    self.assertIn('Modèle Ünïcode', out)
    snapshot = self.cache / '2026-01-15_openrouter.json'
    raw = snapshot.read_bytes()
    self.assertFalse(raw.startswith(b'\xef\xbb\xbf'))
    self.assertIn('Modèle Ünïcode', raw.decode('utf-8'))

class GuaranteeTests(DiscoverTestCase):
  """Category 7: guarantees and integration (TC-50 to TC-53)."""

  def test_tc50_model_data_hashes_unchanged(self):
    real_skill = SCRIPT_DIR.parent
    names = ['model-registry.json', 'model-pricing.json', 'model-parameter-mapping.json', 'MODEL_INVENTORY.md']
    before = discover.hash_files(real_skill, names)
    for argv in (('new',), ('fetch', '--all'), ('search', '--query', 'model'), ('compare', 'vendor/model-x')):
      self.cli(*argv, transport=self.transport())
    self.assertEqual(before, discover.hash_files(real_skill, names))

  def test_tc51_real_transport_raises_in_tests(self):
    with self.assertRaises(RuntimeError):
      discover.HttpTransport().get('https://openrouter.ai/api/v1/models', {}, 30)

  def test_tc52_help_without_httpx(self):
    blocker = self.temp / 'blocker_modules'
    blocker.mkdir()
    (blocker / 'httpx.py').write_text('raise ImportError("httpx blocked for test")\n', encoding='utf-8')
    env = dict(os.environ, PYTHONPATH=str(blocker), PYTHONUTF8='1')
    result = __import__('subprocess').run([sys.executable, str(SCRIPT_PATH), '--help'], capture_output=True, encoding='utf-8', env=env)
    self.assertEqual(result.returncode, 0)
    self.assertIn('usage:', result.stdout.lower())

class InputAnomalyTests(DiscoverTestCase):
  """Category 8: input anomalies (TC-54 to TC-59)."""

  def test_tc54_litellm_key_collisions(self):
    body = dict(LITELLM_BODY)
    body['azure/model-x'] = dict(body['vendor/model-x'])
    transport = self.transport({'model_prices_and_context_window.json': json_response(body)})
    code, out, err = self.cli('fetch', '--all', '--sources', 'litellm', '--format', 'json', transport=transport)
    self.assertEqual(code, 0)
    records = json.loads(out)['results']
    model_x = [record for record in records if record['record_id'] == 'vendor/model-x']
    self.assertEqual(len(model_x), 1)
    self.assertEqual(sorted(model_x[0]['source_ids']['litellm']), ['azure/model-x', 'vendor/model-x'])

  def test_tc55_min_benchmark_validation(self):
    code, out, err = self.cli('search', '--min-benchmark', 'unknown_index=5', transport=self.transport())
    self.assertEqual(code, 1)
    self.assertIn('aa_intelligence_index', err)
    code, out, err = self.cli('search', '--min-benchmark', 'aa_intelligence_index', transport=self.transport())
    self.assertEqual(code, 1)

  def test_tc56_keys_file_anomalies(self):
    keys = self.write_keys('\ufeff HF_TOKEN = hf-secret\nbroken-line-without-equals\n')
    code, out, err = self.cli('new', '--keys-file', keys, transport=self.transport())
    self.assertEqual(code, 0)
    self.assertIn('HF_TOKEN present', err)
    self.assertIn('line 2', err)
    self.assertNotIn('hf-secret', err)

  def test_tc57_slug_for_path(self):
    slug = discover.slug_for_path('vendor/model:x?*')
    self.assertNotIn(':', slug)
    self.assertNotIn('?', slug)
    self.assertNotIn('*', slug)
    self.assertNotIn('/', slug)
    long_slug = discover.slug_for_path('vendor/' + 'a' * 300)
    self.assertLessEqual(len(long_slug), 128)

  def test_tc58_tmp_files_ignored_and_cleaned(self):
    self.cache.mkdir(parents=True)
    old_tmp = self.cache / '2026-01-13_openrouter.json.tmp_111'
    new_tmp = self.cache / '2026-01-15_openrouter.json.tmp_222'
    old_tmp.write_text('{}', encoding='utf-8')
    new_tmp.write_text('{}', encoding='utf-8')
    past = (datetime(2026, 1, 13, 9, 0, 0)).timestamp()
    os.utime(old_tmp, (past, past))
    transport = self.transport()
    code, out, err = self.cli('fetch', '--all', '--format', 'json', transport=transport)
    self.assertEqual(code, 0)
    self.assertEqual(transport.count('openrouter.ai/api/v1/models'), 1)
    self.assertFalse(old_tmp.exists())
    self.assertTrue(new_tmp.exists())

  def test_tc59_benchmark_value_parsing(self):
    warnings = []
    self.assertEqual(discover.to_number('64', warnings, 'test'), 64)
    self.assertIsNone(discover.to_number(None, warnings, 'test'))
    self.assertIsNone(discover.to_number('n/a', warnings, 'test'))
    self.assertEqual(len(warnings), 1)

@unittest.skipUnless(LIVE, 'live smoke test runs only with --live or LLMDISCOVER_LIVE=1')
class LiveSmokeTests(unittest.TestCase):
  """Category 7: live smoke test (TC-53)."""

  def test_tc53_live_new_and_compare(self):
    temp = Path(tempfile.mkdtemp(prefix='discover-live-'))
    try:
      argv = ['new', '--cache-folder', str(temp), '--format', 'json']
      code, out, err = run_cli(argv, transport=None, now=datetime.now())
      self.assertIn(code, (0, 2))
      if code == 0:
        self.assertIn('results', json.loads(out))
      argv = ['compare', 'openai/gpt-4o', '--cache-folder', str(temp), '--format', 'json']
      code, out, err = run_cli(argv, transport=None, now=datetime.now())
      self.assertIn(code, (0, 1, 2))
    finally:
      shutil.rmtree(temp, ignore_errors=True)

def main():
  argv = [argument for argument in sys.argv[1:] if argument != '--live']
  sys.argv = [sys.argv[0]] + argv
  suite = unittest.TestLoader().loadTestsFromModule(sys.modules[__name__])
  result = unittest.TextTestRunner(verbosity=2).run(suite)
  return 0 if result.wasSuccessful() else 1

if __name__ == '__main__':
  sys.exit(main())
