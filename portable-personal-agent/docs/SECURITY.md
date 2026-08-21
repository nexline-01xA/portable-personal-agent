# Security

## What's implemented today (Phase 1)

- **Passwords**: hashed with `bcrypt` (via the `bcrypt` package directly,
  no plaintext ever stored or logged).
- **Sessions**: stateless JWTs, `HS256`, signed with `JWT_SECRET_KEY`,
  60-minute expiry by default. The app refuses to start with the
  placeholder secret if `ENVIRONMENT != development` (see `main.py`
  lifespan check).
- **Browser/API boundary**: CORS is restricted to `CORS_ORIGINS` (defaults to
  `localhost:3000` only). TLS termination is intentionally not part of the local
  Phase 1 development stack.
- **Brute force**: per-IP login rate limiting (10 attempts / 60s),
  in-memory — single process only, see the note in `core/rate_limit.py`.
- **Secrets**: everything sensitive lives in `.env` (gitignored), read via
  `pydantic-settings`. `.env.example` documents every variable but ships
  no real values.
- **Validation**: all request/response bodies are Pydantic models with
  explicit types (email format, password length, enum kinds) — FastAPI
  rejects anything that doesn't match before your code runs.

## Known gaps — not implemented yet, don't treat this as production-hardened

- **No refresh tokens / token rotation.** A stolen access token is valid
  until it expires. Rotation is a Phase 8 hardening item.
- **No CSRF protection.** Not yet needed — there's no cookie-based session
  to attack. Becomes relevant if/when the frontend moves to
  cookie-stored auth.
- **No OAuth state verification.** N/A until Phase 5 (Google/GitHub OAuth
  flows) — the CSRF-state and PKCE handling for those lands with the
  connectors themselves.
- **No audit logging.** Every tool call should produce an immutable
  record (timestamp, user, tool, params, result) — this is Phase 2, built
  alongside the tool registry and permission engine it depends on.
- **No TLS termination configured.** Docker Compose here is HTTP-only,
  meant for local development. A production deployment needs a reverse
  proxy (Caddy/Nginx) doing TLS — covered once the networking model
  (see ARCHITECTURE.md) is decided.
- **Rate limiting is single-process.** Fine for one `api` container; if
  you ever run multiple replicas, move it to Redis (arriving Phase 7).

## Rules this project holds itself to going forward

- Never log OAuth refresh tokens, API keys, or passwords, full stop.
- Every external write action (Level 2/3, see ARCHITECTURE.md) requires
  explicit user approval before it executes, and the agent never reports
  success before the tool itself confirms it.
- Secrets are never written into source code, only `.env` / a secrets
  manager.
