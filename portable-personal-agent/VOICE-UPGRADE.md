# Waypoint assistant update — 10 December 2026

## December 10 — use the matching Windows runtime

- Desktop accessibility depends on the bundled `pywin32` bridge for CPython 3.12. Starting the server with Python 3.14 produced a misleading “Run Setup-Desktop-Control.cmd” message even though the dependencies were present.
- The Windows start and setup commands now explicitly use Python 3.12. With that runtime, Waypoint successfully initializes Windows UI Automation.

## December 10 — quick launch on Windows and phones

- Press `9` once to hide the green listening banner without turning off wake listening. Type `999` quickly to open Waypoint. The keyboard hook sees only the 9 key and does not suppress or store it; banner dismissal still works when the 999 opener is switched off. Waypoint must be running.
- The phone companion is now an installable PWA for current Android and iPhone browsers. Android can install from Chrome; on iPhone, open the link in Safari and choose Share → Add to Home Screen. Android launchers may also show a “New command” shortcut when the Waypoint icon is held.
- A paired phone keeps its device token locally on that phone so the installed app can reopen its session. The service worker caches only the phone UI shell, never command results or tokens; actions still need the computer, network, and phone relay.
- Phone apps cannot install a system-wide keyboard hook. The phone’s 999 sequence works only while the Waypoint page is open and no text field is focused; the home-screen icon is the normal launch shortcut.
- The current Cloudflare Quick Tunnel URL is temporary and may change after the computer app restarts. If an installed icon no longer connects, start Phone access again and open the new URL before pairing again.

## December 10 — WhatsApp files, calls and songs

- Fixed the general-question fallback: a topic prompt such as `Laniakea` now uses conversational AI instead of being rejected as an invalid computer-action plan. The response comes from the selected local model or connected AI provider.
- Added Google Maps search and directions commands, plus Google, Maps, and YouTube shortcuts on the simple Assistant page. These open the corresponding browser results; live-page reading and Google-account actions are not implied.
- WhatsApp chat discovery now traverses no-ID WebView containers, can open the Chats tab or a unique Search control, and uses keyboard entry only after Windows confirms that the unique chat-search field has focus. The exact contact and chat header must still be verified before a reviewed call/send action can proceed.
- Native voice wake now requires two recognizers to agree on the standalone word `Waypoint` at the start of a finalized speech segment; the second pass uses unrestricted English recognition and a confidence threshold. Partial guesses, `W`, `whatever`, and `waypointing` do not activate it. A short rolling audio buffer preserves a command spoken immediately after the wake word. The Windows listener shows a green border and phrase label while armed, then a blue border while processing and amber for review or unclear speech.

- Added direct YouTube song lookup: say `play <song> by <artist>` to open the first matching song page, or `play music` to open a popular music mix. YouTube playback depends on browser/network availability and may require pressing Play; Waypoint does not claim it can verify the song is audible. `play`, `pause`, `resume`, `next song`, and `previous song` control the active Windows media session.
- WhatsApp supports `call <exact contact> on WhatsApp`, `make a WhatsApp call to <contact>`, and `video call <contact>`. It selects an exact contact, verifies the active chat header and call control, then requests the call. Review is required first. Waypoint reports that a call was requested; check WhatsApp to confirm ringing or connection.
- WhatsApp file sharing supports `share <full file path> with <exact contact> on WhatsApp` or `send <full file path> to <contact>`. The path must be inside an enabled folder and the file must be at most 100 MB. The approval card shows the recipient and filename before the app selects and sends it. The result reports that WhatsApp accepted the send, not that the recipient received it.
- The assistant page now includes direct command starters and clearer examples for calls, file sharing and songs. Pending calls and sends appear in a dedicated review card directly above the command box rather than inside the scrolling conversation. Paired phone-browser commands can prepare the same computer actions; depending on pairing, review stays on the PC or is available on the trusted phone.
- Speech routing removes common wake-word transcription errors (for example, “Point, Call, Contact”) and normalizes commas after the command verb, so WhatsApp calls reach the deterministic reviewed call path instead of the model planner.
- Fresh Setup-All installs the pinned YouTube lookup library. The source remains portable; downloaded libraries are not included in the source archive.
- The wake listener is armed to start with Waypoint. A constrained keyword pass detects candidates; an unrestricted English pass must also confirm `Waypoint` as the first word with adequate confidence. This rejects false keyword guesses from short sounds such as `W`.

WhatsApp Desktop must be installed and signed in, and its controls must be exposed through Windows accessibility. Contact names must match exactly; the number must be complete and international. If the app cannot verify the chat or control, it stops and reports the specific failure. No external call or message was placed during this update.

## Voice upgrade — 3 December 2026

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
Say the standalone word `Waypoint`, wait for the beep, then speak an English command. A second unrestricted speech pass confirms the keyword before the listener activates. Other words beginning with W and partial recognition hypotheses do not activate it. Enable/disable it in Talk to Waypoint. Once enabled it resumes when the Waypoint server starts, even without a browser open. It does not start Windows or wake a sleeping laptop. Say `Waypoint, stop listening` to disable it; the off button is also available. The lightweight Vosk model detects candidates; the second Vosk pass confirms the keyword and Whisper recognizes commands.

The native listener shows a green screen border and Listening badge after the wake phrase, blue while processing, and amber for review or unclear speech. The indicator is click-through and covers the primary display. It disappears when idle/off; review notices fade after five seconds.

## Command execution repair
File Explorer now routes to app activation before the generic file-opening rule. Wake detection requires a finalized exact `Waypoint` token and a short rolling audio buffer retains commands spoken with the wake word. The overlay displays recognized commands, actual results, errors and pending review; spoken results use local Windows speech. Per-command errors recover instead of terminating the listener. Stop-listening also disables the saved startup preference. 107 backend tests and voice JavaScript checks passed. A generated Indian English recording of Hey computer, open file explorer was transcribed and normalized correctly with no review flag. A separate live command opened and focused a verified Explorer window. Live end-to-end microphone timing and accuracy remain unverified.

## Confidence gating repair
Exact app-opening commands for Explorer, WhatsApp, Chrome, Notepad, Calculator and Edge are allowed despite low ASR confidence. Other uncertain text remains blocked, except call/message requests which only prepare existing reviewed actions. Short WhatsApp messages (up to 160 characters) and calls are read back and can be confirmed using the exact recipient phrase; unclear, mismatched, expired or duplicate confirmations do not execute. Both browser and Windows voice paths share this policy. 111 backend tests passed. Low-confidence Open file explorer and Open WhatsApp requests were executed through VoiceSession and verified against real windows. No calls or messages were sent during this repair. Named-song requests open YouTube search results; automatic song selection/playback is not implemented. Play music/pause music operate the existing Windows media-session toggle and do not verify playback.
