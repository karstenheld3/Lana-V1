# YouTube Downloader Setup: Windows

Windows-specific installation steps. The shared steps (PowerShell, mutagen, verification) are in `SETUP.md`; this file adds the media binaries and the Chrome cookie path.

## Table of Contents

- [Prerequisites](#prerequisites)
- [1. Binaries](#1-binaries)
- [2. Optional: Chrome Cookies](#2-optional-chrome-cookies)
- [3. Verify](#3-verify)

## Prerequisites

- [ ] PowerShell 5.1 or later (tested on 5.1.26100 and 7.5.4)
- [ ] `node --version` prints a version; the scripts pass no `--js-runtimes`, so yt-dlp uses its own default runtime, and without one many videos report "This video is not available"

## 1. Binaries

`Download-Youtube-To-Mp3.ps1` and `Download-Youtube-To-Video.ps1` fetch what is missing into `[BINARIES_FOLDER]` on their first run:

- `yt-dlp.exe` from `https://github.com/yt-dlp/yt-dlp/releases/latest/download/yt-dlp.exe`; an existing copy is version-checked against the GitHub releases API and updated when a newer release exists
- `ffmpeg.exe` and `ffprobe.exe` from `https://github.com/BtbN/FFmpeg-Builds/releases/download/latest/ffmpeg-master-latest-win64-gpl.zip`; the archive is deleted after extraction

`Download-Youtube-Metadata.ps1` does not download: it stops with `ERROR: yt-dlp not found` when the binary is missing. Run one of the two download scripts once, or place the three files in `[BINARIES_FOLDER]` by hand.

All three scripts prefer a binary that is already on `PATH` when `[BINARIES_FOLDER]` holds none, so a machine with a system-wide `yt-dlp` or `ffmpeg` downloads nothing.

Manual install, when the automatic download is blocked:

```powershell
New-Item -ItemType Directory -Path "[BINARIES_FOLDER]" -Force
Invoke-WebRequest -Uri "https://github.com/yt-dlp/yt-dlp/releases/latest/download/yt-dlp.exe" -OutFile "[BINARIES_FOLDER]\yt-dlp.exe" -TimeoutSec 300
Invoke-WebRequest -Uri "https://github.com/BtbN/FFmpeg-Builds/releases/download/latest/ffmpeg-master-latest-win64-gpl.zip" -OutFile "[BINARIES_FOLDER]\ffmpeg.zip" -TimeoutSec 300
Expand-Archive -Path "[BINARIES_FOLDER]\ffmpeg.zip" -DestinationPath "[BINARIES_FOLDER]\ffmpeg" -Force
Copy-Item "[BINARIES_FOLDER]\ffmpeg\*\bin\ffmpeg.exe" "[BINARIES_FOLDER]\ffmpeg.exe" -Force
Copy-Item "[BINARIES_FOLDER]\ffmpeg\*\bin\ffprobe.exe" "[BINARIES_FOLDER]\ffprobe.exe" -Force
Remove-Item "[BINARIES_FOLDER]\ffmpeg.zip", "[BINARIES_FOLDER]\ffmpeg" -Recurse -Force
```

- The automatic download uses the GNU General Public License (GPL) build of ffmpeg; a redistribution of that binary carries the GPL terms
- The three files measure 404 MB on the machine used for the measurements: `ffmpeg.exe` 191 MB, `ffprobe.exe` 191 MB, `yt-dlp.exe` 23 MB
- `[BINARIES_FOLDER]` is shared with the `video-transcription` skill; both read the same three files

## 2. Optional: Chrome Cookies

`-UseCookies` defaults to `$true` and reads the Chrome cookie store from `%LOCALAPPDATA%\Google\Chrome\User Data` for age-restricted or member-only content.

- Chrome must be closed during the run: cookie extraction fails while it holds the store, and the scripts retry without cookies on a Windows Data Protection API (DPAPI) error
- `-UseCookies $false` skips the cookie path entirely; use it for parallel downloads in several terminals
- `-ChromeProfile` selects a profile; the default is auto-detected

## 3. Verify

```powershell
.\Download-Youtube-Metadata.ps1 -Urls "https://www.youtube.com/watch?v=VIDEO_ID" -Topic "SetupCheck" -OutputFolder "D:\downloads"
```

- A missing `yt-dlp.exe` or a missing JavaScript runtime shows up in this call
- The shared verification in `SETUP.md` covers the tag writer
