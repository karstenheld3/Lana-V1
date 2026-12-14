#!/usr/bin/env python3

import argparse, re, sys
from pathlib import Path

from PIL import Image, UnidentifiedImageError

DEFAULT_PART_HEIGHT = 6000
DEFAULT_OVERLAP = 200


def format_value(value) -> str:
  if isinstance(value, bool): return 'true' if value else 'false'
  if isinstance(value, (int, float)): return str(value)
  text = str(value).replace("'", "''")
  return f"'{text}'"


def emit_guard(name: str, ok: bool, **props):
  props_text = ' '.join(f"{key}={format_value(value)}" for key, value in props.items())
  status = 'OK.' if ok else 'FAIL:'
  separator = ' ' if props_text else ''
  print(f"GUARD: {name} {status}{separator}{props_text}", flush=True)


def emit_result(ok: bool, output: Path | None = None):
  if not ok:
    print('RESULT: FAILED', flush=True)
    return
  output_text = f" (output={format_value(output)})" if output is not None else ''
  print(f'RESULT: PASSED{output_text}', flush=True)


def calculate_part_ranges(image_height: int, part_height: int, overlap: int) -> list[tuple[int, int]]:
  retVal = []
  top = 0
  while top < image_height:
    bottom = min(top + part_height, image_height)
    retVal.append((top, bottom))
    if bottom == image_height: break
    top = bottom - overlap
  return retVal


def get_part_files(output_folder: Path, input_stem: str, suffix: str) -> list[Path]:
  retVal = []
  if not output_folder.exists(): return retVal
  part_name_pattern = re.compile(rf'^{re.escape(input_stem)}_part_\d{{3}}{re.escape(suffix)}$', re.IGNORECASE)
  for path in output_folder.iterdir():
    if path.is_file() and part_name_pattern.match(path.name): retVal.append(path)
  return sorted(retVal)


def split_image(input_file: Path, output_folder: Path, part_height: int, overlap: int) -> int:
  if part_height <= 0:
    emit_guard('parameters_valid', False, reason='part_height_must_be_positive', part_height=part_height)
    emit_result(False)
    return 1
  if overlap < 0:
    emit_guard('parameters_valid', False, reason='overlap_must_not_be_negative', overlap=overlap)
    emit_result(False)
    return 1
  if overlap >= part_height:
    emit_guard('parameters_valid', False, reason='overlap_must_be_less_than_part_height', part_height=part_height, overlap=overlap)
    emit_result(False)
    return 1
  emit_guard('parameters_valid', True, part_height=part_height, overlap=overlap)
  if not input_file.is_file():
    emit_guard('input_found', False, reason='file_not_found', path=input_file)
    emit_result(False)
    return 1
  try:
    source = Image.open(input_file)
    source.load()
  except (UnidentifiedImageError, OSError) as error:
    emit_guard('input_found', False, reason='invalid_image', path=input_file, error=str(error))
    emit_result(False)
    return 1
  with source:
    emit_guard('input_found', True, path=input_file, width=source.width, height=source.height)
    if source.height <= part_height:
      emit_guard('parts_created', True, expected=1, actual=1, split=False, height=source.height, path=input_file)
      emit_result(True, input_file)
      return 0
    part_ranges = calculate_part_ranges(source.height, part_height, overlap)
    source_format = source.format
    try:
      output_folder.mkdir(parents=True, exist_ok=True)
      for stale_part in get_part_files(output_folder, input_file.stem, input_file.suffix):
        stale_part.unlink()
      for index, (top, bottom) in enumerate(part_ranges, start=1):
        part_path = output_folder / f'{input_file.stem}_part_{index:03d}{input_file.suffix}'
        with source.crop((0, top, source.width, bottom)) as part:
          if source_format == 'JPEG':
            part.save(part_path, format=source_format, quality=95, subsampling=0)
          else:
            part.save(part_path, format=source_format)
    except OSError as error:
      try:
        actual = len(get_part_files(output_folder, input_file.stem, input_file.suffix))
      except OSError:
        actual = 0
      emit_guard('parts_created', False, expected=len(part_ranges), actual=actual, split=True, path=input_file, output=output_folder, reason='image_write_failed', error=str(error))
      emit_result(False)
      return 1
  actual = len(get_part_files(output_folder, input_file.stem, input_file.suffix))
  passed = actual == len(part_ranges)
  emit_guard('parts_created', passed, expected=len(part_ranges), actual=actual, split=True, part_height=part_height, overlap=overlap, path=input_file, output=output_folder)
  emit_result(passed, output_folder if passed else None)
  return 0 if passed else 1


def parse_args():
  parser = argparse.ArgumentParser(description='Split an image taller than 6000 px into ordered overlapping parts without modifying the source.')
  parser.add_argument('--input-file', type=Path, required=True, help='Input JPG, PNG, or another Pillow-supported image')
  parser.add_argument('--output-folder', type=Path, help='Part folder (default: [image folder]/[image stem]_parts)')
  parser.add_argument('--part-height', type=int, default=DEFAULT_PART_HEIGHT, help=f'Maximum part height in pixels (default: {DEFAULT_PART_HEIGHT})')
  parser.add_argument('--overlap', type=int, default=DEFAULT_OVERLAP, help=f'Vertical overlap in pixels (default: {DEFAULT_OVERLAP})')
  return parser.parse_args()


def main() -> int:
  args = parse_args()
  output_folder = args.output_folder or args.input_file.parent / f'{args.input_file.stem}_parts'
  return split_image(args.input_file, output_folder, args.part_height, args.overlap)


if __name__ == '__main__':
  sys.exit(main())
