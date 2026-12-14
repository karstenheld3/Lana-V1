# Video Transcription Setup: Windows

Windows-specific installation steps. The shared steps (Python packages, speech model, API key) are in `SETUP.md`; this file adds the media binaries, the `HF_HOME` command, and the Windows verification.

## Table of Contents

- [Prerequisites](#prerequisites)
- [1. Media Binaries](#1-media-binaries)
- [2. Speech Model Command](#2-speech-model-command)
- [3. Verify](#3-verify)

## Prerequisites

- [ ] `[LLM_VENV]\Scripts\python.exe --version` prints 3.12
- [ ] `yt-dlp.exe`, `ffmpeg.exe`, `ffprobe.exe` exist in `[SKILL_TOOLS_FOLDER]/youtube-downloader/`
- [ ] `node --version` prints a version (the script passes `--js-runtimes node` for 720p format selection)

## 1. Media Binaries

The script resolves `yt-dlp`, `ffmpeg`, and `ffprobe` from `--tools-folder` first and from `PATH` second, and it adds the `.exe` suffix on Windows.

- The `youtube-downloader` skill downloads all three into `[SKILL_TOOLS_FOLDER]/youtube-downloader/` on its first run; see its `SETUP_WIN.md`
- Manual: place `yt-dlp.exe`, `ffmpeg.exe`, and `ffprobe.exe` in that folder
- `--tools-folder <path>` points the script at another folder

## 2. Speech Model Command

`HF_HOME` must be set before `onnx_asr` is imported:

```powershell
$env:HF_HOME = "[MODELS_FOLDER]\hf"
& "[LLM_VENV]\Scripts\python.exe" -c "import onnx_asr; onnx_asr.load_vad('silero-vad'); onnx_asr.load_model('nemo-parakeet-tdt-0.6b-v3', quantization='int8', providers=['CPUExecutionProvider']); print('models ready')"
```

## 3. Verify

```powershell
& "[LLM_VENV]\Scripts\python.exe" video-transcribe.py --help
& "[LLM_VENV]\Scripts\python.exe" tests\test_video_transcribe.py
```

- The suite needs `ffmpeg.exe` and `ffprobe.exe` in `[SKILL_TOOLS_FOLDER]/youtube-downloader/`; without them it stops with `RESULT: FAIL setup`
- Reference result on Windows: 67 cases pass in about 45 s
