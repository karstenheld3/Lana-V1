# YouTube Downloader Setup

Overview of the installation: the shared steps that are identical on every platform, and one routing line per platform file. Windows is the default platform.

## Table of Contents

- [Supported Platforms](#supported-platforms)
- [Shared Prerequisites](#shared-prerequisites)
- [1. Python Package for Tag Writing](#1-python-package-for-tag-writing)
- [2. Verify](#2-verify)
- [3. Folder Layout](#3-folder-layout)
- [Platform Guides](#platform-guides)
- [Removal](#removal)

## Supported Platforms

- Windows (default): `SETUP_WIN.md`
- macOS: `SETUP_MAC.md`

Read this file first, then the file of your platform. The platform file holds the PowerShell version, the media binaries, and the Chrome cookie path.

## Shared Prerequisites

Pre-installation verification, run before any install step:

- [ ] PowerShell 7 or later (`pwsh --version` prints a version); the platform file names the minimum for that platform
- [ ] Internet access: the first download fetches `yt-dlp` and, on Windows, the ffmpeg archive
- [ ] A Python 3.12 virtual environment at `[LLM_VENV]` (tag writing only; the download scripts do not need it)
- [ ] Free disk space: about 400 MB for the binaries, plus the size of the media you download

Every step below is idempotent: a second run installs nothing new and downloads nothing that is already present. One file is replaced without a backup: the `yt-dlp` binary, and only when the GitHub releases API reports a newer release than the local copy. Keep a copy of the old binary when you need to pin a version.

Paths used below:

- `[LLM_VENV]` = `[WORKSPACE_FOLDER]/../.tools/llm-venv/`
- `[LLM_VENV_PYTHON]` = the interpreter of that environment; the platform file names it
- `[SKILL_TOOLS_FOLDER]` = `[WORKSPACE_FOLDER]/../.tools/`
- `[BINARIES_FOLDER]` = `[SKILL_TOOLS_FOLDER]/youtube-downloader/`

## 1. Python Package for Tag Writing

Only `set_mp3_tags_from_youtube_metadata.py` and its PowerShell wrapper need it.

```powershell
& "[LLM_VENV_PYTHON]" -m pip install --no-input --disable-pip-version-check "mutagen==1.47.0"
& "[LLM_VENV_PYTHON]" -c "import mutagen; print('mutagen', mutagen.version_string)"
```

- Version in use on the machine used for the measurements: mutagen 1.47.0
- The wrapper resolves Python as the interpreter of `[LLM_VENV]`; a different interpreter needs the script called directly

## 2. Verify

```powershell
.\Download-Youtube-Metadata.ps1 -Urls "https://www.youtube.com/watch?v=VIDEO_ID" -Topic "SetupCheck" -OutputFolder "D:\downloads"
.\Set-Mp3-Tags-From-Youtube-Metadata.ps1 -JsonPath "D:\downloads\.tmp_extracted\SetupCheck_youtube-metadata.json" -Mp3Folder "D:\downloads" -DryRun
```

- The first call writes `.tmp_extracted\SetupCheck_youtube-metadata.json` with a `videos` array; a missing binary or a missing JavaScript runtime shows up here
- The second call prints the planned tag and rename operations and changes no file
- A full download check: `.\Download-Youtube-To-Mp3.ps1 -Urls "https://www.youtube.com/watch?v=VIDEO_ID" -OutputFolder "D:\downloads"` writes `[youtube_id].mp3`

## 3. Folder Layout

```
[SKILL_TOOLS_FOLDER]/
├── youtube-downloader/          yt-dlp, ffmpeg, ffprobe
├── _downloaded_audio/           default MP3 output
└── _downloaded_video/           default video output
```

- `-OutputFolder` overrides both output defaults
- `-ToolsFolder` overrides `[BINARIES_FOLDER]`

## Platform Guides

- `SETUP_WIN.md` - Windows: PowerShell 5.1 or later, the auto-download of the Windows yt-dlp binary and the ffmpeg archive, the Chrome profile path, the DPAPI retry
- `SETUP_MAC.md` - macOS: PowerShell 7, Homebrew binaries, the `yt-dlp_macos` asset, the Chrome keychain path

## Removal

See `UNINSTALL.md` for the pre-uninstall checklist and the removal steps.
