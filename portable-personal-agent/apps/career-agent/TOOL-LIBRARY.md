# Waypoint tool library

Waypoint selects tools from natural language requests. The desktop validates each request and asks for review when needed. The local model can ask for missing details.

| Tool | Capability | Parameters |
| --- | --- | --- |
| web_search | Search Google, YouTube or Maps | query (search terms), engine (optional: google, youtube or maps) |
| play_youtube | Find and open a playable YouTube video | query (song or video title and artist) |
| media_control | Control active media or volume | action (volume_up, volume_down, mute, play_pause, next_track or previous_track) |
| open_app | Open an installed Windows application | app (installed app name) |
| open_url | Open a website | url (complete HTTP or HTTPS URL) |
| list_apps | List installed applications | None |
| list_windows | List open windows | None |
| window_control | Control an open window | window (window name or ID), operation (focus, minimize, maximize, restore or close) |
| status | Show computer status | None |
| find_files | Find files in enabled folders | query (filename or glob) |
| recent_files | List recent files | None |
| read_file | Read a supported document | path (existing full path) |
| summarize_file | Summarize a supported document | path (existing full path) |
| open_file | Open a supported file | path (existing full path) |
| open_folder | Open an enabled folder | path (existing full path) |
| create_folder | Create a folder | path (new full path) |
| create_note | Create a text note | title (note title), content (note content) |
| copy_file | Copy a file | source (existing full path), destination (new full path) |
| move_file | Move or rename a file | source (existing full path), destination (new full path) |
| inspect_app | Inspect accessible controls in a window | window (app or window name) |
| type_in_app | Type into the single editable field of an app | window (app or window name), text (literal text) |
| type_text | Type into a control from a prior inspection | snapshot (inspection ID), control (control ID), text (literal text) |
| click_control | Click a control from a prior inspection | snapshot (inspection ID), control (control ID) |
| whatsapp_draft | Open a WhatsApp chat | number (exact contact name or international number), text (optional: draft text) |
| whatsapp_send | Send a WhatsApp message | number (exact contact name or international number), text (message body) |
| whatsapp_call | Start a WhatsApp call | number (exact contact name or international number), video (optional boolean) |
| whatsapp_file | Share a file on WhatsApp | number (exact contact name or international number), path (existing full path) |
| send_email | Send email using the connected account | to (email address), subject (subject), body (message body) |
| personal_task | Add a personal task | name (task title) |
| complete_task | Mark a personal task complete | name (task title) |
| personal_memory | Save a fact the user asked to remember | name (fact) |
| personal_list | List saved tasks or memories | kind (task or memory) |
