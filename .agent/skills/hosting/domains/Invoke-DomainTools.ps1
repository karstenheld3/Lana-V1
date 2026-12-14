#Requires -Version 5.1
[CmdletBinding()]
param(
  [Parameter(Mandatory = $true)]
  [ValidateSet('exists', 'registrar', 'contacts', 'hosting', 'technology')]
  [string]$Operation,
  [Parameter(Mandatory = $true)]
  [string]$InputFile,
  [Parameter(Mandatory = $true)]
  [string]$OutputFile,
  [string]$InputEncoding = 'utf-8-sig',
  [switch]$Force,
  [switch]$Excel,
  [int]$MaxRecords = 1000,
  [int]$MaxRequests = 2000,
  [int]$TimeoutSeconds = 15,
  [double]$DelaySeconds = 1.0,
  [string]$CacheDir
)
Set-StrictMode -Version 2.0
$ErrorActionPreference = 'Stop'
$python = if ($env:HOSTING_PYTHON) { $env:HOSTING_PYTHON } else { (Get-Command python -ErrorAction Stop).Path }
& $python -c "import dns, idna"
if ($LASTEXITCODE -ne 0) {
  throw 'Python dependencies are missing. Run: python -m pip install -r requirements.txt in the hosting skill folder.'
}
$scriptPath = Join-Path $PSScriptRoot 'domain_tools.py'
$forwarded = @(
  $scriptPath, $Operation,
  '--input-file', $InputFile,
  '--output-file', $OutputFile,
  '--input-encoding', $InputEncoding,
  '--max-records', $MaxRecords,
  '--max-requests', $MaxRequests,
  '--timeout-seconds', $TimeoutSeconds,
  '--delay-seconds', $DelaySeconds
)
if ($Force) { $forwarded += '--force' }
if ($Excel) { $forwarded += '--excel' }
if ($CacheDir) { $forwarded += @('--cache-dir', $CacheDir) }
$env:PYTHONUTF8 = '1'
$env:PYTHONIOENCODING = 'utf-8'
& $python @forwarded
exit $LASTEXITCODE
