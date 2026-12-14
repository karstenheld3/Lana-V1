#Requires -Version 5.1
[CmdletBinding()]
param(
  [switch]$Live,
  [string]$CacheDir
)
Set-StrictMode -Version 2.0
$ErrorActionPreference = 'Stop'
if ($Live -and -not $CacheDir) {
  throw 'CacheDir is required when Live is specified. Choose an isolated writable test directory.'
}
$python = if ($env:HOSTING_PYTHON) { $env:HOSTING_PYTHON } else { (Get-Command python).Source }
& $python -c "import dns, idna, pytest"
if ($LASTEXITCODE -ne 0) {
  throw 'Python test dependencies are missing. Run: python -m pip install -r requirements.txt in the hosting skill folder.'
}
$testPath = Join-Path $PSScriptRoot 'test_diagnostic_tools.py'
$environment = $env:HOSTING_TEST_CACHE
if ($Live) {
  $env:HOSTING_LIVE_TESTS = '1'
  $env:HOSTING_TEST_CACHE = $CacheDir
} else {
  $env:HOSTING_LIVE_TESTS = $null
  $env:HOSTING_TEST_CACHE = $null
}
$env:PYTHONUTF8 = '1'
$env:PYTHONIOENCODING = 'utf-8'
$pytestArgs = @('-m', 'pytest', $testPath, '-q', '--no-header', '-p', 'no:cacheprovider')
if (-not $Live) { $pytestArgs += @('-n', 'auto') }
& $python @pytestArgs
$exitCode = $LASTEXITCODE
if ($Live) {
  $env:HOSTING_LIVE_TESTS = $null
  $env:HOSTING_TEST_CACHE = $environment
}
Write-Host "RESULT pytest_exit=$exitCode"
exit $exitCode
