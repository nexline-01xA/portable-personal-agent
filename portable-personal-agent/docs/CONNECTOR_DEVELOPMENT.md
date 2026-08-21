# Adding a connector

The tool registry that discovers and permission-checks connectors is a
Phase 2 dependency and doesn't exist yet, so a connector written today
has nothing to plug into. This documents the contract so Phase 5's real
connectors (Gmail, Calendar, Drive, filesystem, GitHub) all follow the
same shape.

1. Create `packages/connectors/<name>/`.
2. Subclass `Connector` from `packages/connectors/base.py`.
3. Define a `ConnectorMetadata` with one `ToolDefinition` per action you
   expose — each needs a name, description, `permission_level` (0-3, see
   ARCHITECTURE.md), and explicit input/output JSON schemas.
4. Implement `authenticate`, `health_check`, `list_capabilities`, and
   `execute`. `execute` must raise on failure — never return a fabricated
   success. The orchestrator (Phase 4) treats a returned dict as ground
   truth.
5. No global state, no hidden network calls outside `execute` /
   `authenticate` / `health_check` — the registry will call these
   directly and log everything that crosses the boundary.

Nothing here is wired into the API yet; this is the contract for
when it is.
