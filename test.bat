@echo off
pushd "%~dp0"
if not exist ".venv\Scripts\python.exe" (
  echo [INFO] .venv not found - running InstallBuildTools.bat...
  call "%~dp0InstallBuildTools.bat" /noPause
  if errorlevel 1 exit /b 1
)
.venv\Scripts\python.exe -c "import sys" >nul 2>nul
if errorlevel 1 (
  echo [ERROR] .venv is broken ^(its base Python is missing^). Delete .venv and rerun test.bat to rebuild it.
  popd
  exit /b 1
)
.venv\Scripts\python.exe -m pytest -n auto -m "not live" --tb=short -q %*
popd
