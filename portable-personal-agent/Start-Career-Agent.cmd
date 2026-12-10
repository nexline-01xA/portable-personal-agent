@echo off
cd /d "%~dp0apps\career-agent"
where py >nul 2>nul
if errorlevel 1 (
  echo Install Python 3.12 with the Windows Python launcher, then retry.
  pause
  exit /b 1
)
py -3.12 server.py %*
if errorlevel 1 pause
