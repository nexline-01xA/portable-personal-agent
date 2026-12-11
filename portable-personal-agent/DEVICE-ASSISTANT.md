# Waypoint — Windows assistant + phone companion

> Current release: see [VOICE-UPGRADE.md](VOICE-UPGRADE.md). Older dated test notes below are historical. A later live check verified WhatsApp entered its in-call state.

## December 10 — Calls, file sharing and music

Use the simple Assistant page or the paired phone browser:

- `Call "Contact Name" on WhatsApp` or `Make a WhatsApp call to "Contact Name"` — prepares a voice call to one exact contact. `Video call "Contact Name"` requests video. Review and approve before WhatsApp is activated.
- `Share "<enabled folder>\resume.pdf" with "Contact Name" on WhatsApp` — shares one file from an enabled folder. Files over 100 MB and paths outside the enabled folders are rejected. Review the recipient and filename before approving.
- `Play Blinding Lights by The Weeknd` — looks up one YouTube result and opens its player. `Play music` opens a popular mix. `Pause`, `Resume`, `Next song`, and `Previous song` control the active Windows media player.
- `Google [question or topic]` / `Search the web for [query]` opens Google results. `Find [place] on Google Maps`, `Search Maps for [place]`, and `Directions to [destination] using Google Maps` open the matching map or directions page. `Search YouTube for [video or topic]` opens YouTube results.
- Ordinary questions and topic prompts now use the assistant's conversation path, including a one-word topic such as `Laniakea`; computer actions still go through the reviewed action planner. Answer quality depends on the selected local model or connected AI provider. A browser search opens Google results; Waypoint does not claim to summarize live web pages.
- Voice wake activates only when a second, unrestricted speech pass confirms the standalone word `Waypoint` at the start. Partial guesses and words such as `W`, `whatever`, or `waypointing` do not activate it. The green border confirms the listener is armed; blue indicates command processing and amber indicates review or an unclear transcript.

Install YouTube lookup support with `Setup-All.cmd` on a fresh PC. Calls and sends require WhatsApp Desktop signed in and accessible. Pending actions now appear in a separate review card directly above the command box so Confirm stays visible without scrolling the conversation. Dictation now strips common wake-word transcription errors such as “Point, call…” and routes the call directly instead of passing it to the model planner. A successful action means the app control was invoked, not that a person answered, a message/file was delivered, or audio played. Wake-word listening is controlled by the Windows listener toggle; browser Dictate is user-started.

## December 3 calling repair

The WhatsApp adapter now identifies the visible WebView through its WhatsApp parent process, recognizes populated search fields and contact-grid rows, waits for search results and keyboard focus, and verifies the opened recipient header. A live check opened a saved contact's chat and found one enabled, invokable Voice call button. No test call was placed; ringing and connection remain unverified. Already-open verified chats skip contact search. Call-menu activation without a verified call option now reports failure rather than success. The current backend suite passes 95 tests, including wrong-recipient and ambiguous-control checks.

## December 2 update

The installed local AI now runs through the signed Ollama CPU runtime and has answered questions successfully. The earlier runtime-blocked note below is historical. Start listening enables a ten-minute voice session using the Waypoint wake phrase; physical microphone capture still needs verification. Personal workspace now stores contacts, tasks and memories locally.

Messages & calls accepts `call` followed by a name or number. Enter prepares a voice call. Choose the country code for a ten-digit number (India +91 is visibly selected by default), or enter an explicit international number beginning with +. Review the final recipient and approve the action. Empty messages are accepted for calls and Open chat. Errors remain beside the form. The live call-review endpoint was verified without dialing; actual WhatsApp call connection and message delivery remain unverified.

Use Start-Personal-Agent.cmd to start or reopen the background service. A fresh Windows installation needs Python and Setup-All.cmd, which downloads the local AI and speech components. Settings JSON backup covers career data only; stop the service before copying the full database to preserve personal contacts, tasks and memories. Encrypted connection credentials must be configured again on another PC. Phone access is a paired browser companion while this PC stays on, not unrestricted native phone control.

Run **Start-Personal-Agent.cmd**. Open **http://127.0.0.1:8765/#assistant**.

This edition performs real actions on Windows. The placement workspace remains available from the sidebar, but is no longer the whole product.

## Computer commands

- `Computer status` — computer name, OS, CPU count, disk space, enabled folders.
- `Find resume` or `Find *.pdf` — actual filename search in enabled folders.
- `Recent files` — recently modified files from a bounded scan.
- `Read C:\path\notes.txt` — preview a supported plain-text file.
- `Open Chrome and WhatsApp`, `Open calculator`, `Open notepad`, `Open explorer` — request a real Windows app launch.
- `Open folder C:\Users\user\Downloads` — request opening an enabled folder.
- `Open https://example.com` — request opening a website on the computer.
- `Google Python interview questions` — request a browser search.
- `Create note Interview prep: Practice SQL joins` — create a real text file after review.

The installed-app catalog discovers Windows apps (145 on the development PC). Additional tools list and focus/minimize/maximize/close visible windows; read PDF, DOCX and text documents; create folders; copy/move files without overwriting; and execute up to four validated steps. General conversation and document summarization use the optional local model. On this PC Windows Smart App Control blocks that runtime, so those AI features are currently unavailable. No OS security setting was disabled. Deterministic computer commands and local microphone transcription work independently.

Local app/browser launches run immediately. File writes and closing windows require review. Remote actions follow the pairing permissions below. Notes are created exclusively in `Waypoint Notes` under the first enabled folder; existing files are never overwritten. Windows may restore an app's previous session when it opens.

Default folders are Documents, Downloads, Desktop if present, and this project. Override them explicitly:

```text
Start-Personal-Agent.cmd --allow-root "C:\MyWork" --allow-root "C:\Users\user\Downloads"
```

Hidden folders, dependency directories, known credential filenames, key files, and databases are excluded. The filter cannot identify every possible secret in an otherwise ordinary text file. Search is bounded to 15,000 candidate files or three seconds; the UI reports partial results. Text preview is limited to 100 KB. PDF text extraction supports up to 40 pages and DOCX text is supported; scanned PDFs require OCR, which is not included.

## Android and iPhone browser access

1. On a fresh installation, run `Setup-Phone-Access.ps1` once. It downloads a pinned Windows x64 Cloudflare client from its official GitHub release and verifies SHA-256. No Windows service is installed.
2. Open **Phone access** in Waypoint. Click **Start phone access**.
3. Open the resulting HTTPS link in Safari or Chrome on the phone.
4. On the computer, choose whether to trust this phone and generate a pairing code. Enter that code and a device name on the phone.
5. Try **Computer status**. Then request a file search, preview, app launch, or new note.

Default pairing permits computer status and file names. File content, writes, and launches need approval on the computer. Selecting **Trust this phone** when generating a code delegates review of that phone's own bounded actions to the phone. It does not allow arbitrary commands or access outside enabled folders. This option makes remote use possible while away from the PC.

Codes expire after five minutes, permit eight attempts, and work once. Sessions expire after 24 hours or server restart. Phone tokens are stored only in that browser tab's session storage; the server holds hashes in memory. Revoke devices from the computer. Revocation also cancels their queued actions. **Stop & revoke all phones** stops the relay and removes all phone access.

Phone traffic, including approved file previews, passes through Cloudflare's HTTPS relay. Do not assume this is end-to-end encryption beyond the relay operator. The gateway is separate from the desktop server and never serves the desktop session token, career exports, pairing-code creation, or unrestricted approval APIs.

The computer must remain awake and the server must stay running. The URL changes after starting a new tunnel. Quick Tunnels are temporary development infrastructure with no uptime guarantee, not a production hosting service. See [Cloudflare Quick Tunnels](https://developers.cloudflare.com/tunnel/get-started/quick-tunnels/).

## Voice

Click **Microphone**, allow browser microphone access, speak, then click **Stop & transcribe**. Up to 30 seconds is transcribed on the PC with Vosk. Review the text and press Send. Audio is held in memory, not saved. On phones, audio passes through the HTTPS relay before local transcription. Use Chrome/Edge on Windows or Safari/Chrome on the phone. Fresh installations require `Setup-Voice.cmd` once. No background listening or wake word is implemented.

Synthetic audio saying “Open Google Chrome” was transcribed correctly. Physical microphone hardware and phone capture still require device testing.

## Technical boundaries and verification

This is a single-user personal assistant, not a hardened hosted SaaS. Two servers listen only on loopback: desktop on 8765, phone gateway on 8768. Only the phone gateway is relayed. Both enforce explicit Host/Origin checks; desktop API calls require a random per-launch token, phone calls require a distinct paired-device token. File paths are resolved against enabled roots; action parameters are revalidated at execution. The model never supplies executable shell text. Local malware running as the same OS user is outside this security boundary.

Pending actions and phone credentials are memory-only and disappear on restart. Desktop audit entries persist separately in SQLite and are excluded from career exports/restores. Audit entries record actor/tool/status and bounded metadata, not file contents or note bodies. Concurrent approval decisions are serialized and consume an action once. The filesystem checks are not a sandbox against another local process actively replacing paths during an operation.

Run `python -m unittest -v test_agent test_desktop` inside `apps/career-agent`: **44 tests pass**, covering career workflows, actual filesystem reads/writes, traversal and symlink rejection, no-overwrite notes, approval/replay/expiry, pairing, credential separation, phone action ownership, trusted delegation, and revocation. Browser QA also exercised real file search, text preview, and approved app-launch requests. Microphone recognition and physical iPhone/Android operation require device-side testing; do not describe them as verified.

The supplied older FastAPI/device WebSocket stack remains separate. This desktop edition uses a direct local tool executor and dedicated phone gateway; it does not pretend the original remote bridge was already production-ready.

For a commercial product, validate demand and finish reliable hosting, installer/update management, permissions UX, auditing/retention controls, and cross-device tests. No payment processing, license enforcement, or revenue is implemented or claimed.


## Messages, calls, typing, and cloud AI (November 20 update)

The sidebar now includes Messages & calls, Type & control, and AI connection.

- **Email:** configure an SMTP account (TLS 465 or STARTTLS 587). Review recipient, subject and body before sending. A successful result means the mail server accepted submission; it does not mean delivered or read. No automatic retries. SMTP OAuth is not implemented; use a provider-supported app password/SMTP credential. Account setup is local-only.
- **WhatsApp:** enter a full international phone number and message, or choose Voice call. An approved action opens the exact chat, checks accessible recipient and draft controls, then invokes Send/call only if matched. Unsupported accessibility or saved names instead of a number stop automation. Manual completion may be necessary. This adapter is experimental; successful external delivery and calls have not been tested.
- **Typing:** inspect an open app, select an accessible Edit/Document control, enter text and review. Only empty fields accepting ValuePattern can be filled; contents are verified after writing. No Enter key is pressed. Named buttons supporting InvokePattern can be reviewed and invoked separately. Snapshots expire in three minutes, are single-use, and are checked against the original window/control identities. This is not arbitrary visual computer use.
- **AI:** explicitly connect OpenAI or Gemini with your own API key and enabled model ID. Prompts, recent history, app names, enabled roots, and documents requested for summarization then go to that provider. This does not use a ChatGPT subscription or the Codex session. API billing is separate. No provider request has been tested with a real key.

Connections are stored in data/connections.dpapi using Windows user-bound encryption. They do not travel in workspace exports; reconnect after moving to another computer. Conversation history and pending action previews can contain message text. Do not share the workspace database as if it contained no private data.

On a fresh machine run Setup-Desktop-Control.cmd, Setup-Voice.cmd and Setup-Phone-Access.ps1 for the desired optional components. The source ZIP excludes downloaded models, runtime dependencies, credentials and personal databases.

Verified: 55 automated tests, JavaScript/Python syntax, live UI rendering of the new screens. Native messaging/call delivery requires a user-selected recipient and explicit test authorization; no external message or call was sent during development.

Primary integration references: [WhatsApp click to chat](https://faq.whatsapp.com/5913398998672934), [pywinauto UI controls](https://pywinauto.readthedocs.io/en/latest/code/pywinauto.controls.uiawrapper.html), [OpenAI Chat Completions](https://developers.openai.com/api/reference/resources/chat/subresources/completions/methods/create), [Gmail SMTP](https://developers.google.com/workspace/gmail/imap/imap-smtp).
