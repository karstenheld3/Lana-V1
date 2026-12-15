"""TK-004: configuration loading and validation (IP01 TC-01..06)."""
import json
from pathlib import Path
import pytest
from lana.config import ConfigError, DEFAULT_ROLES, LanaConfig, load_lana_config
from tests.conftest import write_config_dir

REPO_ROOT = Path(__file__).resolve().parents[1]
SHIPPED_CONFIG_DIR = REPO_ROOT / ".agent-data" / "config"


def shipped_json(name):
  return json.loads((SHIPPED_CONFIG_DIR / name).read_text(encoding="utf-8"))


# TC-01: valid config + registry -> roles resolved with provider params
def test_tc01_valid_config_resolves_roles(workspace, clean_key_env):
  app = load_lana_config(workspace)
  generator, summarizer = app.roles["generator"], app.roles["summarizer"]
  assert generator.provider == "anthropic" and generator.method == "thinking"
  assert generator.params == {"thinking_budget": 10000}  # 0.1 x 100000 (medium)
  assert generator.max_input == 200000 and generator.max_output == 16384
  assert summarizer.provider == "openai" and summarizer.method == "temperature"
  assert summarizer.params == {"temperature": 0.4}  # 0.2 x 2.0 (low)
  assert app.keys == {"anthropic": "sk-test-anthropic", "openai": "sk-test-openai"}


# TC-02: disabled model (EC-14) -> ConfigError names model, role, file
def test_tc02_disabled_model_names_model_role_file(tmp_path, clean_key_env):
  write_config_dir(tmp_path, lana_overrides={"roles": {"generator": {"model_id": "gpt-5.5-pro", "effort": "medium"}}})
  with pytest.raises(ConfigError) as error: load_lana_config(tmp_path)
  message = str(error.value)
  assert "gpt-5.5-pro" in message and "generator" in message and "model-registry.json" in message and "HINT:" in message


def test_tc02b_unknown_model_names_model_role_file(tmp_path, clean_key_env):
  write_config_dir(tmp_path, lana_overrides={"roles": {"generator": {"model_id": "no-such-model", "effort": "low"}}})
  with pytest.raises(ConfigError) as error: load_lana_config(tmp_path)
  assert "no-such-model" in str(error.value) and "model-registry.json" in str(error.value)


# TC-03: missing key -> error; env var wins over key file
def test_tc03_missing_key_errors_and_env_wins(tmp_path, clean_key_env, monkeypatch):
  write_config_dir(tmp_path, key_lines=("ANTHROPIC_API_KEY=file-anthropic",))
  with pytest.raises(ConfigError) as error: load_lana_config(tmp_path)
  assert "OPENAI_API_KEY" in str(error.value) and ".api-keys.txt" in str(error.value)
  monkeypatch.setenv("OPENAI_API_KEY", "env-openai")
  monkeypatch.setenv("ANTHROPIC_API_KEY", "env-anthropic")
  app = load_lana_config(tmp_path)
  assert app.keys["openai"] == "env-openai"
  assert app.keys["anthropic"] == "env-anthropic"  # env wins over file entry


def test_tc03b_require_keys_false_skips_resolution(tmp_path, clean_key_env):
  write_config_dir(tmp_path, key_lines=None)
  app = load_lana_config(tmp_path, require_keys=False)
  assert app.keys == {}


# TC-04: effort translation per provider method
def test_tc04_effort_translation_per_method(tmp_path, clean_key_env):
  write_config_dir(tmp_path, lana_overrides={"roles": {
    "generator": {"model_id": "gpt-5.5", "effort": "high"},
    "summarizer": {"model_id": "gpt-4.1-mini", "effort": "high"},
    "websearch": {"model_id": "claude-sonnet-4-5-20250929", "effort": "high"},
  }})
  app = load_lana_config(tmp_path)
  assert app.roles["generator"].params == {"reasoning_effort": "high"}
  assert app.roles["summarizer"].params == {"temperature": 1.0}  # 0.5 x 2.0
  assert app.roles["websearch"].params == {"thinking_budget": 32000}  # 0.32 x 100000


# TC-04c: Z.AI provider resolves with reasoning_effort method and high effort
def test_tc04c_zai_provider_resolves(tmp_path, clean_key_env):
  write_config_dir(tmp_path, lana_overrides={"roles": {
    "generator": {"model_id": "glm-5.2", "effort": "high"},
    "summarizer": {"model_id": "gpt-4.1-mini", "effort": "low"},
    "websearch": {"model_id": "gpt-4.1-mini", "effort": "low"},
  }})
  app = load_lana_config(tmp_path)
  gen = app.roles["generator"]
  assert gen.provider == "zai" and gen.method == "reasoning_effort"
  assert gen.params == {"reasoning_effort": "high"}
  assert gen.max_input == 1000000 and gen.max_output == 16384
  assert app.keys == {"zai": "sk-test-zai", "openai": "sk-test-openai"}


def test_tc04b_unknown_effort_level_rejected(tmp_path, clean_key_env):
  write_config_dir(tmp_path, lana_overrides={"roles": {"generator": {"model_id": "gpt-5.5", "effort": "ultra"}}})
  with pytest.raises(ConfigError) as error: load_lana_config(tmp_path)
  assert "ultra" in str(error.value)


# TC-05: missing pricing entry (EC-24) tolerated at load
def test_tc05_missing_pricing_tolerated(tmp_path, clean_key_env):
  config_dir = write_config_dir(tmp_path)
  pricing = json.loads((config_dir / "model-pricing.json").read_text(encoding="utf-8"))
  del pricing["pricing"]["anthropic"]["claude-sonnet-4-5-20250929"]
  (config_dir / "model-pricing.json").write_text(json.dumps(pricing), encoding="utf-8")
  app = load_lana_config(tmp_path)
  assert app.pricing["anthropic"].get("claude-sonnet-4-5-20250929") is None  # cost.py renders '?'


# TC-06: malformed agent-config.json -> error with line context
def test_tc06_malformed_json_line_context(tmp_path, clean_key_env):
  config_dir = write_config_dir(tmp_path)
  (config_dir / "agent-config.json").write_text('{\n  "roles": {\n  BROKEN\n}\n', encoding="utf-8")
  with pytest.raises(ConfigError) as error: load_lana_config(tmp_path)
  assert "line 3" in str(error.value) and "agent-config.json" in str(error.value)


def test_missing_generator_role_rejected(tmp_path, clean_key_env):
  write_config_dir(tmp_path, lana_overrides={"roles": {"summarizer": {"model_id": "gpt-4.1-mini", "effort": "low"}}})
  with pytest.raises(ConfigError) as error: load_lana_config(tmp_path)
  assert "generator" in str(error.value)


# TC-68: app_dir separation (EC-30, DD-25) - config, agent_folder, data_dir resolve relative
# to app_dir; workspace is separate (used for tool operations only)
def test_tc68_install_root_separation(tmp_path, clean_key_env):
  install_dir = tmp_path / "install"
  workspace_dir = tmp_path / "workspace"
  workspace_dir.mkdir()
  write_config_dir(install_dir)  # config lives in app_dir, NOT workspace
  app = load_lana_config(workspace_dir, app_dir=install_dir)
  # agent_folder and data_dir resolve relative to app_dir
  assert app.agent_folder == (install_dir / ".agent").resolve()
  assert app.data_dir == (install_dir / ".agent-data").resolve()
  # workspace stays as passed (for tool operations)
  assert app.workspace == workspace_dir
  # config_dir is inside app_dir
  assert app.config_dir == install_dir / ".agent-data" / "config"


# LANAAUDIT DD-01: every default role model resolves against the shipped registry, is enabled, and is not deprecated
def test_default_roles_use_no_deprecated_model():
  registry = shipped_json("model-registry.json")
  models = {}
  for model in registry["models"]: models[model["model_id"]] = model
  prefixes = []
  for entry in registry["model_id_startswith"]: prefixes.append(entry["prefix"])
  for role_name, spec in DEFAULT_ROLES.items():
    model_id = spec["model_id"]
    assert model_id in models, f"role '{role_name}' model '{model_id}' is missing from the shipped registry"
    assert models[model_id]["enabled"] is True, f"role '{role_name}' model '{model_id}' is disabled in the shipped registry"
    assert models[model_id]["status"] != "deprecated", f"role '{role_name}' model '{model_id}' is deprecated in the shipped registry"
    matched = False
    for prefix in prefixes:
      if model_id.startswith(prefix): matched = True; break
    assert matched, f"role '{role_name}' model '{model_id}' matches no model_id_startswith prefix"


# LANAAUDIT DD-01: the shipped config ships exactly the code defaults
def test_shipped_agent_config_roles_equal_default_roles():
  assert shipped_json("agent-config.json")["roles"] == DEFAULT_ROLES


# LANAAUDIT DD-02: the rule block limit is 12000 in the code default and in the shipped config
def test_rule_block_max_chars_is_12000():
  assert LanaConfig.model_fields["rule_block_max_chars"].default == 12000
  assert shipped_json("agent-config.json")["rule_block_max_chars"] == 12000
