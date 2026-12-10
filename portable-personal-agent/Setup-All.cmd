@echo off
cd /d "%~dp0apps\career-agent"
where py >nul 2>nul
if errorlevel 1 (
  echo Install Python 3.12 with the Windows Python launcher, then retry.
  pause
  exit /b 1
)
py -3.12 setup_portable.py
if errorlevel 1 (
  echo Setup failed. Review the error above.
) else (
  echo Ready. Double-click Start-Personal-Agent.cmd.
)
pause
