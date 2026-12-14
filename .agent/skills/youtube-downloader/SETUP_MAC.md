# YouTube Downloader Setup: macOS

macOS-specific installation steps. The shared steps (PowerShell, mutagen, verification) are in `SETUP.md`; this file adds PowerShell 7, the media binaries, and the Chrome cookie path.

## Table of Contents

- [Prerequisites](#prerequisites)
- [1. PowerShell 7](#1-powershell-7)
- [2. Binaries](#2-binaries)
- [3. Optional: Chrome Cookies](#3-optional-chrome-cookies)
- [4. Verify](#4-verify)
- [5. Known Limits](#5-known-limits)

## Prerequisites

- [ ] `pwsh --version` prints 7 or later
- [ ] `node --version` prints a version; the scripts pass no `--js-runtimes`, so yt-dlp uses its own default runtime, and without one many videos report "This video is not available"

## 1. PowerShell 7

```bash
brew install powershell
```

- PowerShell 5.1 does not exist on macOS; the scripts run under PowerShell 7
- The Homebrew cask is closed: it fails the Gatekeeper check and was removed, so use the formula
- The scripts use `[System.IO.Compression.ZipFile]`, `Invoke-WebRequest`, `Split-Path`, `Get-Process`, and `-ForegroundColor`, all of which exist in PowerShell 7

## 2. Binaries

```bash
brew install ffmpeg yt-dlp node
```

- The scripts resolve `yt-dlp`, `ffmpeg`, and `ffprobe` from `-ToolsFolder` first and from `PATH` second, without the `.exe` suffix
- The auto-download fetches the `yt-dlp_macos` release asset into `[BINARIES_FOLDER]` and marks it executable; it does not download ffmpeg, because the Windows archive holds no macOS binary
- When ffmpeg is missing, the download scripts stop with `ffmpeg not found. Install it with 'brew install ffmpeg' or pass -ToolsFolder.`
- `Download-Youtube-Metadata.ps1` does not download: it stops with `ERROR: yt-dlp not found` when the binary is missing
- `[BINARIES_FOLDER]` is shared with the `video-transcription` skill; both read the same three binaries

## 3. Optional: Chrome Cookies

`-UseCookies` defaults to `$true` and reads the Chrome cookie store from `~/Library/Application Support/Google/Chrome` for age-restricted or member-only content.

- yt-dlp reads the key named `Chrome Safe Storage` from the login keychain with `security find-generic-password`; macOS asks for the login password unless "Always Allow" was chosen
- Chrome may stay open: yt-dlp copies the cookie database before reading it
- The scripts retry without cookies when the output holds `Failed to decrypt with DPAPI`, `cannot decrypt v10 cookies`, or `no key found`
- Chromium forks that store cookies in Apple Passwords (Arc, Dia) cannot be decrypted
- `-ChromeProfile` selects a profile; the default is auto-detected

## 4. Verify

```bash
pwsh -File ./Download-Youtube-Metadata.ps1 -Urls "https://www.youtube.com/watch?v=VIDEO_ID" -Topic "SetupCheck" -OutputFolder "$HOME/downloads"
```

- A missing `yt-dlp` or a missing JavaScript runtime shows up in this call
- The shared verification in `SETUP.md` covers the tag writer

## 5. Known Limits

- No macOS run has been measured; the scripts were made platform-aware on 2026-12-13 and the Windows path is the tested one
- The Chrome keychain prompt appears once per run unless "Always Allow" was chosen
