# Video Transcription Setup: macOS

macOS-specific installation steps. The shared steps (Python packages, speech model, API key) are in `SETUP.md`; this file adds the media binaries, the `HF_HOME` command, and the macOS verification.

## Table of Contents

- [Prerequisites](#prerequisites)
- [1. Media Binaries](#1-media-binaries)
- [2. Speech Model Command](#2-speech-model-command)
- [3. Verify](#3-verify)
- [4. Known Limits](#4-known-limits)

## Prerequisites

- [ ] `[LLM_VENV]/bin/python --version` prints 3.12
- [ ] Homebrew is installed (`brew --version` prints a version)
- [ ] `ffmpeg -version`, `ffprobe -version`, `yt-dlp --version`, and `node --version` print a version

## 1. Media Binaries

```bash
brew install ffmpeg yt-dlp node
```

- The script resolves `ffmpeg`, `ffprobe`, and `yt-dlp` from `--tools-folder` first and from `PATH` second, without the `.exe` suffix
- `--tools-folder <path>` points the script at a folder that holds the three binaries
- `node` is required because the script passes `--js-runtimes node`; without a JavaScript runtime yt-dlp returns limited formats
- The `youtube-downloader` skill does not download ffmpeg on macOS; see its `SETUP_MAC.md`

## 2. Speech Model Command

`HF_HOME` must be set before `onnx_asr` is imported:

```bash
export HF_HOME="[MODELS_FOLDER]/hf"
"[LLM_VENV]/bin/python" -c "import onnx_asr; onnx_asr.load_vad('silero-vad'); onnx_asr.load_model('nemo-parakeet-tdt-0.6b-v3', quantization='int8', providers=['CPUExecutionProvider']); print('models ready')"
```

- The model files are ONNX, so an existing `hf` cache from a Windows machine can be copied instead of downloaded
- The script requests `CPUExecutionProvider`; CoreML does not support the Parakeet nodes and shapes

## 3. Verify

```bash
"[LLM_VENV]/bin/python" video-transcribe.py --help
"[LLM_VENV]/bin/python" tests/test_video_transcribe.py
```

- The suite needs `ffmpeg` and `ffprobe` on `PATH` or in the tools folder; without them it stops with `RESULT: FAIL setup`
- Reference result on Windows: 67 cases pass in about 45 s; no macOS run exists yet

## 4. Known Limits

- No macOS run has been measured: the speed and memory figures come from Windows
- `RapidOCR` for `--number-check` is untested on macOS
- The local vision backend is untested on macOS
