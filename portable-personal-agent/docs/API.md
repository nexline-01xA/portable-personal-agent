# API (Phase 1)

Base URL: `http://localhost:8000`. Interactive docs at `/docs` (Swagger)
once the API container is running.

| Method | Path | Auth | Description |
|---|---|---|---|
| GET | `/` | none | Liveness + link to `/docs` |
| GET | `/api/v1/health` | none | API + database health |
| POST | `/api/v1/auth/register` | none | Create a user, returns the user (not a token) |
| POST | `/api/v1/auth/login` | none, rate-limited | Returns a bearer JWT |
| GET | `/api/v1/auth/me` | bearer | Current user |
| GET | `/api/v1/devices` | bearer | List your registered devices |
| POST | `/api/v1/devices` | bearer | Register a device (identity only — no live connection yet) |
| DELETE | `/api/v1/devices/{id}` | bearer | Remove a device |

Auth header format: `Authorization: Bearer <token>`.

Everything else in the original spec (`/api/v1/mobile/*` for the iPhone
bridge, tool execution endpoints, approvals, audit log, automations) is
designed in `ARCHITECTURE.md` but not implemented yet — this file will
grow with each phase.


## Docker networking note

The Next.js server uses `API_INTERNAL_URL=http://api:8000` inside Docker, while
client-facing configuration remains `NEXT_PUBLIC_API_URL=http://localhost:8000`.
Do not point server-side container requests at `localhost:8000`; inside the web
container, `localhost` is the web container itself.
