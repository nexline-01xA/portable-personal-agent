> **3 December voice update:** [Whisper upgrade, setup and measured limitations](VOICE-UPGRADE.md).

# Portable Personal Agent

> **Current build: Waypoint Device Assistant.** Read [DEVICE-ASSISTANT.md](DEVICE-ASSISTANT.md) and run `Start-Personal-Agent.cmd`. It now performs real Windows file/app/browser actions and provides a paired Android/iPhone browser companion. Career preparation remains available. The older architecture below is separate from this direct local executor.

A personal AI control layer that connects your phone, laptop, cloud
services, files, and apps — so you can issue natural-language commands
and have an agent retrieve information, coordinate actions, and automate
workflows across your devices, without being tied to any single machine.

> My AI should remain mine even when my hardware changes. The laptop and
> the phone are connected devices; the agent, identity, connectors,
> memory, permissions, and workflows are the persistent system.

## Status: Phase 3 of 8 — Laptop device agent

**Phase 1** (accounts, database, Docker Compose, dashboard shell) and
**Phase 2** (tool registry, permission levels, approval lifecycle,
append-only audit event log, Approvals/Activity UI) are implemented and
independently verified — Phase 2 went through several rounds of real
bugs found by actually running the suite (see `docs/ARCHITECTURE.md`'s
postmortems) before landing clean.

**Phase 3** (this update: laptop device agent — device credentials
separate from user JWTs, an outbound-only WebSocket connection, path-
contained filesystem access, an allowlisted command runner, job replay
protection) has a genuinely different verification story than the
phases before it: the security-critical logic (path containment, the
command allowlist, job deduplication, the wire protocol) is written as
dependency-free Python and has **real, executed unit tests** —
`python3 -m unittest discover` actually ran and passed, not just
syntax-checked. Everything touching FastAPI/SQLAlchemy (device
credential endpoints, the WebSocket route, the Docker/Windows/network
behavior) is still syntax-checked only, same limitation as before.
`docs/ARCHITECTURE.md` states exactly which is which for every piece.

The agent orchestrator, real connectors, device bridges, and automations
don't exist yet — see `docs/ARCHITECTURE.md` for the full 8-phase plan
and exactly what's implemented so far vs. still to come. Nothing in this
repo claims to work unless it's covered by a test that has actually run.

## Quickstart

```bash
git clone https://github.com/nexline-01xA/portable-personal-agent.git
cd portable-personal-agent
```

Windows PowerShell:

```powershell
./scripts/dev-setup.ps1
# edit .env, then:
docker compose up --build
# in a second terminal after the API container starts:
docker compose exec api alembic upgrade head
```

macOS/Linux:

```bash
./scripts/dev-setup.sh
# edit .env, then:
docker compose up --build
# in a second terminal after the API container starts:
docker compose exec api alembic upgrade head
```

`make up`, `make migrate`, and `make test` remain optional convenience commands
for machines that already have GNU Make.

- API: http://localhost:8000 (interactive docs at `/docs`)
- Web: http://localhost:3000

Run the 57-test backend suite (isolated in-memory SQLite, doesn't touch your
Postgres data):

```bash
docker compose exec api pytest -q
# or: make test
```

The device agent's own tests need no Docker and no dependencies beyond
Python itself — they're stdlib-only by design:

```bash
cd apps/device-agent && python3 -m unittest discover -s tests
cd packages/shared && python3 -m unittest discover -s tests
```

## Repository layout

See `docs/ARCHITECTURE.md` for the full breakdown. Top level:

```
apps/          web (Next.js), api (FastAPI), device-agent (Phase 3: real, tested)
packages/      connectors (base interface), agent-core (Phase 4, docs only), shared (wire protocol, real tests)
infrastructure/ reverse proxy / deployment config — added once the
                 networking model (docs/ARCHITECTURE.md) is decided
docs/          ARCHITECTURE, SECURITY, MIGRATION, API, CONNECTOR_DEVELOPMENT
scripts/       dev-setup.sh
tests/         cross-app integration/e2e suite — arrives with Phase 2
```

## Docs

- [`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md) — system design, repo
  layout, permission model, how the iPhone bridge and laptop device agent
  talk to the backend
- [`docs/SECURITY.md`](docs/SECURITY.md) — what's actually implemented vs.
  still a known gap
- [`docs/MIGRATION.md`](docs/MIGRATION.md) — moving to a new machine today,
  and the planned `agent backup`/`restore`
- [`docs/API.md`](docs/API.md) — current endpoints
- [`docs/CONNECTOR_DEVELOPMENT.md`](docs/CONNECTOR_DEVELOPMENT.md) — the
  contract for adding a connector
