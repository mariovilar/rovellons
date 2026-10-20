# scripts/lit/

Tools for the literature layer. The **notes** in `docs/literature/notes/*.md` are the single source of truth; everything else is generated or local.

Every script is a PEP 723 script, run from the repo root as `./scripts/lit/<name>.py`. Its shebang calls `uv run --script`, so uv supplies the script's dependencies and a uv-managed Python: `.python-version` pins 3.14 and `uv.toml` forbids pyenv, Homebrew or system Pythons. The shebang also drops an inherited `VIRTUAL_ENV` (VS Code's Python extension exports one for the selected interpreter, and uv would otherwise use it). For other uv commands in such a shell, prefix `env -u VIRTUAL_ENV`, as in the test command below. Rationale: [ADR-0011](../../docs/adr/0011-python-tooling.md).

| Script | Deps | What it does |
|---|---|---|
| `import.py` | stdlib | Copies/moves your downloaded files (any names) into `literature/pdf/`, `literature/supplements/` or `data/external/<key>/`, renamed by citekey; records SHA-256 in `literature/sha256.lock`. `--as KEY FILE…` imports files whose names do not match (e.g. a dataset's readme) |
| `extract.py` | `pymupdf`, `python-docx`, `fonttools` (PEP 723) | PDF/DOCX → `literature/text/<key>.md` with `<!-- pdf-page N \| printed-page M -->` markers, native reading order, expanded ligatures. Maps math, Greek and accent glyphs of old Elsevier/Springer fonts by glyph name (minus signs, ±, ×, °, <, >, =, en dashes, Greek letters, accents, cedillas drawn over their letter); anything unmapped shows as U+FFFD. Ruled tables with a "Table N" caption are rebuilt as Markdown tables from the fixed glyphs (one row per printed line); candidates failing the quality gates stay plain text (header: `tables`). Re-extracts when the source or `EXTRACTOR_VERSION` changes |
| `decode_mycotaxon.py` | `pymupdf` | Decodes the glyph-substituted OCR layer of Nuytinck & Verbeken 2005 exactly, from the glyph ids in the PDF (layout from rawdict, codes from texttrace); the PDF is required. Called by `extract.py` for notes with `text_fix: mycotaxon-glyph-substitution`; `--selftest` available |
| `fetch_oa.py` | stdlib | Downloads legal open-access PDFs (Unpaywall or the note's `url`) for sources with `in_corpus: false`; `--update-notes` flips them to `in_corpus: true` |
| `build_catalog.py` | stdlib | Notes → `literature/manifest.toml`, `literature/references.bib`, `docs/literature/index.md`; `--check` fails if stale (pre-commit) |
| `check.py` | stdlib | Schema of notes, citation integrity (`[@key]`), catalog freshness, local hashes, canonical `sha256.lock`, extracted texts current, forbidden files tracked by git; `--strict` for CI |
| `_lib.py` | stdlib | Shared paths, front-matter parser (flat YAML subset), hashing |

## Typical workflow

```bash
./scripts/lit/import.py ~/papers-rovellons --dry-run
./scripts/lit/import.py ~/papers-rovellons
./scripts/lit/import.py --as morera2024cora ~/Downloads/readme.txt ~/Downloads/MANIFEST.TXT
./scripts/lit/extract.py                 # literature/text/*.md (local only)
./scripts/lit/fetch_oa.py --email you@example.org --dry-run
./scripts/lit/check.py
```

## Adding or editing a source

1. Create/edit `docs/literature/notes/<citekey>.md` (front-matter fields: see any existing note; allowed values in `_lib.py`).
2. `./scripts/lit/build_catalog.py`
3. Put the file locally (`import.py`, or `fetch_oa.py` if open access) and `./scripts/lit/extract.py --keys <citekey>`.
4. `./scripts/lit/check.py`

Notes use a deliberately flat YAML subset (`key: value`, `key: "quoted"`, `key: [a, b]`, booleans, integers) so these tools need no third-party parser.

## Tests

```bash
env -u VIRTUAL_ENV uv run --with pytest --with pymupdf --with python-docx --with fonttools pytest tests/lit
```

Fixtures are synthetic only (notes, PDFs and DOCX generated in a temp dir); never copy real sources or extracted texts into `tests/`. CLI tests run the scripts against a throwaway repo through `ROVELLONS_ROOT`; `fetch_oa.py` is tested against a local HTTP server. The decoder's lexicon hit rate (>70%) is a local acceptance check on the real PDF, not a test, because it depends on `/usr/share/dict/words`.

## CI

`.github/workflows/literature.yml` runs on push and pull request (path-filtered): pre-commit hooks, `tests/lit`, and `./scripts/lit/check.py` (not `--strict`, so known metadata warnings do not fail it). CI has no local PDFs or extracted texts, so the local-file and text checks only report info.
