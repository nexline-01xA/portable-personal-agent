@echo off
cd /d "%~dp0apps\career-agent"
where py >nul 2>nul
if errorlevel 1 (
  echo Install Python 3.12 with the Windows Python launcher, then retry.
  pause
  exit /b 1
)
py -3.12 -m pip install --target vendor pywinauto==0.6.9 comtypes==1.5.0
if errorlevel 1 goto failed
echo Desktop accessibility control installed.
pause
exit /b 0
:failed
echo Installation failed. Review the error above.
pause
exit /b 1
