"""Edit tool executors with ReadLedger gate: edit, multi_edit, write_to_file (LANAAGNT-FR-11, IS-08)."""
from pathlib import Path
from lana.tools import ToolContext, ToolError
from lana.tools.file_tools import normalize


# Read gate (EC-07/08): file must have been read this session and be unmodified since (mtime check); raises on violation
def enforce_read_gate(path: Path, context: ToolContext) -> None:
  key = normalize(path)
  if key not in context.read_ledger:
    raise ToolError(f"Cannot edit '{path}': the file was not read in this session. Read it with read_file first (edit gate, FR-11).")
  if path.stat().st_mtime > context.read_ledger[key]:
    raise ToolError(f"Cannot edit '{path}': the file was modified externally after the last read. Re-read it with read_file first (edit gate, FR-11).")


# Update ledger to post-edit state so Lana's own edits pass the gate (RF-10)
def update_ledger(path: Path, context: ToolContext) -> None:
  context.read_ledger[normalize(path)] = path.stat().st_mtime


# LANAAUDIT RV-009: read without newline translation so the file's line endings survive the edit
def read_preserving_newlines(path: Path) -> str:
  with path.open("r", encoding="utf-8", newline="") as handle:
    return handle.read()


# The line ending that dominates the file; LF when the file has none or a tie
def dominant_line_ending(text: str) -> str:
  crlf_count = text.count("\r\n")
  lf_count = text.count("\n") - crlf_count
  return "\r\n" if crlf_count > lf_count else "\n"


# Rewrite every line break in a caller-supplied string to the file's line ending
def to_line_ending(text: str, line_ending: str) -> str:
  return text.replace("\r\n", "\n").replace("\n", line_ending)


# Apply one replacement to text; raises ToolError on gate violations (EC-09)
def apply_replacement(text: str, old_string: str, new_string: str, replace_all: bool, path: Path) -> str:
  if old_string == new_string: raise ToolError(f"Edit rejected for '{path}': old_string and new_string are identical (no-op).")
  occurrences = text.count(old_string)
  if occurrences == 0: raise ToolError(f"Edit failed for '{path}': old_string not found in file.")
  if occurrences > 1 and not replace_all: raise ToolError(f"Edit failed for '{path}': old_string occurs {occurrences} times. Provide more context to make it unique or set replace_all.")
  if replace_all: return text.replace(old_string, new_string)
  return text.replace(old_string, new_string, 1)


def execute_edit(args: dict, context: ToolContext) -> str:
  path = Path(args["file_path"])
  if not path.exists(): raise ToolError(f"File not found: '{path}'")
  enforce_read_gate(path, context)
  text = read_preserving_newlines(path)
  line_ending = dominant_line_ending(text)
  old_string = to_line_ending(args["old_string"], line_ending)
  new_string = to_line_ending(args["new_string"], line_ending)
  updated = apply_replacement(text, old_string, new_string, args.get("replace_all", False), path)
  path.write_text(updated, encoding="utf-8", newline="")
  update_ledger(path, context)
  return f"Edit applied to '{path}'."


def execute_multi_edit(args: dict, context: ToolContext) -> str:
  path = Path(args["file_path"])
  if not path.exists(): raise ToolError(f"File not found: '{path}'")
  enforce_read_gate(path, context)
  text = read_preserving_newlines(path)
  line_ending = dominant_line_ending(text)
  updated = text
  for index, edit_item in enumerate(args["edits"], start=1):  # atomic: all in memory, write once (TC-21)
    try:
      old_string = to_line_ending(edit_item["old_string"], line_ending)
      new_string = to_line_ending(edit_item["new_string"], line_ending)
      updated = apply_replacement(updated, old_string, new_string, edit_item.get("replace_all", False), path)
    except ToolError as error:
      raise ToolError(f"multi_edit failed at edit {index} of {len(args['edits'])}; no changes were applied. {error}") from None
  path.write_text(updated, encoding="utf-8", newline="")
  update_ledger(path, context)
  count = len(args["edits"])
  return f"{count} edit" + ("s" if count != 1 else "") + f" applied to '{path}'."


def execute_write_to_file(args: dict, context: ToolContext) -> str:
  path = Path(args["TargetFile"])
  if path.exists(): raise ToolError(f"Cannot create '{path}': the file already exists. Use edit or multi_edit to modify existing files.")
  path.parent.mkdir(parents=True, exist_ok=True)
  content = "" if args.get("EmptyFile") else args["CodeContent"]
  path.write_text(content, encoding="utf-8", newline="")
  update_ledger(path, context)
  return f"Created '{path}' ({len(content)} chars)."
