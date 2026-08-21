# Portable Personal Agent

A personal AI control layer that connects your phone, laptop, cloud
services, files, and apps — so you can issue natural-language commands
and have an agent retrieve information, coordinate actions, and automate
workflows across your devices, without being tied to any single machine.

> My AI should remain mine even when my hardware changes. The laptop and
> the phone are connected devices; the agent, identity, connectors,
> memory, permissions, and workflows are the persistent system.

## Status: Phase 1 of 8 — Foundation

Accounts, the database, Docker Compose, and the dashboard shell are implemented.
GitHub Actions verifies the API tests, frontend build, real Postgres migration,
and a full Docker Compose smoke workflow on every pull request. The agent, connectors, device bridges, and automations do
not exist yet — see `docs/ARCHITECTURE.md` for the full 8-phase plan and
exactly what's implemented so far vs. still to come. Nothing in this repo
claims to work unless it's covered by a test or you've run it yourself.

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

Run the 11-test backend suite (isolated in-memory SQLite, doesn't touch your
Postgres data):

```bash
docker compose exec api pytest -q
# or: make test
```

## Repository layout

See `docs/ARCHITECTURE.md` for the full breakdown. Top level:

```
apps/          web (Next.js), api (FastAPI), device-agent (Phase 3 stub)
packages/      connectors (base interface), agent-core (Phase 4, docs only), shared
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
