# ADR-0004: Evidence labels are mandatory for factual claims

- **Status**: Accepted
- **Date**: 2026-10-19

## Context

The literature review went through four versions, and several errors came from mixing levels of evidence: thesis numbers presented as published results, abstract-only claims treated as verified, an institutional label ("silicicolous") contradicted by the taxonomic monograph, and inferences read as findings.

## Decision

- Every factual claim in committed text carries a citekey and one label: `[PR-FT]`, `[PR-SUPP]`, `[PR-ABS]`, `[THESIS]`, `[INST]`, `[GUIDE]`, `[ANEC]`, `[DATA]`, `[INF]`, plus a scope tag (`LAC`, `≈LAC`, `AGR`) where relevant. Definitions: `docs/research/evidence-levels.md`.
- Our reasoning is always `[INF]`. Figure readings are marked "(visual reading)".
- Errors are fixed and logged in `docs/research/changelog.md`, never silently overwritten.
- The same rules bind LLM agents (`AGENTS.md`).

## Consequences

- Docs are slower to write but auditable; reviewers can see which claims are strong.
- Upgrading a label (e.g. abstract → full text) is an explicit, logged change.

## Alternatives considered

- Free-form citations only: proved insufficient in practice (see changelog v2–v4).
