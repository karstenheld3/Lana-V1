# YouTube Downloader Uninstall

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

- [ ] No download is running
- [ ] The media you want to keep is copied out of `[SKILL_TOOLS_FOLDER]/_downloaded_audio/` and `[SKILL_TOOLS_FOLDER]/_downloaded_video/`
- [ ] The metadata JSON you want to keep is copied out of the `.tmp_extracted/` folder of its output folder; `/cleanup` deletes that folder
- [ ] You know that `[SKILL_TOOLS_FOLDER]/youtube-downloader/` is shared with the `video-transcription` skill, which reads the same `yt-dlp`, `ffmpeg`, and `ffprobe`
- [ ] You accept that removing the binaries means a new download of about 400 MB on the next install

## 1. What Is Removed

- The skill folder in `[PROMPTSYSTEM_FOLDER]/skills/youtube-downloader` and its mirror in `[AGENT_FOLDER]/skills/youtube-downloader`; the source of truth is `[PROMPTSYSTEM_FOLDER]`, and nothing else in the workspace imports the skill
- The binaries in `[BINARIES_FOLDER]`, only when no other skill needs them: `video-transcription` reads the same folder
- The output folders `_downloaded_audio` and `_downloaded_video`, optional: they hold your downloads, not skill state
- The Python package `mutagen`, optional: it is small and harmless to leave in place

Do not uninstall `numpy`, `onnxruntime`, `httpx`, `Pillow`, or `scipy`: other skills use them.

## 2. Keep

- Downloaded media: MP3 and video files are self-contained and need no skill to play
- Tagged MP3 files: the ID3v2.3 tags stay in the file after the skill is gone

## 3. Verify

- The two skill folders are gone
- The binaries folder is gone when you removed it
- `import mutagen` fails when you removed the package
- A tagged MP3 still shows its title, artist, and year in any player

## Platform Guides

- `UNINSTALL_WIN.md` - Windows: the process check, the removal commands, the verification commands
- `UNINSTALL_MAC.md` - macOS: the process check, the removal commands, the verification commands
