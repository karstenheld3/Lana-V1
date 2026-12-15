#!/usr/bin/env python3
"""
test-call-llm.py - Test all models with various parameter combinations.

Usage:
  python test-call-llm.py --keys-file path/to/keys.txt
  python test-call-llm.py --keys-file path/to/keys.txt --provider openai
  python test-call-llm.py --keys-file path/to/keys.txt --model gpt-5.4
"""

import sys, os, json, argparse, subprocess
from pathlib import Path
from datetime import datetime

# Test prompt - minimal tokens
TEST_PROMPT = "What is 2+2? Answer in one word."

# Test configurations: (model, effort_level, output_length, verbosity, expected_method)
# Only test models that are enabled and available in registry
# Keep output_length=none to minimize tokens, we just want crash detection
OPENAI_TESTS = [
  # Temperature models - basic + output-length variations
  ("gpt-4o-mini", "none", "none", None, "temperature"),
  ("gpt-4o-mini", "medium", "low", None, "temperature"),
  ("gpt-4o-mini", "high", "medium", None, "temperature"),
  ("gpt-4o", "low", "none", None, "temperature"),
  ("gpt-4.1", "medium", "none", None, "temperature"),
    
  # Reasoning models - gpt-5 family (no none support)
  ("gpt-5", "minimal", "none", None, "reasoning_effort"),
  ("gpt-5", "high", "low", None, "reasoning_effort"),
  ("gpt-5-mini", "minimal", "none", None, "reasoning_effort"),
  ("gpt-5-mini", "high", "none", None, "reasoning_effort"),
  ("gpt-5-nano", "minimal", "none", None, "reasoning_effort"),
  ("gpt-5-nano", "high", "low", None, "reasoning_effort"),
    
  # Reasoning models - gpt-5.x (supports none, no minimal) + verbosity tests
  ("gpt-5.1", "none", "none", None, "reasoning_effort"),
  ("gpt-5.1", "high", "low", None, "reasoning_effort"),
  ("gpt-5.2", "none", "none", None, "reasoning_effort"),
  ("gpt-5.2", "high", "none", None, "reasoning_effort"),
  ("gpt-5.2", "xhigh", "low", None, "reasoning_effort"),
  ("gpt-5.4", "none", "none", None, "reasoning_effort"),
  ("gpt-5.4", "none", "none", "low", "reasoning_effort"),      # verbosity test
  ("gpt-5.4", "none", "none", "medium", "reasoning_effort"),   # verbosity test
  ("gpt-5.4", "none", "none", "high", "reasoning_effort"),     # verbosity test
  ("gpt-5.4", "low", "none", None, "reasoning_effort"),
  ("gpt-5.4", "high", "low", None, "reasoning_effort"),
  ("gpt-5.4", "xhigh", "none", None, "reasoning_effort"),
    
  # Reasoning models - gpt-5.5 family
  ("gpt-5.5", "none", "none", None, "reasoning_effort"),
  ("gpt-5.5", "low", "none", None, "reasoning_effort"),
  ("gpt-5.5", "high", "none", None, "reasoning_effort"),
  ("gpt-5.5-pro", "high", "none", None, "reasoning_effort"),
    
  # Reasoning models - gpt-5.6 family (Sol, Terra, Luna)
  ("gpt-5.6-sol", "none", "none", None, "reasoning_effort"),
  ("gpt-5.6-sol", "high", "none", None, "reasoning_effort"),
  ("gpt-5.6-terra", "none", "none", None, "reasoning_effort"),
  ("gpt-5.6-terra", "high", "none", None, "reasoning_effort"),
  ("gpt-5.6-luna", "none", "none", None, "reasoning_effort"),
  ("gpt-5.6-luna", "high", "none", None, "reasoning_effort"),

  # Reasoning models - gpt-6 / gpt-6.1 family
  ("gpt-6.1-sol", "low", "none", None, "reasoning_effort"),
  ("gpt-6.1-terra", "low", "none", None, "reasoning_effort"),
  ("gpt-6-sol", "low", "none", None, "reasoning_effort"),
  ("gpt-6-luna", "low", "none", None, "reasoning_effort"),

  # Reasoning models - gpt-6.2 family (NEW 2026-11-18)
  ("gpt-6.2-astra", "low", "none", None, "reasoning_effort"),
  ("gpt-6.2-astra", "high", "none", None, "reasoning_effort"),
  ("gpt-6.2-sol", "low", "none", None, "reasoning_effort"),
  ("gpt-6.2-sol", "high", "none", None, "reasoning_effort"),
  ("gpt-6.2-astra-law", "low", "none", None, "reasoning_effort"),

  # Reasoning models - gpt-6.3 family (NEW 2026-12-10)
  ("gpt-6.3-astra", "low", "none", None, "reasoning_effort"),
]

ANTHROPIC_TESTS = [
  # Temperature models + output-length variations
  ("claude-haiku-4-5-20251001", "low", "none", None, "temperature"),
  ("claude-haiku-4-5-20251001", "medium", "low", None, "temperature"),
  ("claude-haiku-4-5-20251001", "high", "medium", None, "temperature"),
    
  # Thinking models (use low/medium to avoid streaming requirement)
  ("claude-sonnet-4-5-20250929", "low", "none", None, "thinking"),
  ("claude-sonnet-4-5-20250929", "medium", "low", None, "thinking"),
    
  # Reasoning effort models (adaptive thinking via model registry)
  ("claude-opus-4-7", "none", "none", None, "reasoning_effort"),
  ("claude-opus-4-7", "minimal", "none", None, "reasoning_effort"),
  ("claude-opus-4-7", "low", "none", None, "reasoning_effort"),
  ("claude-opus-4-7", "medium", "none", None, "reasoning_effort"),
  ("claude-opus-4-7", "high", "none", None, "reasoning_effort"),
  ("claude-opus-4-7", "xhigh", "none", None, "reasoning_effort"),
    
  # Adaptive thinking models - claude-opus-4-8 (all effort levels)
  ("claude-opus-4-8", "low", "none", None, "reasoning_effort"),
  ("claude-opus-4-8", "medium", "none", None, "reasoning_effort"),
  ("claude-opus-4-8", "high", "none", None, "reasoning_effort"),
  ("claude-opus-4-8", "xhigh", "none", None, "reasoning_effort"),
  ("claude-opus-4-8", "max", "none", None, "reasoning_effort"),

  # Adaptive thinking models - Claude 5.5 / 5.1 family
  ("claude-fable-5-2", "low", "none", None, "reasoning_effort"),
  ("claude-fable-5-1", "low", "none", None, "reasoning_effort"),
  ("claude-opus-5-5", "low", "none", None, "reasoning_effort"),
  ("claude-sonnet-5-5", "low", "none", None, "reasoning_effort"),
  ("claude-haiku-5-5", "low", "none", None, "reasoning_effort"),
]

# Fallback tests - verify fallback mapping works
FALLBACK_TESTS = [
  ("gpt-5-mini", "none", "none", None, "reasoning_effort"),  # none -> minimal
  ("gpt-5.4", "minimal", "none", None, "reasoning_effort"),   # minimal -> low
  ("gpt-5.2", "minimal", "none", None, "reasoning_effort"),   # minimal -> low
]

ZAI_TESTS = [
  # reasoning_effort method (Z.AI: reasoning_effort + thinking via extra_body)
  ("glm-5.2", "high", "none", None, "reasoning_effort"),       # 7 effort levels
  ("glm-5.3", "low", "none", None, "reasoning_effort"),        # limited: low/high/max only
  ("glm-5.3-flash", "low", "none", None, "reasoning_effort"),  # limited: low/high/max only
  ("glm-5.3-flashx", "low", "none", None, "reasoning_effort"), # limited: low/high/max only
  # thinking method (Z.AI: thinking enabled/disabled via extra_body)
  ("glm-4.7-flash", "medium", "none", None, "reasoning_effort"), # free model, thinking enabled
  ("glm-4.5-flash", "medium", "none", None, "reasoning_effort"), # free model, thinking enabled
  ("glm-4.5", "high", "none", None, "reasoning_effort"),        # standard thinking model
  # NEW 2026-12-10
  ("glm-5.4", "high", "none", None, "reasoning_effort"),
]

GOOGLE_TESTS = [
  ("gemini-4-carbon", "low", "none", None, "reasoning_effort"),
  ("gemini-3.8-flash", "low", "none", None, "reasoning_effort"),
  ("gemini-3.8-flash", "medium", "none", None, "reasoning_effort"),
  ("gemini-3.8-flash", "high", "none", None, "reasoning_effort"),
  ("gemini-3.6-flash", "minimal", "none", None, "reasoning_effort"),
  ("gemini-3.6-flash", "low", "none", None, "reasoning_effort"),
  ("gemini-3.5-flash-lite", "low", "none", None, "reasoning_effort"),
  ("gemini-3.1-flash-lite", "low", "none", None, "reasoning_effort"),
  ("gemini-3-flash-preview", "low", "none", None, "reasoning_effort"),
  # NEW 2026-12-10
  ("gemini-4-hydrogen", "low", "none", None, "reasoning_effort"),
]

XAI_TESTS = [
  ("grok-4.7", "low", "none", None, "reasoning_effort"),
  ("grok-4.7", "high", "none", None, "reasoning_effort"),
  ("grok-4.6", "low", "none", None, "reasoning_effort"),
  ("grok-4.5", "low", "none", None, "reasoning_effort"),
]

DEEPSEEK_TESTS = [
  ("deepseek-flash", "low", "none", None, "reasoning_effort"),
  ("deepseek-flash", "max", "none", None, "reasoning_effort"),
  ("deepseek-v4-pro", "low", "none", None, "reasoning_effort"),
]

MOONSHOT_TESTS = [
  ("kimi-k3.1-pro", "low", "none", None, "reasoning_effort"),
  ("kimi-k3.1-pro", "max", "none", None, "reasoning_effort"),
  ("kimi-k3", "low", "none", None, "reasoning_effort"),
  ("kimi-k2.6", "low", "none", None, "thinking"),
  ("kimi-k2.6", "high", "none", None, "thinking"),
]

def get_script_dir() -> Path:
  return Path(__file__).parent

def create_test_prompt_file(script_dir: Path) -> Path:
  prompt_file = script_dir / f"_test_auto_{os.getpid()}.md"
  prompt_file.write_text(TEST_PROMPT, encoding='utf-8')
  return prompt_file

def cleanup_test_prompt_file(prompt_file: Path):
  if prompt_file.exists():
    prompt_file.unlink()

def run_test(model: str, effort: str, output_len: str, verbosity: str, method: str, keys_file: Path, prompt_file: Path, script_dir: Path) -> dict:
  """Run a single test and return result."""
    
  # Build command based on method
  cmd = [
    sys.executable, str(script_dir / "call-llm.py"),
    "--model", model,
    "--prompt-file", str(prompt_file),
    "--keys-file", str(keys_file),
    "--output-length", output_len
  ]
    
  if method == "temperature":
    cmd.extend(["--temperature", effort])
  else:
    cmd.extend(["--reasoning-effort", effort])
    
  if verbosity:
    cmd.extend(["--verbosity", verbosity])
    
  try:
    result = subprocess.run(
      cmd,
      cwd=str(script_dir),
      capture_output=True,
      encoding='utf-8',
      env={**os.environ, 'PYTHONUTF8': '1'},   # child writes UTF-8 to the pipe instead of the ANSI code page
      timeout=120
    )
        
    success = result.returncode == 0
    output = result.stderr + result.stdout
        
    # Extract token info if successful
    tokens_in = None
    tokens_out = None
    if success and "Tokens:" in output:
      try:
        tokens_line = [l for l in output.split('\n') if 'Tokens:' in l][0]
        parts = tokens_line.split('Tokens:')[1].strip().split()
        tokens_in = int(parts[0])
        tokens_out = int(parts[2])
      except:
        pass
        
    # Check for fallback warning
    fallback = "[WARN]" in output and "falling back" in output
        
    return {
      "success": success,
      "tokens_in": tokens_in,
      "tokens_out": tokens_out,
      "fallback": fallback,
      "error": result.stderr if not success else None
    }
  except subprocess.TimeoutExpired:
    return {"success": False, "error": "Timeout (120s)", "fallback": False}
  except Exception as e:
    return {"success": False, "error": str(e), "fallback": False}

def print_result(index: int, total: int, model: str, effort: str, output_len: str, verbosity: str, method: str, result: dict):
  """Print test result following LOG-SC rules."""
  fallback_note = " (fallback applied)" if result.get("fallback") else ""
    
  # Build descriptive params string using key='value' format (LOG-GN-06)
  if method == "temperature":
    params = f"temperature='{effort}' output_length='{output_len}'"
  else:
    params = f"reasoning_effort='{effort}' output_length='{output_len}'"
  if verbosity:
    params += f" verbosity='{verbosity}'"
    
  if result["success"]:
    tokens_in = result.get('tokens_in', '?')
    tokens_out = result.get('tokens_out', '?')
    # LOG-SC-05: OK. with details
    print(f"[ {index:2} / {total:2} ] Testing model='{model}' {params}...")
    print(f"  OK. {tokens_in} tokens in, {tokens_out} tokens out.{fallback_note}")
  else:
    error = result.get("error", "Unknown error")
    # Extract first line of error for brevity
    error_line = error.split('\n')[0][:80] if error else "Unknown error"
    print(f"[ {index:2} / {total:2} ] Testing model='{model}' {params}...")
    print(f"  FAIL: {error_line}")

def run_tests(tests: list, keys_file: Path, prompt_file: Path, script_dir: Path, provider: str) -> tuple:
  """Run all tests and return (passed, failed) counts."""
  passed = 0
  failed = 0
  total = len(tests)
    
  # LOG-SC-02: Phase header format
  print(f"\n===== {provider.upper()} TESTS ({total} tests) =====")
  print()
    
  for index, (model, effort, output_len, verbosity, method) in enumerate(tests, 1):
    result = run_test(model, effort, output_len, verbosity, method, keys_file, prompt_file, script_dir)
    print_result(index, total, model, effort, output_len, verbosity, method, result)
        
    if result["success"]:
      passed += 1
    else:
      failed += 1
    
  return passed, failed

def parse_args():
  parser = argparse.ArgumentParser(description='Test all LLM models with parameter combinations')
  parser.add_argument('--keys-file', type=Path, required=True, help='Path to API keys file')
  parser.add_argument('--provider', choices=['openai', 'anthropic', 'zai', 'google', 'xai', 'deepseek', 'moonshot', 'all'], default='all',
            help='Provider to test (default: all)')
  parser.add_argument('--model', type=str, help='Test specific model only')
  parser.add_argument('--include-fallback', action='store_true', help='Include fallback tests')
  return parser.parse_args()

def main():
  args = parse_args()
  script_dir = get_script_dir()
    
  if not args.keys_file.exists():
    print(f"ERROR: Keys file not found: '{args.keys_file}'", file=sys.stderr)
    sys.exit(1)
    
  # Create test prompt file
  prompt_file = create_test_prompt_file(script_dir)
    
  try:
    # LOG-SC-02: 100-char START header
    header = "START: LLM MODEL TEST SUITE"
    pad = (100 - len(header) - 2) // 2
    print(f"\n{'=' * pad} {header} {'=' * pad}")
    print(f"Testing API parameter combinations for crash detection.")
    print()
        
    total_passed = 0
    total_failed = 0
        
    # Filter tests if specific model requested
    openai_tests = OPENAI_TESTS
    anthropic_tests = ANTHROPIC_TESTS
    fallback_tests = FALLBACK_TESTS if args.include_fallback else []
        
    if args.model:
      openai_tests = [t for t in OPENAI_TESTS if t[0] == args.model]
      anthropic_tests = [t for t in ANTHROPIC_TESTS if t[0] == args.model]
      zai_tests = [t for t in ZAI_TESTS if t[0] == args.model]
      google_tests = [t for t in GOOGLE_TESTS if t[0] == args.model]
      xai_tests = [t for t in XAI_TESTS if t[0] == args.model]
      deepseek_tests = [t for t in DEEPSEEK_TESTS if t[0] == args.model]
      moonshot_tests = [t for t in MOONSHOT_TESTS if t[0] == args.model]
      fallback_tests = [t for t in FALLBACK_TESTS if t[0] == args.model]
    else:
      zai_tests = ZAI_TESTS
      google_tests = GOOGLE_TESTS
      xai_tests = XAI_TESTS
      deepseek_tests = DEEPSEEK_TESTS
      moonshot_tests = MOONSHOT_TESTS
        
    # Run OpenAI tests
    if args.provider in ['openai', 'all'] and openai_tests:
      passed, failed = run_tests(openai_tests, args.keys_file, prompt_file, script_dir, "OpenAI")
      total_passed += passed
      total_failed += failed
        
    # Run Anthropic tests
    if args.provider in ['anthropic', 'all'] and anthropic_tests:
      passed, failed = run_tests(anthropic_tests, args.keys_file, prompt_file, script_dir, "Anthropic")
      total_passed += passed
      total_failed += failed
    
    # Run Z.AI tests
    if args.provider in ['zai', 'all'] and zai_tests:
      passed, failed = run_tests(zai_tests, args.keys_file, prompt_file, script_dir, "Z.AI")
      total_passed += passed
      total_failed += failed

    # Run Google Gemini tests
    if args.provider in ['google', 'all'] and google_tests:
      passed, failed = run_tests(google_tests, args.keys_file, prompt_file, script_dir, "Google")
      total_passed += passed
      total_failed += failed

    # Run xAI tests (only in --provider xai or --model mode unless XAI_API_KEY present)
    keys_text = args.keys_file.read_text(encoding='utf-8')
    has_xai_key = 'XAI_API_KEY=' in keys_text
    if (args.provider == 'xai' or (args.provider == 'all' and (has_xai_key or args.model))) and xai_tests:
      passed, failed = run_tests(xai_tests, args.keys_file, prompt_file, script_dir, "xAI")
      total_passed += passed
      total_failed += failed

    # Run DeepSeek and Moonshot tests (only in --provider mode, --model mode, or when the key is present)
    has_deepseek_key = 'DEEPSEEK_API_KEY=' in keys_text
    if (args.provider == 'deepseek' or (args.provider == 'all' and (has_deepseek_key or args.model))) and deepseek_tests:
      passed, failed = run_tests(deepseek_tests, args.keys_file, prompt_file, script_dir, "DeepSeek")
      total_passed += passed
      total_failed += failed
    has_moonshot_key = 'MOONSHOT_API_KEY=' in keys_text
    if (args.provider == 'moonshot' or (args.provider == 'all' and (has_moonshot_key or args.model))) and moonshot_tests:
      passed, failed = run_tests(moonshot_tests, args.keys_file, prompt_file, script_dir, "Moonshot")
      total_passed += passed
      total_failed += failed
        
    # Run fallback tests
    if fallback_tests:
      passed, failed = run_tests(fallback_tests, args.keys_file, prompt_file, script_dir, "Fallback")
      total_passed += passed
      total_failed += failed
        
    # LOG-SC-07: Summary with counts and result
    total_tests = total_passed + total_failed
    print(f"\n===== TEST SUITE COMPLETE =====")
    print(f"OK: {total_passed}, FAIL: {total_failed}")
    print()
        
    # Final result line (LOG-SC-07)
    if total_failed == 0:
      result_str = "PASSED"
    else:
      result_str = "FAILED"
    print(f"RESULT: {result_str}")
        
    # LOG-SC-02: 100-char END footer
    footer = "END: LLM MODEL TEST SUITE"
    pad = (100 - len(footer) - 2) // 2
    print(f"{'=' * pad} {footer} {'=' * pad}")
        
    sys.exit(0 if total_failed == 0 else 1)
        
  finally:
    cleanup_test_prompt_file(prompt_file)

if __name__ == '__main__':
  main()
