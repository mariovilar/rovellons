# ADR-0014: `pipeline/` is a standalone uv project with a src layout

- **Status**: Accepted (owner, 2026-11-13)
- **Date**: 2026-10-24

## Context

- [ADR-0011](0011-python-tooling.md) (rule 6) deferred `pyproject.toml` until `pipeline/` starts and asked for a follow-up ADR on the workspace layout ([ADR-0001](0001-monorepo.md)) and on whether `scripts/` move to dependency groups.
- `contracts/` will also be Python (pydantic → JSON Schema) but does not exist yet. `scripts/lit` is stable and self-contained.
- uv behaviour, checked with uv 0.12.5 on 2026-10-24 `[INF]`:
  - a child `pyproject.toml` **without** a `[tool.uv]` table inherits the root `uv.toml` (`python-preference = "only-managed"`);
  - **with** a `[tool.uv]` table, the root `uv.toml` is ignored for that project;
  - the root `.python-version` is not read from the child project; `requires-python` decides the version.

## Decision

| # | Rule |
|---|---|
| 1 | `pipeline/` is its own uv project: `pipeline/pyproject.toml`, `pipeline/uv.lock` (committed), `pipeline/src/rovellons/`, `pipeline/tests/`. Distribution name `rovellons-pipeline`, import name `rovellons`. |
| 2 | No root workspace yet. Revisit when `contracts/` gets Python code: then a root `pyproject.toml` declares a uv workspace with `pipeline` and `contracts` as members. |
| 3 | `pipeline/pyproject.toml` has **no** `[tool.uv]` table, so the root `uv.toml` applies; `pipeline/.python-version` pins 3.14 and `requires-python = ">=3.14"`. Tool settings (ruff, pytest) go in their own `[tool.*]` tables. |
| 4 | Commands run from the repository root with `env -u VIRTUAL_ENV uv run --project pipeline ...`; a CLI entry point `rovellons` exposes the steps (`ingest ...`, `build ...`). |
| 5 | `scripts/` stay PEP 723 scripts (ADR-0011 rule 1); they do not import `rovellons`. |
| 6 | Lint and format with ruff; tests with pytest. Both are dev dependencies of the project, not `--with` lists. |
| 7 | Paths: raw downloads in `data/raw/<source>/`, derived tables in `data/processed/` (both gitignored, [ADR-0006](0006-restricted-data.md)). The data root is configurable (`ROVELLONS_DATA`), defaulting to `<repo>/data`. |

## Consequences

- One lock file for the pipeline; `scripts/lit` keeps its duplicated dependency lists (accepted in ADR-0011).
- Adding a `[tool.uv]` table to `pipeline/pyproject.toml` would silently drop `only-managed`; the rule is stated in the file header.
- CI gets a separate `pipeline` workflow triggered by `pipeline/**`.

## Alternatives considered

- **Root workspace now**: one lock for everything, but it pre-empts `contracts/` and would pull the literature scripts into a lock they do not need.
- **Flat layout** (`pipeline/rovellons/`): tests could import the source tree instead of the installed package; src layout avoids that.
