# Video Transcription Setup

Overview of the installation: the shared steps that are identical on every platform, and one routing line per platform file. Windows is the default platform.

## Table of Contents

- [Supported Platforms](#supported-platforms)
- [Shared Prerequisites](#shared-prerequisites)
- [1. Python Packages](#1-python-packages)
- [2. Speech Model](#2-speech-model)
- [3. Optional: RapidOCR for the Number Check](#3-optional-rapidocr-for-the-number-check)
- [4. Optional: Local Vision Backend](#4-optional-local-vision-backend)
- [5. API Key](#5-api-key)
- [6. Verify](#6-verify)
- [7. Folder Layout](#7-folder-layout)
- [Platform Guides](#platform-guides)
- [Removal](#removal)

## Supported Platforms

- Windows (default): `SETUP_WIN.md`
- macOS: `SETUP_MAC.md`

Read this file first, then the file of your platform. The platform file holds the media binaries, the command that sets `HF_HOME`, and the platform verification.

## Shared Prerequisites

Pre-installation verification, run before any install step:

- [ ] A Python 3.12 virtual environment at `[LLM_VENV]`
- [ ] `[API_KEYS_FILE]` exists and holds the key of the provider of your model (default `ANTHROPIC_API_KEY`), or you plan `--frame-key-name none`
- [ ] Free disk space: about 2.5 GB, of which 1.9 GB is the model cache

Every step below is idempotent: a second run installs nothing new and downloads nothing that is already cached. No step modifies a file in the workspace, so no backup is needed; the only shared resource touched is the `llm-venv` package list, where a pinned version replaces a different installed version, and `--dry-run` on the pip call shows what would change.

Paths used below:

- `[LLM_VENV]` = `[WORKSPACE_FOLDER]/../.tools/llm-venv/`
- `[LLM_VENV_PYTHON]` = the interpreter of that environment; the platform file names it
- `[SKILL_TOOLS_FOLDER]` = `[WORKSPACE_FOLDER]/../.tools/`
- `[MODELS_FOLDER]` = `[SKILL_TOOLS_FOLDER]/video-transcription/models/`

## 1. Python Packages

Install into the shared virtual environment, not into a `--target` folder: a second `numpy` copy shadows the environment one and breaks `onnxruntime`.

```powershell
& "[LLM_VENV_PYTHON]" -m pip install --no-input --disable-pip-version-check "onnx-asr[hub]==0.13.0"
```

The script also imports `numpy`, `Pillow`, `scipy`, `httpx`, and `onnxruntime`. A fresh environment needs them in one call:

```powershell
& "[LLM_VENV_PYTHON]" -m pip install --no-input --disable-pip-version-check "numpy==2.4.6" "Pillow==12.3.0" "scipy==1.18.0" "httpx==0.28.1" "onnxruntime==1.20.1"
```

Versions in use on the machine used for the measurements: numpy 2.4.6, Pillow 12.3.0, scipy 1.18.0, httpx 0.28.1, onnxruntime 1.20.1.

Verify the imports:

```powershell
& "[LLM_VENV_PYTHON]" -c "import numpy, onnxruntime, onnx_asr; print(numpy.__version__, onnxruntime.__version__)"
```

## 2. Speech Model

Parakeet TDT 0.6B v3 INT8 plus Silero voice activity detection (VAD). The cache on the machine used for the measurements holds 26 files and 1925 MB. `HF_HOME` must point at `[MODELS_FOLDER]/hf` before `onnx_asr` is imported; the script sets it from `--models-folder`, and the platform file shows the command that sets it by hand.

- First run downloads (about 150 s); later runs load from cache in about 12 s
- To reuse an existing cache, copy its `hf` folder to `[MODELS_FOLDER]/hf` instead of downloading

## 3. Optional: RapidOCR for the Number Check

Only `--number-check` needs it. The check lists numbers that the frame transcription may have dropped or invented; it never changes a transcript.

```powershell
& "[LLM_VENV_PYTHON]" -m pip install --no-input --disable-pip-version-check "rapidocr==3.10.1"
& "[LLM_VENV_PYTHON]" -c "import onnxruntime, rapidocr; print('rapidocr ready', onnxruntime.__version__)"
```

- `rapidocr==3.10.1` imports with the `llm-venv` `onnxruntime` 1.20.1: the import test prints `rapidocr ready 1.20.1` and exits 0 (measured 2026-12-13)
- The accuracy figures were measured with `onnxruntime` 1.32.0 in a separate folder
- If the import fails, the rest of the skill still runs; only `--number-check` stops, with exit code 2 and this section named

## 4. Optional: Local Vision Backend

Any server with an OpenAI-compatible chat-completions endpoint that accepts images works, for example `llama-server` from llama.cpp with an image-capable model:

```powershell
llama-server -m <model.gguf> --mmproj <projector.gguf> --host 127.0.0.1 --port 8080
```

```powershell
& "[LLM_VENV_PYTHON]" video-transcribe.py --video <file.mp4> --frame-endpoint "http://127.0.0.1:8080/v1/chat/completions" --frame-model local --frame-key-name none
```

Quality and speed of a local vision model on the machine baseline are not measured.

## 5. API Key

The skill calls the provider of the model directly; OpenRouter is only a fallback. The provider comes from the model id, and each provider has its own key in the shared keys file `[API_KEYS_FILE]`:

```
ANTHROPIC_API_KEY=<value>     default model claude-haiku-5-5
OPENAI_API_KEY=<value>        gpt-*, o1-*, o3-*, o4-*
GEMINI_API_KEY=<value>        gemini-*, gemma-*
ZAI_API_KEY=<value>           glm-*
XAI_API_KEY=<value>           grok-*
DEEPSEEK_API_KEY=<value>      deepseek-*
MOONSHOT_API_KEY=<value>      kimi-*
OPENROUTER_API_KEY=<value>    fallback only; also serves model ids with a slash
```

- `--frame-provider` overrides the detection, `--frame-key-name` overrides the key name, `--frame-model` selects the model
- **Fallback**: when the native key of the model is missing and `OPENROUTER_API_KEY` is present, the run uses OpenRouter with the mapped model id (`claude-haiku-5-5` to `anthropic/claude-haiku-5.5`, `gpt-6-luna` to `openai/gpt-6-luna`); `--no-fallback` turns this off, and an explicit `--frame-endpoint` or `--frame-provider` bypasses it
- The script reads the file, never prints the value, and never writes it into a package
- `--frame-key-name none` runs a local endpoint without a key
- A missing key stops the run at S7 with exit code 2 before any request is sent; S0 to S6 have already run at that point

## 6. Verify

```powershell
& "[LLM_VENV_PYTHON]" video-transcribe.py --help
& "[LLM_VENV_PYTHON]" tests/test_video_transcribe.py
```

- `--help` prints the command-line contract
- The test file runs offline: synthetic fixtures only, no external network, no model, no API key; the vision-client cases use a loopback HTTP server on 127.0.0.1
- The suite needs the platform media binaries (`ffmpeg` and `ffprobe`): it encodes and decodes the synthetic clips with them and stops with `RESULT: FAIL setup` when they are missing; the platform file names their location
- Reference result: 67 cases pass in about 45 s

## 7. Folder Layout

```
[SKILL_TOOLS_FOLDER]/video-transcription/
└── models/
    └── hf/                  Hugging Face cache of the speech model and the VAD
```

## Platform Guides

- `SETUP_WIN.md` - Windows: the three media binaries, `node`, the `HF_HOME` command, the Windows verification
- `SETUP_MAC.md` - macOS: Homebrew binaries, the `HF_HOME` command, the macOS verification

## Removal

See `UNINSTALL.md` for the pre-uninstall checklist and the removal steps.
