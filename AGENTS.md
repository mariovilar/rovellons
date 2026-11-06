# AGENTS.md — rules for LLM agents working in this repository

This repository models the weekly fruiting of *Lactarius* sect. *Deliciosi* ("rovellons") in Catalonia. Its value rests on **traceable evidence**. These rules apply to every agent (Claude Code, Codex, Cursor, …) and to humans.

## 1. Where knowledge lives

| Layer | Path | Committed | Use it for |
|---|---|---|---|
| Synthesis | `docs/research/`, `docs/modeling/`, `docs/data/` | yes | What we currently believe and why |
| Per-source notes | `docs/literature/notes/<citekey>.md` | yes | What each source says, with page/table refs |
| Bibliography | `literature/references.bib`, `literature/manifest.toml`, `docs/literature/index.md` | yes | Citekeys, DOIs, access, topics |
| Full texts | `literature/text/<citekey>.md` | **no (local only)** | Verifying a number or quote |
| Originals | `literature/pdf/`, `literature/supplements/` | **no (local only)** | Figures, tables, last-resort checks |

Routing: start at `docs/literature/index.md` → open the note → only then open the local full text. If the local text is missing, say so (the owner can run `./scripts/lit/extract.py`); never reconstruct it from memory.

The notes are the single source of truth for bibliographic metadata. `literature/manifest.toml`, `literature/references.bib` and `docs/literature/index.md` are generated: edit notes, then run `./scripts/lit/build_catalog.py`, then `./scripts/lit/check.py`.

## 2. Evidence rules (non-negotiable)

1. Every factual claim in docs, code comments, commit messages or PR descriptions carries a citekey and an evidence label from `docs/research/evidence-levels.md` (`[PR-FT]`, `[PR-SUPP]`, `[PR-ABS]`, `[THESIS]`, `[INST]`, `[GUIDE]`, `[ANEC]`, `[DATA]`, `[INF]`).
2. Our own reasoning is `[INF]`. Never present an inference as a finding.
3. Distinguish scope: `LAC` (Lactarius-specific) vs `AGR` (aggregate groups). The Catalan "marketed" group is **not** Lactarius except at Poblet (≈80%).
4. Numbers come with sign, unit and location (Table/Fig./§/page). Figure readings are marked "(visual reading)". In local texts the minus sign may be U+2212 `−`, ASCII `-` (DOCX supplements, some PDFs) or an en dash `–` (some PDFs typeset it so): search with `[-−–]` and never conclude that a value is absent or positive from a search for only one of them.
5. Thesis numbers are not published numbers. Supplements count as published (`[PR-SUPP]`).
6. When you find an error in existing docs, fix it **and** log it in `docs/research/changelog.md`. Retract cleanly.
7. Quotes ≤ 15 words, at most one per source per page. No copying of paragraphs from papers into committed files.

## 3. Copyright and data boundaries

- Never commit anything from `literature/pdf/`, `literature/text/`, `literature/supplements/` or `data/` (pre-commit hooks enforce this).
- `data/restricted/` may contain data shared under agreement (e.g. CTFC–UdL plot data). It must never leave the machine: no commits, no uploads, no pasting rows into issues, chats or logs. Plot coordinates are especially sensitive (private forest land). See `docs/adr/0006-restricted-data.md`.

## 4. Modeling conventions

- Hypotheses live in `docs/modeling/hypotheses.md` (H1, H2, …). Experiments, notebooks and model configs reference the hypothesis ID they test and update its status.
- Validation follows `docs/adr/0008-validation-protocol.md`. Any metric compared with Morera et al. 2024 (RMSE 30.03 kg/ha/yr) must use the same scale (annual, per plot) and environmental block CV; otherwise say it is not comparable.
- Architecture and decisions: `docs/architecture.md`, `docs/adr/`. Propose a new ADR rather than silently diverging.
- Languages (ADR-0010):
  - `pipeline/`, `study/` and `scripts/` are Python.
  - R lives only in `reference/` (renv, standalone scripts, no `rpy2`), and only for verification: benchmark replication and cross-checks.
  - Never make the pipeline depend on `reference/`.
- Python tooling (ADR-0011): uv only, no global Python. Scripts under `scripts/` are PEP 723 scripts run as `./scripts/<dir>/<name>.py`; prefix other manual `uv` commands with `env -u VIRTUAL_ENV`. No `pyproject.toml` until `pipeline/` starts.

## 5. Study track

`study/` holds learning notebooks (ADR-0009): percent-format `.py` only, no outputs committed, header cell with question/H#/data. Conclusions go to `docs/study/` with evidence labels; results on simulated data are `[INF]` about methods. When helping with a study module, explain the method and let the owner do the derivations unless asked otherwise.

## 6. Style

English, concise, tables over walls of text.

Commit messages follow [Conventional Commits 1.0.0](https://www.conventionalcommits.org/en/v1.0.0/) (owner's decision, 2026-11-06): `<type>(<scope>): <description>`, imperative mood, lower-case description, no final period.

| Type | Use for |
|---|---|
| `feat` | new pipeline capability (a module, a command, a model or test run) |
| `fix` | a bug in code or saved data |
| `docs` | docs only: results, ADRs, notes, hypotheses, changelog |
| `test` | tests only |
| `refactor` | code change with the same behaviour |
| `perf` | faster or smaller with identical output |
| `build` / `ci` / `chore` | dependencies and renv, workflows, housekeeping |

- **Scope:** the hypothesis, ADR or module touched, e.g. `feat(h5): …`, `docs(adr-0017): …`, `fix(rain_arms): …`, `chore(lit): …`.
- **Body:** reference H# and ADR# when relevant. A change that breaks saved files or the CLI takes `!` and a `BREAKING CHANGE:` footer.
