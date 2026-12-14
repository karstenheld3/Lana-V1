# Video Transcription Uninstall

Overview of the removal: what is removed, the shared checklist, and one routing line per platform file. Windows is the default platform.

## Table of Contents

- [Supported Platforms](#supported-platforms)
- [Pre-Uninstall Verification](#pre-uninstall-verification)
- [1. What Is Removed](#1-what-is-removed)
- [2. Keep](#2-keep)
- [3. Verify](#3-verify)
- [Platform Guides](#platform-guides)

## Supported Platforms

- Windows (default): `UNINSTALL_WIN.md`
- macOS: `UNINSTALL_MAC.md`

Read this file first, then the file of your platform. The platform file holds the commands.

## Pre-Uninstall Verification

Run through this checklist before removing anything:

- [ ] No `video-transcribe.py` process is running
- [ ] No package folder is being written: no `*.tmp` file in any `<package>/_extracted/` folder
- [ ] The transcripts you want to keep are copied out of the package folders (`<package>.md`)
- [ ] The MP4 files you want to keep are copied out of the package folders (`<package>.mp4`)
- [ ] You know which folder holds the model cache: `[SKILL_TOOLS_FOLDER]/video-transcription/models/hf` (1925 MB in 26 files)
- [ ] You accept that removing the model cache means a new download of about 150 s on the next install

## 1. What Is Removed

- The skill folder in `[PROMPTSYSTEM_FOLDER]/skills/video-transcription` and its mirror in `[AGENT_FOLDER]/skills/video-transcription`; the source of truth is `[PROMPTSYSTEM_FOLDER]`, and nothing else in the workspace imports the skill
- The model cache in `[SKILL_TOOLS_FOLDER]/video-transcription`: the Parakeet TDT 0.6B v3 INT8 model, the Silero VAD model, and the optional RapidOCR models; removing it frees about 1.9 GB
- The Python package `onnx-asr`, and `rapidocr` if you installed it for `--number-check`

Do not uninstall `numpy`, `onnxruntime`, `httpx`, `Pillow`, or `scipy`: other skills use them.

## 2. Keep

- Package folders: `<package>.mp4`, `<package>.md`, `_pipeline_state.json`, `_extracted/`; they are self-contained and need no skill to read
- The keys file: `[API_KEYS_FILE]` belongs to the workspace, not to this skill

## 3. Verify

- The two skill folders are gone
- The model cache folder is gone
- `import onnx_asr` fails
- A transcript in a package folder still opens in any markdown reader

## Platform Guides

- `UNINSTALL_WIN.md` - Windows: the process check, the removal commands, the verification commands
- `UNINSTALL_MAC.md` - macOS: the process check, the removal commands, the verification commands
