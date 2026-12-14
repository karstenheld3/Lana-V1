# YouTube Downloader Uninstall: Windows

Windows-specific removal commands. The shared checklist and the list of what is removed are in `UNINSTALL.md`.

## Table of Contents

- [1. Check for a Running Download](#1-check-for-a-running-download)
- [2. Remove the Skill Folder](#2-remove-the-skill-folder)
- [3. Remove the Binaries](#3-remove-the-binaries)
- [4. Remove the Output Folders](#4-remove-the-output-folders)
- [5. Remove the Python Package](#5-remove-the-python-package)
- [6. Verify](#6-verify)

## 1. Check for a Running Download

```powershell
Get-Process yt-dlp, ffmpeg -ErrorAction SilentlyContinue
```

- Prints nothing when no download is active

## 2. Remove the Skill Folder

```powershell
Remove-Item "[PROMPTSYSTEM_FOLDER]\skills\youtube-downloader" -Recurse -Force
Remove-Item "[AGENT_FOLDER]\skills\youtube-downloader" -Recurse -Force
```

## 3. Remove the Binaries

Only when no other skill needs them: `video-transcription` reads the same folder.

```powershell
Remove-Item "[SKILL_TOOLS_FOLDER]\youtube-downloader" -Recurse -Force
```

- Holds `yt-dlp.exe`, `ffmpeg.exe`, and `ffprobe.exe`, 404 MB on the machine used for the measurements

## 4. Remove the Output Folders

Optional: they hold your downloads, not skill state.

```powershell
Remove-Item "[SKILL_TOOLS_FOLDER]\_downloaded_audio" -Recurse -Force
Remove-Item "[SKILL_TOOLS_FOLDER]\_downloaded_video" -Recurse -Force
```

- A custom `-OutputFolder` is not covered by these two paths

## 5. Remove the Python Package

```powershell
& "[LLM_VENV]\Scripts\python.exe" -m pip uninstall -y mutagen
```

## 6. Verify

```powershell
Test-Path "[PROMPTSYSTEM_FOLDER]\skills\youtube-downloader"
Test-Path "[AGENT_FOLDER]\skills\youtube-downloader"
Test-Path "[SKILL_TOOLS_FOLDER]\youtube-downloader"
& "[LLM_VENV]\Scripts\python.exe" -c "import mutagen" 2>$null; if ($LASTEXITCODE -ne 0) { "mutagen removed" }
```

- The three paths print `False` when the folders are gone; the import fails when the package is gone
