"""translation.py - Deterministic translation preparation and checks.

Subcommands:
  prepare  - detect input, extract PDF text, split into chunks, write settings
  check    - run automated translation quality checks

Usage:
  python translation.py prepare --input report.md --lang DE --working-folder .
  python translation.py check --input report.md --lang DE --working-folder .
"""

import argparse, os, re, subprocess, sys
from pathlib import Path

MAX_CHUNK_TOKENS = 5000
MIN_CHARS_PER_PAGE = 200
POPPLER_TIMEOUT_SECONDS = 60

INDENT = '  '
UNKNOWN = '[UNKNOWN]'


def format_value(value) -> str:
  if isinstance(value, bool):
    return 'true' if value else 'false'
  if isinstance(value, (int, float)):
    return str(value)
  if value is None:
    return UNKNOWN
  text = str(value).replace("'", "''")
  return f"'{text}'"


def format_props(**props) -> str:
  if not props:
    return ''
  return ' '.join(f"{k}={format_value(v)}" for k, v in props.items())


def emit_mode(name: str, reason: str):
  print(f"MODE: {name} (reason={format_value(reason)})", flush=True)


def emit_guard(name: str, ok: bool, **props):
  props_str = format_props(**props)
  if ok:
    print(f"GUARD: {name} OK.{(' ' + props_str) if props_str else ''}", flush=True)
  else:
    print(f"GUARD: {name} FAIL: {props_str}", flush=True)


def emit_data(name: str, **props):
  print(f"DATA: {name} {format_props(**props)}", flush=True)


def emit_result(failed_count: int, output: str | None = None):
  if failed_count == 0:
    print(f"RESULT: PASSED{(' (output=' + format_value(output) + ')') if output is not None else ''}", flush=True)
  else:
    print(f"RESULT: FAILED (guards_failed={failed_count})", flush=True)


def log_msg(text: str, level: int = 0):
  prefix = INDENT * level
  print(f"{prefix}{text}", file=sys.stderr, flush=True)


def get_script_dir() -> Path:
  return Path(__file__).resolve().parent


def get_poppler_folder() -> Path:
  script_dir = get_script_dir()
  candidates = [
    script_dir.parent.parent.parent / 'poppler' / 'Library' / 'bin',
    script_dir.parent.parent / '.tools' / 'poppler' / 'Library' / 'bin',
  ]
  for c in candidates:
    if c.exists():
      return c
  return candidates[0]


def detect_input(path: Path) -> dict:
  """Detect input type and return mode info."""
  if not path.exists():
    return {'mode': 'missing', 'reason': 'missing', 'format': None, 'source_path': str(path)}
  if path.is_dir():
    files = [f for f in path.iterdir() if f.is_file() and f.suffix.lower() in {'.md', '.pdf', '.srt'}]
    return {'mode': 'folder', 'reason': 'folder', 'format': 'folder', 'source_path': str(path), 'files': [str(f) for f in files]}
  suffix = path.suffix.lower()
  if suffix == '.pdf':
    return {'mode': 'file', 'reason': 'pdf', 'format': 'pdf', 'source_path': str(path)}
  if suffix == '.srt':
    return {'mode': 'file', 'reason': 'srt', 'format': 'srt', 'source_path': str(path)}
  return {'mode': 'file', 'reason': 'md', 'format': 'md', 'source_path': str(path)}


def extract_pdf_text(pdf_path: Path, work_folder: Path, poppler_folder: Path) -> tuple[int, Path]:
  """Extract text from PDF using pdftotext and write source.md."""
  pdftotext = poppler_folder / 'pdftotext.exe' if os.name == 'nt' else poppler_folder / 'pdftotext'
  if not pdftotext.exists():
    raise FileNotFoundError(f"pdftotext not found at '{pdftotext}'")
  source_md = work_folder / 'source.md'
  log_msg(f"Extracting text from '{pdf_path.name}' with pdftotext...")
  result = subprocess.run(
    [str(pdftotext), '-layout', str(pdf_path), str(source_md)],
    capture_output=True, text=True, timeout=POPPLER_TIMEOUT_SECONDS
  )
  if result.returncode != 0:
    raise RuntimeError(f"pdftotext failed: {result.stderr[:500]}")
  text = source_md.read_text(encoding='utf-8') if source_md.exists() else ''
  return len(text), source_md


def split_chunks(text: str, chunks_folder: Path, max_tokens: int = MAX_CHUNK_TOKENS) -> list[Path]:
  """Split text into chunk_NNN.md files at headings or blank lines."""
  chunks_folder.mkdir(parents=True, exist_ok=True)
  max_chars = max_tokens * 4
  chunks = []
  current = []
  current_len = 0

  heading_pattern = re.compile(r'^(#{1,6}\s+.*)$', re.MULTILINE)
  parts = heading_pattern.split(text)
  if len(parts) == 1:
    parts = text.split('\n\n')

  for part in parts:
    if not part:
      continue
    part_len = len(part)
    if current and current_len + part_len > max_chars and current_len > 0:
      chunks.append('\n\n'.join(current))
      current = []
      current_len = 0
    current.append(part)
    current_len += part_len

  if current:
    chunks.append('\n\n'.join(current))

  chunk_files = []
  for idx, chunk_text in enumerate(chunks, start=1):
    chunk_file = chunks_folder / f"chunk_{idx:03d}.md"
    chunk_file.write_text(chunk_text.strip() + '\n', encoding='utf-8')
    chunk_files.append(chunk_file)
  return chunk_files


def load_language_defaults(rules_path: Path, lang: str) -> dict:
  """Read per-language defaults from TRANSLATION_RULES.md."""
  defaults = {}
  prefix = f"DEFAULT-{lang.upper()}-"
  if rules_path.exists():
    for line in rules_path.read_text(encoding='utf-8').splitlines():
      line = line.strip()
      if line.startswith(prefix):
        key_value = line[len(prefix):]
        if ':' in key_value:
          key, value = key_value.split(':', 1)
          defaults[key.strip().lower()] = value.strip()
  return defaults


def load_term_pairs(notes_path: Path | None, lang: str) -> dict:
  """Read TRANSLATION_TERM_PAIRS_[LANG] from NOTES.md."""
  pairs = {}
  if not notes_path or not notes_path.exists():
    return pairs
  prefix = f"TRANSLATION_TERM_PAIRS_{lang.upper()}:"
  for line in notes_path.read_text(encoding='utf-8').splitlines():
    line = line.strip()
    if line.startswith(prefix):
      items = line[len(prefix):].strip()
      for pair in items.split('|'):
        if '->' in pair:
          source, target = pair.split('->', 1)
          pairs[source.strip()] = target.strip()
  return pairs


def write_settings(work_folder: Path, lang: str, input_info: dict, rules_path: Path, notes_path: Path | None) -> Path:
  """Write settings.md with defaults and term pairs."""
  defaults = load_language_defaults(rules_path, lang)
  term_pairs = load_term_pairs(notes_path, lang)
  settings_file = work_folder / 'settings.md'
  lines = [
    '# Translation Settings',
    '',
    f'- source_language: {input_info.get("source_language", UNKNOWN)}',
    f'- target_language: {lang.upper()}',
    f'- addressing_form: {defaults.get("addressing_form", "formal")}',
    f'- tonality: {defaults.get("tonality", "technical")}',
  ]
  if 'script' in defaults:
    lines.append(f'- script: {defaults["script"]}')
  lines.append('')
  lines.append('## Term Pairs')
  if term_pairs:
    for source, target in sorted(term_pairs.items()):
      lines.append(f'- {source} -> {target}')
  else:
    lines.append('- none')
  lines.append('')
  settings_file.write_text('\n'.join(lines) + '\n', encoding='utf-8')
  return settings_file


def cmd_prepare(args) -> int:
  """Prepare command: detect, extract/split, write settings."""
  input_path = Path(args.input)
  work_folder = Path(args.working_folder) / '_agentwork' / f'translate_{input_path.stem}'
  work_folder.mkdir(parents=True, exist_ok=True)
  failed = 0

  input_info = detect_input(input_path)
  if input_info['reason'] == 'missing':
    emit_guard('input_found', False, path=str(input_path), reason='missing')
    emit_result(1)
    return 1
  emit_guard('input_found', True, reason=input_info['reason'], path=input_info['source_path'])
  emit_mode('prepare', reason=input_info['reason'])

  lang = args.lang.upper()
  rules_path = get_script_dir() / 'TRANSLATION_RULES.md'
  notes_path = Path(args.notes_file) if args.notes_file else None

  if input_info['format'] == 'pdf':
    poppler_folder = get_poppler_folder()
    if not poppler_folder.exists():
      emit_guard('poppler_found', False, path=str(poppler_folder))
      emit_result(1)
      return 1
    try:
      char_count, source_md = extract_pdf_text(input_path, work_folder, poppler_folder)
      if char_count >= MIN_CHARS_PER_PAGE:
        emit_guard('text_extracted', True, chars=char_count)
      else:
        emit_guard('text_extracted', False, chars=char_count, min_chars=MIN_CHARS_PER_PAGE)
        failed += 1
    except Exception as e:
      emit_guard('text_extracted', False, error=str(e))
      failed += 1
  elif input_info['format'] in ('md', 'srt'):
    source_md = input_path
    emit_guard('text_extracted', True, chars=len(source_md.read_text(encoding='utf-8')) if source_md.exists() else 0)
  else:
    source_md = work_folder / 'source.md'
    source_md.write_text('', encoding='utf-8')

  if failed > 0:
    emit_result(failed)
    return 1

  text = source_md.read_text(encoding='utf-8') if source_md.exists() else ''
  chunks_folder = work_folder / 'chunks'
  chunk_files = split_chunks(text, chunks_folder)
  emit_guard('chunks_written', True, expected=len(chunk_files), actual=len(chunk_files))
  emit_data('chunks', count=len(chunk_files))

  settings_file = write_settings(work_folder, lang, input_info, rules_path, notes_path)
  emit_guard('settings_written', True, path=str(settings_file))

  emit_result(0, output=str(work_folder))
  return 0


def cmd_check(args) -> int:
  """Check command placeholder."""
  emit_mode('check', reason='agent_translated')
  emit_guard('check', False, reason='not_yet_implemented')
  emit_result(1)
  return 1


def main():
  parser = argparse.ArgumentParser(description='Deterministic translation preparation and checks.')
  subparsers = parser.add_subparsers(dest='command', required=True)

  prepare_parser = subparsers.add_parser('prepare', help='Prepare translation chunks and settings')
  prepare_parser.add_argument('--input', required=True, help='Input file or folder')
  prepare_parser.add_argument('--lang', required=True, help='Target language code')
  prepare_parser.add_argument('--working-folder', default='.', help='Working folder')
  prepare_parser.add_argument('--notes-file', default=None, help='NOTES.md path for term pairs')

  check_parser = subparsers.add_parser('check', help='Run automated translation checks')
  check_parser.add_argument('--input', required=True, help='Input file or folder')
  check_parser.add_argument('--lang', required=True, help='Target language code')
  check_parser.add_argument('--working-folder', default='.', help='Working folder')

  args = parser.parse_args()
  if args.command == 'prepare':
    return cmd_prepare(args)
  if args.command == 'check':
    return cmd_check(args)
  return 2


if __name__ == '__main__':
  sys.exit(main())
