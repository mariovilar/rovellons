# literature/

The scientific evidence base of the project, organised so that humans and LLM agents can go from a claim in the docs to the exact page of the source.

## What is committed and what is not

| Path | Committed | Content |
|---|---|---|
| `references.bib` | ✅ | BibTeX for every source — **generated** from the notes by `scripts/lit/build_catalog.py` |
| `manifest.toml` | ✅ | One entry per source (citekey, kind, DOI, access, local copy expected, filename patterns for `import.py`, topics) — **generated** from the notes |
| `../docs/literature/index.md` | ✅ | Human/LLM-readable map of the corpus — **generated** from the notes; lives under `docs/` so it is published with the site |
| `sha256.lock` | ✅ | Hashes of local files (`sha256sum -c` compatible, sorted), written by `import.py` (never by hand: `check.py` flags duplicated or unsorted lines), so anyone can verify they hold the same versions |
| `../docs/literature/notes/<citekey>.md` | ✅ | **Single source of truth**: front matter (bibliographic metadata) + our structured reading of the source (design, results with page/table refs, relevance, caveats) — our own work, CC BY 4.0 |
| `pdf/<citekey>.pdf` | ❌ local | Original articles, thesis and monograph |
| `supplements/<citekey>.*` | ❌ local | Supplementary material (docx/pdf) |
| `text/<citekey>.md` | ❌ local | Full text extracted with page markers (`<!-- p. 217 -->`) for LLM retrieval |

Why: the PDFs and their extracted text are third-party copyrighted works (some are open access, but a single local-only rule is simpler and safer). The notes, bibliography and hashes are ours and are what make the research auditable. Decision record: `docs/adr/0002-literature-local-only.md`.

## Tools

See [`scripts/lit/README.md`](../scripts/lit/README.md): `import.py`, `extract.py`, `decode_mycotaxon.py`, `fetch_oa.py`, `build_catalog.py`, `check.py`.

```bash
python scripts/lit/import.py ~/papers-rovellons      # copy + rename + hash
uv run scripts/lit/extract.py                         # PDF/DOCX -> text/<key>.md with page markers
sha256sum -c literature/sha256.lock                   # verify (from the repo root)
python scripts/lit/check.py                           # integrity checks
```

Never edit `manifest.toml`, `references.bib` or `docs/literature/index.md` by hand: edit the note and run `build_catalog.py` (a pre-commit hook fails if they are stale).
