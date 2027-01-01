@echo off
setlocal
set "PY=%USERPROFILE%\.cache\codex-runtimes\codex-primary-runtime\dependencies\python\python.exe"
if not exist "%PY%" set "PY=python"
"%PY%" -X utf8 "%~dp0analyze35.py" %*
if errorlevel 1 (
  pause
  exit /b 1
)
start "" "%~dp0..\build\analysis35.html"
