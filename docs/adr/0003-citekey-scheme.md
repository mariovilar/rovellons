# ADR-0003: Citekey scheme

- **Status**: Accepted
- **Date**: 2026-10-19

## Context

The same source is referenced from the bibliography, the manifest, file names, notes, docs and code comments. Inconsistent identifiers break traceability.

## Decision

- Citekey = `firstauthorsurname` + `year` + `venue abbreviation`, lowercase ASCII, no separators (diacritics and particles dropped): e.g. `morera2024ecoinf`, `martinezdearagon2007foreco`, `agreda2015gcb`.
- Disambiguate with a suffix: `collado2021ecolindcorr` (corrigendum), `morera2024phd` (thesis), `morera2024cora` (dataset).
- Supplements: `<citekey>-supp<N>`.
- The citekey is the file stem everywhere: `pdf/<key>.pdf`, `text/<key>.md`, `notes/<key>.md`, BibTeX key, manifest key. Docs cite as `[@key]`.

## Consequences

- Grep for a key finds every use of a source.
- Keys are never renamed once committed; a wrong key gets an alias in the manifest instead.

## Alternatives considered

- DOI as key: not human-readable and missing for theses and reports.
- Zotero/Better BibTeX auto-keys: tool-dependent; can still be used if configured to this pattern.
