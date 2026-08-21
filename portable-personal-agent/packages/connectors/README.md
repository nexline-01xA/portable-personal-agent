# Connectors

Each connector lives in its own subpackage and implements `Connector` from
`base.py`. Nothing here is wired into the API yet — the tool registry that
discovers and permission-checks connectors is Phase 2, and the first real
connectors (Gmail, Calendar, Drive, filesystem, GitHub) land in Phase 5.

See `docs/CONNECTOR_DEVELOPMENT.md` at the repo root for the contract.
