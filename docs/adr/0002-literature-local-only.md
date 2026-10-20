# ADR-0002: Literature full texts are local only; notes, bibliography and manifest are committed

- **Status**: Accepted
- **Date**: 2026-10-19

## Context

The research rests on ~30 papers, a thesis, a monograph, supplements and a dataset. Most PDFs are copyrighted; some are open access with varying licences (CC BY, CC BY-NC-ND). LLM agents need the full text locally to verify numbers, but the public repo must not redistribute it.

## Decision

- `literature/pdf/`, `literature/text/` and `literature/supplements/` are **gitignored** and exist only on the owner's machine.
- Committed, machine-facing (in `literature/`): `references.bib`, `manifest.toml` (citekey, DOI, access/licence, filename patterns, topics) and `sha256.lock` (hashes of the local files).
- Committed, human-facing (in `docs/literature/`, so they are published with the documentation site): `index.md` and one note per source in `notes/<citekey>.md` (our own summaries, numbers with page/table refs, quotes ≤ 15 words).
- `scripts/lit/import.py` renames downloaded files to citekeys and records checksums. Text extraction keeps page markers so claims can cite pages.
- Pre-commit hooks block PDFs anywhere and any file under `literature/text/`, `literature/supplements/` or `data/`.

## Consequences

- Anyone can follow the evidence trail to the DOI; only the owner (or someone who obtains the PDFs) can read full texts.
- Notes must be good enough to stand alone for public readers.
- The Nuytinck & Verbeken (2005) monograph (BHL copy) extracts as substitution-encoded text. A dedicated decoder was used to verify the note on 2026-10-19 and retired on 2026-10-21; the author's PhD thesis (`nuytinck2005phd`, Chapter 6 adapted from the paper) is now the readable local text.

## Alternatives considered

- Commit open-access PDFs only: mixed licences (NC-ND) and a partial corpus make the rule harder to apply; rejected for simplicity.
- Keep literature outside the repo: breaks the link between claims and sources for agents.
