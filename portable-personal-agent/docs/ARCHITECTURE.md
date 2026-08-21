# Architecture

## System overview

```
User
  |
Web / Mobile Interface
  |
Agent API (FastAPI)
  |
AI Orchestrator            <- Phase 4, provider-independent (Anthropic/OpenAI/Gemini)
  |
Tool Registry / Permission Engine   <- Phase 2
  |
Connector Layer             <- Phase 5+
  |
  +-- Gmail / Calendar / Drive / Contacts (Google, Phase 5)
  +-- Local filesystem (laptop device agent, Phase 3)
  +-- GitHub (Phase 5)
  +-- iPhone bridge (Phase 6)
  +-- future connectors
```

The AI never executes anything directly. It selects from tools that a
connector has explicitly registered, each with a schema, a permission
level, and audit logging. This file describes the target design for all
8 phases; the "Implemented so far" section at the bottom states what
actually exists today.

## Repository layout

```
portable-personal-agent/
├── apps/
│   ├── web/            Next.js frontend
│   ├── api/             FastAPI backend
│   └── device-agent/    Phase 3 — outbound-only laptop agent
├── packages/
│   ├── agent-core/       Phase 4 — orchestration loop
│   ├── connectors/       Connector base interface + individual connectors
│   └── shared/           Reserved for cross-package types once justified
├── infrastructure/
├── scripts/
├── docs/
├── tests/
├── docker-compose.yml
├── .env.example
└── Makefile
```

## Permission model

| Level | Meaning | Examples |
|---|---|---|
| 0 | Read only | search email, read calendar, search files |
| 1 | Low-risk write | create note, create reminder, save generated file |
| 2 | Important action | send email, create calendar event, move files |
| 3 | Sensitive action | delete files/email, modify account settings, run commands |

Level 2 and 3 actions require explicit approval before the tool executes —
the agent must never report success before the tool itself confirms it.
This is modeled with a `tool_definitions.permission_level` column and an
`approvals` table (Phase 2); every call, approved or not, gets an
immutable row in `audit_logs`.

## How the iPhone bridge and laptop device agent talk to the backend

Both devices reach the backend over HTTPS/WSS; the backend never reaches
into either device. That asymmetry is deliberate — it's what makes the
system work identically on home wifi, a coffee shop, or behind CGNAT,
with no port-forwarding or firewall exceptions.

**iPhone (Shortcuts) — Phase 6.** A one-time pairing flow (generate a
pairing code in the web dashboard, redeem it from a "Get Started"
Shortcut) issues a long-lived, device-scoped bearer token stored inside
Shortcuts. Every subsequent Shortcut (`upload a file`, `send clipboard`,
`run an agent command`) is a single authenticated HTTPS request to
`POST /api/v1/mobile/*`; the response body is what Shortcuts displays or
acts on next. No push channel is required for Phase 6 — results come back
synchronously in the HTTP response, or via a "poll for result" endpoint
for longer-running agent tasks.

**Laptop (device agent) — Phase 3.** `apps/device-agent` opens a
persistent outbound WebSocket to the backend at startup (long-poll
fallback if WebSockets are blocked on the network), authenticates with a
device-scoped token, and registers its `capabilities` (filesystem,
clipboard, system, development). The backend pushes job assignments down
that same socket; the agent executes only the capability it registered
for and streams the result back over it.

**Shared trust model.** Every request from a device carries that
device's own scoped token, never the user's master credentials, and the
backend checks the requested tool against that device's registered
`capabilities` before ever dispatching it — so a phone can't be asked to
do something only the laptop agent can do, and vice versa.

## Networking model (open decision)

Both bridges need a real, reachable HTTPS endpoint — `localhost` doesn't
work from a phone. Two options, not yet decided:

- **Local-only**: backend stays on the home network; phone reaches it via
  Tailscale (or same wifi). Zero cost, no public exposure.
- **Public**: a small VPS + domain + reverse proxy (Caddy/Nginx) in front
  of `api`/`web`. Needed if you want the agent reachable away from home
  wifi without Tailscale running on the phone too.

This doesn't block Phase 1–3 (everything runs on `localhost` via Docker
Compose), but it does need deciding before Phase 6.

## Implemented so far (Phase 1)

- Repository structure above.
- Backend: FastAPI app, Postgres via SQLAlchemy 2.0 + Alembic, JWT auth
  (register/login/me), bcrypt password hashing, per-IP login rate
  limiting, `users` and `devices` tables, device CRUD (identity only —
  no live connection yet).
- Frontend: Next.js App Router shell, the control-centre nav (only
  "Home" is live, the rest are visibly present but marked "soon" —
  no dead links, no fake pages), a dashboard reading the real `/health`
  endpoint.
- `Connector` base interface (`packages/connectors/base.py`) — the
  contract, not an implementation.
- `device-agent/` directory structure with `NotImplementedError` stubs.
- 11-test pytest suite for health/auth/devices (runs against an isolated
  in-memory SQLite DB) plus GitHub CI that applies the real Postgres migration
  and exercises auth/device persistence through the Docker Compose stack.

Not yet implemented: tool registry, permission engine, approvals, audit
log (Phase 2); the device agent's actual connection (Phase 3); the AI
orchestrator (Phase 4); every real connector (Phase 5); the mobile bridge
endpoints (Phase 6); automations and structured memory (Phase 7);
backup/restore scripts, CSRF/OAuth-state handling, and hardening
(Phase 8).
