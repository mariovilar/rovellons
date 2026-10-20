# ADR-0011: Python tooling is uv-only, with self-contained PEP 723 scripts

- **Status**: Accepted
- **Date**: 2026-10-20

## Context

- [Architecture](../architecture.md) planned "`uv`, `pyproject.toml` with src layout" for the pipeline. Until now the only Python is `scripts/lit`: stdlib scripts run with a global `python`, two of them with PEP 723 metadata.
- The owner requires that nothing depends on a global Python.
- The dev machine has pyenv, and VS Code exports `VIRTUAL_ENV` pointing at the pyenv interpreter. `uv` prefers an active environment over `python-preference`, so a pin alone does not keep it off pyenv.

## Decision

| # | Rule |
|---|---|
| 1 | Every script under `scripts/` is a PEP 723 script with its own dependencies and the shebang `#!/usr/bin/env -S -u VIRTUAL_ENV uv run --script`. It is run as `./scripts/<dir>/<name>.py` from the repository root. |
| 2 | Only uv-managed Pythons: `.python-version` pins 3.14 and `uv.toml` sets `python-preference = "only-managed"`. |
| 3 | An inherited `VIRTUAL_ENV` is dropped in the shebangs and in the pre-commit hook. Other manual `uv` commands are prefixed with `env -u VIRTUAL_ENV`. |
| 4 | `pre-commit` is installed as a uv tool: `uv tool install pre-commit && pre-commit install`. |
| 5 | Tests run with `env -u VIRTUAL_ENV uv run --with pytest --with ... pytest tests/lit` (the `--with` list is in [scripts/lit/README.md](../../scripts/lit/README.md)). |
| 6 | No `pyproject.toml` yet. It is deferred until `pipeline/` starts. A follow-up ADR will then decide the workspace layout ([ADR-0001](0001-monorepo.md)) and whether the scripts move to dependency groups. |

## Consequences

- Pros:
  - Reproducible: the interpreter and dependencies come from uv, not from the machine.
  - No global state; each script is self-contained.
  - The first run downloads the interpreter and dependencies, then they are cached.
- Cons:
  - Dependency lists are duplicated per script.
  - Manual `uv` commands need the `env -u VIRTUAL_ENV` prefix.
  - Scripts must run from the repository root for `uv.toml` to apply.
- Revisit when `pipeline/` starts, when the duplicated dependency lists become a maintenance burden, or if more scripts directories share heavy dependencies.

## Alternatives considered

- **Root `pyproject.toml` now** (virtual project with dependency groups): rejected for now because it pre-empts the pipeline layout.
- **`.python-version` alone**: rejected because an inherited `VIRTUAL_ENV` overrides it.
