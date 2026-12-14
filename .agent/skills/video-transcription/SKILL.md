---
name: video-transcription
description: Turn a video URL or a local MP4 into one interleaved, timestamped markdown transcript with the complete or significant frames (COSF) of every slide build and camera scene. Use when transcribing a talk, lecture, demo, or screen recording, when extracting slides from a video, or when one transcript with speech below each frame is needed instead of separate audio and frame files.
compatibility: Windows or macOS, Python 3.12 from the shared llm-venv, yt-dlp and ffmpeg in the tools folder or on PATH, node on PATH. CPU only; no discrete GPU needed.
---

# Video Transcription Skill

One command turns a video into one markdown file: chapters, one section per complete or significant frame with its deep link, the frame content, and the spoken sentences below it.

## MUST-NOT-FORGET

1. The MP4 is the rebuild source: no stage deletes or rewrites it
2. A paid request is never sent for a cache key that already has a cached result; a completed S7 plus pending requests stops with exit code 3 unless `--force-api` is set
3. No COSF disappears from the transcript: a frame without transcription renders `[Not transcribed: <reason>]`
4. Every spoken sentence appears exactly once in the transcript
5. Skill files hold generic examples only: no channel names, video titles, or personal data
6. The skill is self-contained: it imports no module and reads no file of another skill folder

## Intent Lookup

- **Transcribe a video URL** -> Quick Start, single URL
- **Transcribe a list of URLs** -> Quick Start, URL list
- **Transcribe a local file** -> Quick Start, local MP4
- **Keep only the transcript and a summary** -> `--finalize`
- **Finalize packages that already exist** -> Quick Start, finalize existing packages
- **Re-render without spend** -> `--rerender`
- **Check the expected spend first** -> `--estimate-only`
- **Review numbers against the frame** -> `--number-check`
- **Install or verify** -> `SETUP.md`, then `SETUP_WIN.md` or `SETUP_MAC.md`

## Quick Start

```powershell
# One URL
& "[LLM_VENV]\Scripts\python.exe" video-transcribe.py --url "https://www.youtube.com/watch?v=VIDEO_ID" --output-folder "D:\transcripts"

# A list of URLs, one per line, '#' lines ignored
& "[LLM_VENV]\Scripts\python.exe" video-transcribe.py --urls-file "urls.txt" --output-folder "D:\transcripts"

# A local MP4 with the yt-dlp info JSON for title, chapters, and deep links
& "[LLM_VENV]\Scripts\python.exe" video-transcribe.py --video "talk.mp4" --info-json "talk.info.json" --output-folder "D:\transcripts"

# Finalize every package of a folder: no source argument, no paid request
& "[LLM_VENV]\Scripts\python.exe" video-transcribe.py --output-folder "D:\transcripts" --finalize
```

- `[LLM_VENV]` = `[WORKSPACE_FOLDER]/../.tools/llm-venv/`
- Without `--info-json` a local file has no chapters, no tags, and no deep links
- `--phase network` downloads only; `--phase process` works on local files only

## Command Line

`video-transcribe.py --help` prints every option. The groups:

- **Input**: `--url`, `--urls-file`, `--video` (one required, except with `--rerender`, `--estimate-only`, or `--finalize`); `--info-json` with `--video` only
- **Output and selection**: `--output-folder` (required), `--package <text>`, `--phase network|process|all`, `--finalize` (never sends a paid request)
- **Speech**: `--glossary-file <file>`
- **Frames**: `--frame-provider`, `--frame-endpoint`, `--frame-model`, `--frame-key-name`, `--number-check`
- **Provider**: the model id selects the provider and its native key (`claude*` Anthropic, `gpt-*`/`o1-*`/`o3-*`/`o4-*` OpenAI, `gemini-*`/`gemma-*` Google, `glm-*` Z.AI, `grok-*` xAI, `deepseek-*` DeepSeek, `kimi-*` Moonshot, an id with a slash OpenRouter); `--frame-provider` overrides the detection, and an explicit `--frame-endpoint` switches to the chat-completions shape for a local server
- **Fallback**: when the native key of the model is missing and `OPENROUTER_API_KEY` is present, the run uses OpenRouter with the mapped model id (`claude-haiku-5-5` to `anthropic/claude-haiku-5.5`); `--no-fallback` turns this off, and an explicit `--frame-endpoint` or `--frame-provider` bypasses it
- **Spend**: `--force-api`, `--estimate-only`, `--rerender`
- **Tools**: `--tools-folder`, `--models-folder`, `--keys-file`
- **Exit codes**: 0 all packages OK; 1 at least one package failed; 2 invalid arguments or a missing prerequisite; 3 spend guard; 4 bot wall

## Output

One package folder per video. The transcript and the summary always live in `_markdown/`; with `--finalize` the package holds exactly three files:

```
<isodate>_<channel>_<title>/
├── <package>.mp4            rebuild source, never deleted
└── _markdown/
    ├── <package>.md         the one interleaved transcript
    └── transcription.json   settings, metrics, cost (only with --finalize)
```

Without `--finalize` the work files stay: `_pipeline_state.json` (stage table, signatures, spend, warnings) and `_extracted/` (`info.json`, `audio.wav`, `asr.json`, `scan.json`, `cosf.json`, `cosf/`, `frames_md/`, `cost.json`, `ocr.json`, `frames_review.json`, `timeline.json`).

The transcript header holds the title, URL, channel, upload date, duration, and a coverage line: COSF count, repeats, scene COSF, largest gap between COSF.

### transcription.json

Seven top-level keys:

- **schema_version** - `1`
- **generated_at** - local ISO timestamp of the finalize step
- **video** - title, video_id, url, channel, upload_date, duration_s, width, height, language, mp4, mp4_bytes
- **output** - transcript (`_markdown/<package>.md`), transcript_bytes, sections, chapters, sentences, words, coverage (cosf, repeats, scenes, largest_gap_s)
- **settings** - frame model, endpoint, key name, prompt version, workers, number_check, glossary file and terms, phase, force_api, speech, scan, selection, export, alignment, render
- **metrics** - stages (status and seconds per stage), timing (wall_s, stage_s_total, video_s, wall_per_video_minute_s), scan, selection, speech, frames, alignment, warnings
- **cost** - requests, usd, usd_per_frame, usd_per_video_hour, tokens_in, tokens_out, per_request (one entry per paid request)

`metrics.frames` is the quality signal: `cosf_total` against `cosf_exported` shows the repeat share, `not_transcribed` must be 0, and `metrics.selection` holds the over-selection evidence.

## Stages

- **S0, S1** metadata and download (the only phase that contacts YouTube)
- **S2, S3, S3b** speech: 16 kHz WAV, Parakeet TDT with voice activity detection, sentences and tag glossary, in a worker thread
- **S4** dense scan: 2 frames per second at 640 px, gray, in memory only
- **S5** selection: region mask, states with a 1 s debounce, shots, lost-ink chains, repeats, dwell rule, camera test
- **S6** one JPG per non-repeat COSF
- **S7** one vision request per COSF, 8 in parallel, cached by JPG hash, prompt version, and model
- **S7b** optional number check against local OCR
- **S8** alignment: every sentence to exactly one COSF, paragraphs
- **S9** one deterministic render, no network

## Gotchas

- **`HF_HOME` before the import**: the speech model is loaded from `--models-folder`; the script sets `HF_HOME` before it imports `onnx_asr`, so a manual `import onnx_asr` in another shell uses the default cache
- **`node` is required**: without a JavaScript runtime, `yt-dlp` returns "This video is not available" for most 720p formats
- **Windows rename window**: a state write retries the rename for about 1 s because a scanner or indexer can hold the target file; a `PermissionError` in the log is therefore not fatal
- **A stale `cosf.json`**: `SELECTION_VERSION` is part of the S5 signature; a code change of the selection re-runs S5 to S9, and the cached frame transcriptions still answer S7 without a request
- **The spend guard is not a cost ceiling**: it stops a re-transcription of a completed package; a first run always sends its requests
- **A finalized package cannot be resumed**: `--finalize` removes `_pipeline_state.json` and `_extracted/`, so a re-run re-sends every paid request; the spend record of the first run lives in `transcription.json`
- **`--finalize` never spends**: a stale S7 (changed prompt version, model, or worker count) keeps the frames of the earlier run instead of sending them again; `cost.per_request[].prompt_version` records the prompt that produced them, and `--force-api` re-sends
- **A second `--finalize` is a no-op**: a package with `_markdown/transcription.json` and no `_pipeline_state.json` is reported as already finalized; the summary is not rewritten
- **A transcript at the package root is stale**: `RENDER_VERSION` 3 moved the transcript into `_markdown/`; a package rendered by version 2 re-renders on the next run (no request), and `--finalize` removes the old root file
- **`--number-check` needs `rapidocr`**: without it the run stops with exit code 2 and the install line of `SETUP.md`

## Known Limits

- **Selection quality**: version 1 meets the measured baseline, not the target. On the 3 reference videos: slide talk recall 96.9% with 71.9% over-selection, screen recording 100% with 40.0%, webcam talk 95.4% with 31.5%. The target of 100% recall with at most 5% over-selection is not met
- **Small changes**: a change whose ink blobs stay at or below 100 px at 640 px (a single changed digit) does not end a build chain; the final state shows the last value
- **False repeats**: the fingerprint can match a changed slide to an earlier partial state of the same slide
- **German terms**: Parakeet recognizes German technical terms less reliably than `whisper-1`; the tag glossary corrects some of them
- **Languages**: Parakeet covers 25 European languages; a video in another language produces unusable speech text and the run log warns
- **Default model**: `claude-haiku-5-5` through `ANTHROPIC_API_KEY`; `gpt-6-luna` through `OPENAI_API_KEY` is the documented alternative; a missing native key falls back to OpenRouter when `OPENROUTER_API_KEY` is present
- **Local vision backend**: any OpenAI-compatible endpoint works, but quality and speed of a local model are not measured
- **No subtitles**: no subtitle track is downloaded; the speech comes from the recognizer

## References

- `video-transcribe.py` - the orchestrator, stages S0 to S9
- `prompts/frame-transcription.md` - the frame prompt, version 2; its `Version:` line is part of the cache key, so a prompt change re-sends every COSF
- `SETUP.md` - shared installation: packages, speech model, optional RapidOCR, optional local vision backend
- `SETUP_WIN.md` - Windows: media binaries, `node`, the `HF_HOME` command, verification
- `SETUP_MAC.md` - macOS: Homebrew binaries, the `HF_HOME` command, verification, known limits
- `UNINSTALL.md` - shared pre-uninstall checklist and the list of what is removed
- `UNINSTALL_WIN.md` - Windows removal commands
- `UNINSTALL_MAC.md` - macOS removal commands
- `tests/test_video_transcribe.py` - offline suite, synthetic fixtures only
