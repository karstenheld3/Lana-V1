# YouTube Downloader Uninstall: macOS

macOS-specific removal commands. The shared checklist and the list of what is removed are in `UNINSTALL.md`.

## Table of Contents

- [1. Check for a Running Download](#1-check-for-a-running-download)
- [2. Remove the Skill Folder](#2-remove-the-skill-folder)
- [3. Remove the Binaries](#3-remove-the-binaries)
- [4. Remove the Output Folders](#4-remove-the-output-folders)
- [5. Remove the Python Package](#5-remove-the-python-package)
- [6. Verify](#6-verify)

## 1. Check for a Running Download

```bash
pgrep -fl "yt-dlp|ffmpeg"
```

- Prints nothing when no download is active

## 2. Remove the Skill Folder

```bash
rm -rf "[PROMPTSYSTEM_FOLDER]/skills/youtube-downloader"
rm -rf "[AGENT_FOLDER]/skills/youtube-downloader"
```

## 3. Remove the Binaries

Only when no other skill needs them: `video-transcription` reads the same folder.

```bash
rm -rf "[SKILL_TOOLS_FOLDER]/youtube-downloader"
```

- Holds the `yt-dlp` copy the scripts downloaded; ffmpeg and ffprobe come from Homebrew and are removed with `brew uninstall ffmpeg yt-dlp node`

## 4. Remove the Output Folders

Optional: they hold your downloads, not skill state.

```bash
rm -rf "[SKILL_TOOLS_FOLDER]/_downloaded_audio"
rm -rf "[SKILL_TOOLS_FOLDER]/_downloaded_video"
```

- A custom `-OutputFolder` is not covered by these two paths

## 5. Remove the Python Package

```bash
"[LLM_VENV]/bin/python" -m pip uninstall -y mutagen
```

## 6. Verify

```bash
test -d "[PROMPTSYSTEM_FOLDER]/skills/youtube-downloader" && echo present || echo removed
test -d "[AGENT_FOLDER]/skills/youtube-downloader" && echo present || echo removed
test -d "[SKILL_TOOLS_FOLDER]/youtube-downloader" && echo present || echo removed
"[LLM_VENV]/bin/python" -c "import mutagen" || echo "mutagen removed"
```

- The first three lines print `removed`; the import fails when the package is gone
