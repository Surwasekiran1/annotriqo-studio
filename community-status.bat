@echo off
setlocal
cd /d "%~dp0"
py -3.12 scripts\community.py status
if errorlevel 1 (
  echo Operation failed. Read the error above.
  pause
  exit /b 1
)
pause
