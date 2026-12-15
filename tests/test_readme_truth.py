"""LANAAUDIT RV-005: README claims that the code and the shipped registry can verify."""
import json, re
from pathlib import Path
from lana.config import DEFAULT_ROLES, LanaConfig
from lana.tools import ToolRegistry

REPO_ROOT = Path(__file__).resolve().parents[1]
README_PATH = REPO_ROOT / "README.md"
CONFIG_DIR = REPO_ROOT / ".agent-data" / "config"
PROVIDER_DISPLAY = {"openai": "OpenAI", "anthropic": "Anthropic", "zai": "Z.AI"}


def readme_text():
  return README_PATH.read_text(encoding="utf-8")


def readme_prose():
  return re.sub(r"```.*?```", "", readme_text(), flags=re.S)  # fenced blocks carry backticks that would shift inline pairing


def registry_models():
  registry = json.loads((CONFIG_DIR / "model-registry.json").read_text(encoding="utf-8"))
  models = {}
  for model in registry["models"]: models[model["model_id"]] = model
  return models


# Every backticked README token that is a registry model id must be enabled
def test_readme_model_ids_are_enabled():
  models = registry_models()
  checked = 0
  for token in re.findall(r"`([^`]+)`", readme_prose()):
    if token not in models: continue
    checked += 1
    assert models[token]["enabled"] is True, f"README names model '{token}' which is disabled in the shipped registry"
  assert checked > 0, "README names no registry model id - the guard would be vacuous"


# The stated tool count must equal the count the default flag registers
def test_readme_tool_count_matches_default_flag():
  unified = LanaConfig.model_fields["unified_file_search_tool"].default
  expected = len(ToolRegistry(os_name="windows", shell="pwsh", unified_file_search_tool=unified).definitions)
  match = re.search(r"(\d+) built-in tools", readme_prose())
  assert match is not None, "README states no built-in tool count"
  assert int(match.group(1)) == expected, f"README states {match.group(1)} built-in tools, the default flag registers {expected}"


# The Requirements line must name every provider the default roles need
def test_readme_key_requirement_names_every_default_provider():
  models = registry_models()
  match = re.search(r"\*\*Requirements\*\*: (.+)", readme_prose())
  assert match is not None, "README has no Requirements line"
  requirement = match.group(1)
  for role_name, spec in DEFAULT_ROLES.items():
    provider = models[spec["model_id"]]["provider"]
    display = PROVIDER_DISPLAY.get(provider, provider)
    assert display in requirement, f"Requirements line does not name '{display}' required by default role '{role_name}'"


# The Choosing Models example must show the shipped defaults
def test_readme_example_roles_match_default_roles():
  block = re.search(r"```json\n(.*?)```", readme_text(), re.S)
  assert block is not None, "README has no JSON example"
  example = json.loads(block.group(1))
  assert example["roles"] == DEFAULT_ROLES, f"README example roles {example['roles']} differ from DEFAULT_ROLES {DEFAULT_ROLES}"
