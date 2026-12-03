# Waypoint voice upgrade — 3 December 2026

## Start on this laptop
The installed app is updated in place. Open Start-Personal-Agent.cmd, refresh the assistant, and choose Start listening under Talk to Waypoint. Choose English for English commands, Hindi for Hindi speech, or Automatic for mixed speech. The command router is primarily English; multilingual transcription does not imply every Hindi action is supported.

## Install on another Windows PC
Install Python 3.12, extract the entire package, run Setup-All.cmd once, then Start-Personal-Agent.cmd. If upgrading voice only, run Setup-Voice.cmd. Setup downloads dependencies and the approximately 484 MB Whisper Small model. Internet is required for setup; recognition then runs locally. Downloaded runtimes are not relocatable: rerun setup after moving to a different computer or folder.

## Changes
- Replaces the small English Vosk recognizer with pretrained multilingual Whisper Small, using faster-whisper and CPU int8 inference in an isolated environment.
- Keeps the speech worker loaded between requests; voice audio is processed in memory, not retained as recordings by the app.
- Uses speech activity filtering, quiet-input detection, longer pause tolerance, language selection and a microphone level meter.
- Uncertain transcripts stay in the editor for correction instead of triggering an action.
- Natural speech mode starts only when the user presses Start listening. Stops after ten minutes or when leaving the assistant page. Calls and messages keep their recipient/action review.
- Saves explicit name, target role, reply language and reply length preferences; supports listing preferences and forgetting exact saved memories.
- Includes the WhatsApp window restoration and duplicate-control repairs.

## Validation and limits
101 backend tests and JavaScript voice checks passed. Five generated Microsoft Ravi (Indian English) recordings were tested locally: Open Chrome, Open WhatsApp, a call to a saved contact, a Python interview web search, and a target-role preference. Four were transcribed correctly ignoring punctuation. a call to a saved contact was misheard and flagged for review; Open Chrome was correct but also flagged for review. Silence produced no command. Cold first recognition took about 17 seconds; later examples took roughly 4–6 seconds on this Ryzen 5 laptop. Synthetic recordings do not establish accuracy on the user's live microphone, accent, background noise, or Hindi speech. No custom training or user-voice dataset was performed.

The source package excludes personal databases, contacts, credentials, test recordings, installed libraries and model weights. GitHub includes source and setup instructions, not private runtime data.

## Windows wake listener
Say Hey Waypoint or Hey Computer, wait for the beep, then speak an English command. Enable/disable it in Talk to Waypoint. Once enabled it resumes when the Waypoint server starts, even without a browser open. It does not start Windows or wake a sleeping laptop. Say the wake phrase, wait for the beep, then say stop listening to disable it; the off button is also available. Live wake recognition accuracy has not been verified. The lightweight Vosk model detects only the wake phrase; Whisper recognizes commands.

The native listener shows a green screen border and Listening badge after the wake phrase, blue while processing, and amber for review or unclear speech. The indicator is click-through and covers the primary display. It disappears when idle/off; review notices fade after five seconds.

## Command execution repair
File Explorer now routes to app activation before the generic file-opening rule. Wake detection uses partial recognition and a short rolling audio buffer to retain commands spoken with the wake phrase. The overlay displays recognized commands, actual results, errors and pending review; spoken results use local Windows speech. Per-command errors recover instead of terminating the listener. Stop-listening also disables the saved startup preference. 107 backend tests and voice JavaScript checks passed. A generated Indian English recording of Hey computer, open file explorer was transcribed and normalized correctly with no review flag. A separate live command opened and focused a verified Explorer window. Live end-to-end microphone timing and accuracy remain unverified.

## Confidence gating repair
Exact app-opening commands for Explorer, WhatsApp, Chrome, Notepad, Calculator and Edge are allowed despite low ASR confidence. Other uncertain text remains blocked, except call/message requests which only prepare existing reviewed actions. Short WhatsApp messages (up to 160 characters) and calls are read back and can be confirmed using the exact recipient phrase; unclear, mismatched, expired or duplicate confirmations do not execute. Both browser and Windows voice paths share this policy. 111 backend tests passed. Low-confidence Open file explorer and Open WhatsApp requests were executed through VoiceSession and verified against real windows. No calls or messages were sent during this repair. Named-song requests open YouTube search results; automatic song selection/playback is not implemented. Play music/pause music operate the existing Windows media-session toggle and do not verify playback.
