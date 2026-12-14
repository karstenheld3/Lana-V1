# Video Transcription Uninstall: macOS

macOS-specific removal commands. The shared checklist and the list of what is removed are in `UNINSTALL.md`.

## Table of Contents

- [1. Check for a Running Process](#1-check-for-a-running-process)
- [2. Remove the Skill Folder](#2-remove-the-skill-folder)
- [3. Remove the Model Cache](#3-remove-the-model-cache)
- [4. Remove the Python Package](#4-remove-the-python-package)
- [5. Verify](#5-verify)

## 1. Check for a Running Process

```bash
pgrep -fl video-transcribe.py
```

- Prints nothing when no run is active

## 2. Remove the Skill Folder

```bash
rm -rf "[PROMPTSYSTEM_FOLDER]/skills/video-transcription"
rm -rf "[AGENT_FOLDER]/skills/video-transcription"
```

## 3. Remove the Model Cache

```bash
rm -rf "[SKILL_TOOLS_FOLDER]/video-transcription"
```

- Frees about 1.9 GB; the next install downloads again

## 4. Remove the Python Package

```bash
"[LLM_VENV]/bin/python" -m pip uninstall -y onnx-asr
"[LLM_VENV]/bin/python" -m pip uninstall -y rapidocr
```

- The second line only when you installed `rapidocr` for `--number-check`

## 5. Verify

```bash
test -d "[PROMPTSYSTEM_FOLDER]/skills/video-transcription" && echo present || echo removed
test -d "[AGENT_FOLDER]/skills/video-transcription" && echo present || echo removed
test -d "[SKILL_TOOLS_FOLDER]/video-transcription" && echo present || echo removed
"[LLM_VENV]/bin/python" -c "import onnx_asr" || echo "onnx-asr removed"
```

- The first three lines print `removed`; the import fails
