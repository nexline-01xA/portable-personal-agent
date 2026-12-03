@echo off
cd /d "%~dp0apps\career-agent"
python setup_voice.py
if errorlevel 1 goto failed
echo Whisper multilingual microphone recognition is ready.
pause
exit /b 0
:failed
echo Voice setup failed. Review the error above.
pause
exit /b 1
