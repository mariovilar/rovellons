# contracts/

Placeholder. The single source of truth for the data exchanged between `pipeline/` and `web/`: schemas defined once (pydantic → JSON Schema → generated TypeScript types), so a format change breaks the web build instead of failing silently.

Design: [`docs/architecture.md`](../docs/architecture.md).
