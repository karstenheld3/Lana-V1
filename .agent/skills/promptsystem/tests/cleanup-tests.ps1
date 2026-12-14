# Test harness for cleanup.ps1 (WFREASONING-TP01 Category 4). Helpers only until TK-051 adds the test cases.
# Usage: pwsh -NoProfile -NonInteractive -File cleanup-tests.ps1

$ErrorActionPreference = 'Stop'
$scriptRoot = $PSScriptRoot
$cleanupScript = Join-Path $scriptRoot '..\cleanup.ps1'

# Builds one fixture item per cleanup category 1-7, plus decoys that must survive a scan (archive, protected, single-_ files, an INFO file with markers).
# Returns the fixture root path. Categories match workflows/cleanup.md Auto-Delete Categories 1-7.
function New-CleanupFixtureTree([string]$Root) {
  if (Test-Path -LiteralPath $Root) { Remove-Item -LiteralPath $Root -Recurse -Force }
  $null = New-Item -ItemType Directory -Path $Root -Force
  $utf8NoBom = [System.Text.UTF8Encoding]::new($false)

  # Category 1: agent temp files and folders
  $null = New-Item -ItemType Directory -Path (Join-Path $Root '_agentwork_outer\.tmp_jpgs') -Force
  Set-Content -LiteralPath (Join-Path $Root '_agentwork_outer\.tmp_jpgs\page_001.jpg') -Value 'x' -Encoding utf8
  Set-Content -LiteralPath (Join-Path $Root '.tmp_leftover_143022.ps1') -Value '# leftover' -Encoding utf8
  Set-Content -LiteralPath (Join-Path $Root 'stray.tmp') -Value 'x' -Encoding utf8

  # Category 2: Python build artifacts
  $null = New-Item -ItemType Directory -Path (Join-Path $Root '__pycache__') -Force
  Set-Content -LiteralPath (Join-Path $Root '__pycache__\module.cpython-311.pyc') -Value 'x' -Encoding utf8
  Set-Content -LiteralPath (Join-Path $Root 'module.pyc') -Value 'x' -Encoding utf8

  # Category 3: improve workflow backups
  Set-Content -LiteralPath (Join-Path $Root 'document_v1.md') -Value '# old version' -Encoding utf8
  Set-Content -LiteralPath (Join-Path $Root 'document_DEFERRED_IMPROVEMENTS.md') -Value '# deferred' -Encoding utf8

  # Category 4: MCP config backups
  $null = New-Item -ItemType Directory -Path (Join-Path $Root 'mcp_config_dir') -Force
  Set-Content -LiteralPath (Join-Path $Root 'mcp_config_dir\mcp_config.json._backup_20261124') -Value '{}' -Encoding utf8

  # Category 5: review output files
  Set-Content -LiteralPath (Join-Path $Root 'topic_CRITIQUE.md') -Value '# critique' -Encoding utf8
  Set-Content -LiteralPath (Join-Path $Root 'topic_FACT-CHECK.md') -Value '# fact-check' -Encoding utf8

  # Category 6: workflow scaffolding (__*.md, legacy STRUT_*.md); single-_ files and STRUT_TEMPLATE.md must survive
  Set-Content -LiteralPath (Join-Path $Root '__STRUT_TOPIC.md') -Value '# scaffolding' -Encoding utf8
  Set-Content -LiteralPath (Join-Path $Root 'STRUT_LEGACY.md') -Value '# legacy scaffolding' -Encoding utf8
  Set-Content -LiteralPath (Join-Path $Root '_TASKS_TOPIC.md') -Value '# deliverable, keep' -Encoding utf8
  Set-Content -LiteralPath (Join-Path $Root '_STRUT_TOPIC.md') -Value '# deliverable, keep' -Encoding utf8
  Set-Content -LiteralPath (Join-Path $Root 'STRUT_TEMPLATE.md') -Value '# skill resource, keep' -Encoding utf8

  # Category 7: agent work folders
  $null = New-Item -ItemType Directory -Path (Join-Path $Root '_agentwork\.tmp_data') -Force
  Set-Content -LiteralPath (Join-Path $Root '_agentwork\__CARD_TOPIC-Fails.md') -Value '# fails card' -Encoding utf8

  # INFO verification markers; umlauts built from char codes so the source file itself stays ASCII-only
  $ue = [char]0xFC; $oe = [char]0xF6; $dash = [char]0x2013
  $infoText = "# Fixture Info`n`nFinding one [VERIFIED] by source A.`nFinding two VERIFIED, by source B.`nUmlaut check: Gr${ue}sse, M${oe}glichkeit, Pr${dash}fung."
  [System.IO.File]::WriteAllText((Join-Path $Root '_INFO_FIXTURE.md'), $infoText, $utf8NoBom)

  # Decoys that must NOT be touched: matching names inside _archive_gitignore and a protected-location folder
  $archiveFolder = Join-Path $Root '_archive_gitignore'
  $null = New-Item -ItemType Directory -Path $archiveFolder -Force
  Set-Content -LiteralPath (Join-Path $archiveFolder '__STRUT_TOPIC.md') -Value '# archived, never scanned' -Encoding utf8
  $protectedFolder = Join-Path $Root 'protected_location'
  $null = New-Item -ItemType Directory -Path $protectedFolder -Force
  Set-Content -LiteralPath (Join-Path $protectedFolder '__STRUT_TOPIC.md') -Value '# protected, never scanned' -Encoding utf8

  return $Root
}

# Sorted relative paths of every file and directory under Root, for before/after comparison (TC-42).
function Get-TreeSnapshot([string]$Root) {
  $items = Get-ChildItem -LiteralPath $Root -Recurse -Force -ErrorAction SilentlyContinue
  $retVal = @($items | ForEach-Object { $_.FullName.Substring($Root.Length).TrimStart('\', '/') } | Sort-Object)
  return $retVal
}

# Finds one contract line of the form "GUARD: [Name] OK. ..." or "GUARD: [Name] FAIL: ..." and checks its state.
function Assert-Guard([string[]]$Lines, [string]$Name, [string]$State) {
  $pattern = "^GUARD: $([regex]::Escape($Name)) "
  $line = @($Lines | Where-Object { $_ -match $pattern })[0]
  if (-not $line) { return $false }
  if ($State -eq 'OK') { return $line -match "^GUARD: $([regex]::Escape($Name)) OK\." }
  return $line -match "^GUARD: $([regex]::Escape($Name)) FAIL:"
}

if ($MyInvocation.InvocationName -ne '.') {
  Write-Output 'cleanup-tests.ps1 helpers loaded (New-CleanupFixtureTree, Get-TreeSnapshot, Assert-Guard). Test cases TC-39 to TC-46 added in WFREASONING-TK-051.'
}
