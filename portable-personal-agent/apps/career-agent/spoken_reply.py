"""Speak plain text locally, while command recording is paused."""
import sys
import interaction  # Configure the existing portable Windows dependencies.
import pythoncom
import win32com.client
pythoncom.CoInitialize()
try:
    text=sys.stdin.read(800)
    voice=win32com.client.Dispatch('SAPI.SpVoice')
    voice.Speak(text,16)  # SVSFIsNotXML: treat all output as literal text.
finally:pythoncom.CoUninitialize()
