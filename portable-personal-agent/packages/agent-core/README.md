# agent-core (Phase 4 — not yet implemented)

This package will hold the orchestration loop:

```
user request -> intent interpretation -> plan -> tool selection
  -> permission evaluation -> tool execution -> observation
  -> additional tool calls if required -> final response
```

It depends on the tool registry (Phase 2) and at least one real connector
(Phase 5) to be meaningfully testable, which is why it's sequenced after
both in the build plan. See `docs/ARCHITECTURE.md`.
