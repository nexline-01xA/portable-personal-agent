# device-agent (Phase 3 — not yet implemented)

This will be a small process that runs on the user's laptop:

1. Opens a persistent **outbound** connection to the backend at startup
   (WebSocket, with long-poll fallback) — no inbound port ever required.
2. Registers this machine's capabilities (`filesystem`, `clipboard`,
   `system`, `development`) with the backend.
3. Listens for job assignments pushed down that connection and executes
   only the capability-scoped, allow-listed operations described in
   `docs/ARCHITECTURE.md`.

Planned structure:

```
device-agent/
    agent.py            entrypoint: connect, register, listen, execute
    capabilities/
        filesystem.py    indexed-folder search, file read (Level 0/1)
        clipboard.py      read/write clipboard (Level 1)
        system.py         status, allow-listed commands (Level 2/3)
        development.py    git/docker/test commands from an explicit allowlist
```

Every file in `capabilities/` currently raises `NotImplementedError` — this
is scaffolding to hold the shape of the architecture, not working code.
