"""Command safety: ExecutionPolicy, denylist matcher, alias normalization, wrapper detection (LANAAGNT-FR-12, IS-09).

IG-03: a denylist match NEVER runs without interactive approval, regardless of policy or SafeToAutoRun.
Scope: guards against ACCIDENTAL destructive commands - not an adversarial-input defense (NFR-05).
Matching is per segment: a compound command line is split quote-aware and every segment is checked, so a
denylisted command behind `&&`, `;`, `|`, `&`, or a newline still asks (LANAAUDIT RV-002).
"""
import shlex
from dataclasses import dataclass
from pathlib import Path

SHELL_WRAPPERS = ("pwsh", "powershell", "cmd", "bash")
WRAPPER_EXECUTION_FLAGS = ("-command", "-c", "/c")
HIDDEN_COMMAND_TOKENS = ("invoke-expression", "iex", "start-process")
HARD_SEPARATORS = ("&&", "||", "|", "|&")
PROTECTED_KEY_FILE_NAME = ".api-keys.txt"  # LANAAUDIT RV-004: never readable through a file tool

# LANAAUDIT NEW-01: the shipped denylist; a fresh zero-setup config carries the same list
DEFAULT_COMMAND_DENYLIST = ["rm", "del", "rmdir", "erase", "ri", "Remove-Item", "Move-Item", "format", "kill", "pkill", "Stop-Process", "shutdown", "git push --force"]


# LANAAUDIT NEW-01: a fresh config gets its own copy, so a caller cannot mutate the shared constant
def default_command_denylist() -> list[str]:
  return list(DEFAULT_COMMAND_DENYLIST)


@dataclass
class Decision:
  action: str  # RUN | ASK
  reason: str


# First whitespace-delimited token, path and quotes stripped, casefolded (FR-12 matching rules)
def first_token(command_line: str) -> str:
  stripped = command_line.strip()
  if not stripped: return ""
  try:
    tokens = shlex.split(stripped, posix=False)
  except ValueError:
    tokens = stripped.split()
  token = tokens[0].strip("\"'") if tokens else ""
  token = token.replace("\\", "/").rsplit("/", 1)[-1]  # strip path
  if token.lower().endswith(".exe"): token = token[:-4]
  return token.casefold()


def is_wrapper_invocation(command_line: str) -> bool:
  if first_token(command_line) not in SHELL_WRAPPERS: return False
  lowered = command_line.casefold()
  # EC-33: match flag as a whitespace-delimited word, flag at end of line, or flag immediately before a quote
  words = lowered.split()
  for flag in WRAPPER_EXECUTION_FLAGS:
    if flag in words: return True  # flag as a standalone word (handles any casing)
    if lowered.rstrip().endswith(f" {flag}"): return True  # flag at end of line with trailing spaces
    if f" {flag}\"" in lowered or f" {flag}'" in lowered: return True  # flag immediately before a quote
  return False


# LANAAUDIT RV-002: drop leading NAME=value words (bash env-prefix form) before matching
def strip_env_prefix(segment: str) -> str:
  words = segment.split()
  index = 0
  while index < len(words) and "=" in words[index]:
    name = words[index].partition("=")[0]
    if not name or not name.replace("_", "").isalnum(): break
    index += 1
  if index == 0: return segment
  return " ".join(words[index:])


# LANAAUDIT RV-002: quote-aware split on the separator union of PowerShell, cmd, and bash; [] means unparseable
def split_command_segments(command_line: str) -> list[str]:
  segments = []
  current = []
  quote = ""
  last_separator = ""
  index = 0
  length = len(command_line)
  while index < length:
    char = command_line[index]
    if quote:
      current.append(char)
      if char == quote:
        if index + 1 < length and command_line[index + 1] == quote:  # doubled quote stays inside the string
          current.append(quote)
          index += 2
          continue
        quote = ""
      index += 1
      continue
    if char in ("'", '"'):
      quote = char
      current.append(char)
      index += 1
      continue
    if char in ("\n", "\r") or char == ";":
      segments.append("".join(current))
      current = []
      last_separator = char
      index += 1
      continue
    if char == "&":
      if index + 1 < length and command_line[index + 1] == "&":
        segments.append("".join(current))
        current = []
        last_separator = "&&"
        index += 2
        continue
      if index + 1 < length and command_line[index + 1] == ">":  # &>out redirection, not a separator
        current.append(char)
        index += 1
        continue
      if current and current[-1] == ">" and index + 1 < length and command_line[index + 1].isdigit():  # 2>&1 redirection
        current.append(char)
        index += 1
        continue
      segments.append("".join(current))
      current = []
      last_separator = "&"
      index += 1
      continue
    if char == "|":
      if index + 1 < length and command_line[index + 1] in ("|", "&"):
        segments.append("".join(current))
        current = []
        last_separator = command_line[index:index + 2]
        index += 2
        continue
      segments.append("".join(current))
      current = []
      last_separator = "|"
      index += 1
      continue
    current.append(char)
    if not char.isspace(): last_separator = ""
    index += 1
  if quote: return []  # unterminated quote: unparseable
  if last_separator in HARD_SEPARATORS and not "".join(current).strip(): return []  # trailing &&, ||, |, |&: unparseable
  segments.append("".join(current))
  retVal = []
  for segment in segments:
    stripped = segment.strip()
    if stripped: retVal.append(stripped)
  return retVal


# LANAAUDIT RV-002: constructs whose inner command a text scan cannot read
def has_hidden_command(command_line: str) -> bool:
  quote = ""
  index = 0
  length = len(command_line)
  while index < length:
    char = command_line[index]
    if quote:
      if char == quote:
        if index + 1 < length and command_line[index + 1] == quote:
          index += 2
          continue
        quote = ""
      index += 1
      continue
    if char in ("'", '"'):
      quote = char
      index += 1
      continue
    if char == "$" and index + 1 < length and command_line[index + 1] == "(": return True
    if char == "`": return True
    if char in ("{", "}"): return True
    if command_line.startswith("--%", index): return True
    index += 1
  for word in command_line.casefold().split():
    if word == "-encodedcommand": return True
  return first_token(command_line) in HIDDEN_COMMAND_TOKENS


# Denylist match on one segment: single-token entries match the first token; multi-token entries prefix-match the segment
def segment_matches_denylist(segment: str, denylist: list[str]) -> bool:
  normalized = strip_env_prefix(segment)
  token = first_token(normalized)
  lowered_segment = normalized.strip().casefold()
  for entry in denylist:
    entry_folded = entry.strip().casefold()
    if " " in entry_folded:
      if lowered_segment.startswith(entry_folded): return True
    elif token == entry_folded: return True
  return False


# Denylist match: every segment of the command line is checked (LANAAUDIT RV-002)
def matches_denylist(command_line: str, denylist: list[str]) -> bool:
  for segment in split_command_segments(command_line):
    if segment_matches_denylist(segment, denylist): return True
  return False


def classify(command_line: str, policy: str, denylist: list[str], safe_to_auto_run: bool = False) -> Decision:
  """
  Decide RUN or ASK for a command (FR-12 policy matrix).

  └── 1. denylist match in any segment -> ASK always (IG-03, un-bypassable)
  └── 2. manual -> ASK
  └── 3. unparseable line, hidden command, or shell wrapper -> ASK in auto and turbo (inner command never parsed)
  └── 4. auto -> RUN only with SafeToAutoRun | turbo -> RUN
  """
  segments = split_command_segments(command_line)
  for segment in segments:
    if segment_matches_denylist(segment, denylist): return Decision("ASK", f"denylist match on '{first_token(strip_env_prefix(segment))}'")
  if policy == "manual": return Decision("ASK", "policy manual: every command requires approval")
  if command_line.strip() and not segments: return Decision("ASK", "unparseable command line: segments cannot be determined")
  if has_hidden_command(command_line): return Decision("ASK", "hidden command: inner command is not parsed")
  if is_wrapper_invocation(command_line): return Decision("ASK", "shell wrapper invocation: inner command is not parsed")
  if policy == "auto":
    if safe_to_auto_run: return Decision("RUN", "policy auto + SafeToAutoRun")
    return Decision("ASK", "policy auto: model did not mark the command SafeToAutoRun")
  if policy == "turbo": return Decision("RUN", "policy turbo")
  return Decision("ASK", f"unknown policy '{policy}' - defaulting to approval")


# write_to_file/edit outside the workspace root requires approval regardless of policy (FR-12, TC-31)
def write_needs_approval(target_path: str | Path, workspace: Path) -> bool:
  try:
    Path(target_path).resolve().relative_to(Path(workspace).resolve())
    return False
  except ValueError:
    return True


# LANAAUDIT RV-004: the key file is never readable; config and agent folder paths always ask for a write
def protected_path_verdict(target_path: str | Path, config_dir: str | Path, agent_folder: str | Path) -> str:
  try:
    resolved = Path(target_path).resolve()
    config_root = Path(config_dir).resolve()
    agent_root = Path(agent_folder).resolve()
  except (OSError, ValueError):
    return "none"
  if resolved.parent == config_root and resolved.name.casefold() == PROTECTED_KEY_FILE_NAME: return "deny_read"
  for root in (config_root, agent_root):
    try:
      resolved.relative_to(root)
      return "ask_write"
    except ValueError:
      continue
  return "none"
