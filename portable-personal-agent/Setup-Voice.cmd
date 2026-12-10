@echo off
cd /d "%~dp0apps\career-agent"
where py >nul 2>nul
if errorlevel 1 (
  echo Install Python 3.12 with the Windows Python launcher, then retry.
  pause
  exit /b 1
)
py -3.12 setup_voice.py
if errorlevel 1 goto failed
echo Whisper multilingual microphone recognition is ready.
pause
exit /b 0
:failed
echo Voice setup failed. Review the error above.
pause
exit /b 1
