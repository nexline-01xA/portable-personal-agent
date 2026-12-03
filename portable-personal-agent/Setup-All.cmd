@echo off
cd /d "%~dp0apps\career-agent"
where py >nul 2>nul
if %errorlevel% equ 0 (
  py -3 setup_portable.py
) else (
  python setup_portable.py
)
if errorlevel 1 (
  echo Setup failed. Review the error above.
) else (
  echo Ready. Double-click Start-Personal-Agent.cmd.
)
pause
