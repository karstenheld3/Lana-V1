# Video Transcription Uninstall: Windows

Windows-specific removal commands. The shared checklist and the list of what is removed are in `UNINSTALL.md`.

## Table of Contents

- [1. Check for a Running Process](#1-check-for-a-running-process)
- [2. Remove the Skill Folder](#2-remove-the-skill-folder)
- [3. Remove the Model Cache](#3-remove-the-model-cache)
- [4. Remove the Python Package](#4-remove-the-python-package)
- [5. Verify](#5-verify)

## 1. Check for a Running Process

```powershell
Get-CimInstance Win32_Process -Filter "Name='python.exe'" | Where-Object { $_.CommandLine -like "*video-transcribe.py*" }
```

- Prints nothing when no run is active

## 2. Remove the Skill Folder

```powershell
Remove-Item "[PROMPTSYSTEM_FOLDER]\skills\video-transcription" -Recurse -Force
Remove-Item "[AGENT_FOLDER]\skills\video-transcription" -Recurse -Force
```

## 3. Remove the Model Cache

```powershell
Remove-Item "[SKILL_TOOLS_FOLDER]\video-transcription" -Recurse -Force
```

- Frees about 1.9 GB; the next install downloads again

## 4. Remove the Python Package

```powershell
& "[LLM_VENV]\Scripts\python.exe" -m pip uninstall -y onnx-asr
& "[LLM_VENV]\Scripts\python.exe" -m pip uninstall -y rapidocr
```

- The second line only when you installed `rapidocr` for `--number-check`

## 5. Verify

```powershell
Test-Path "[PROMPTSYSTEM_FOLDER]\skills\video-transcription"
Test-Path "[AGENT_FOLDER]\skills\video-transcription"
Test-Path "[SKILL_TOOLS_FOLDER]\video-transcription"
& "[LLM_VENV]\Scripts\python.exe" -c "import onnx_asr" 2>$null; if ($LASTEXITCODE -ne 0) { "onnx-asr removed" }
```

- The three paths print `False`; the import fails
