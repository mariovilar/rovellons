# ADR-0001: Single repository for pipeline, web, contracts and docs

- **Status**: Accepted
- **Date**: 2026-10-19

## Context

The project has four parts that change together: a Python pipeline, a static web app, the schema between them, and the research documentation that justifies modelling choices. It is also a portfolio piece, where one coherent story matters.

## Decision

Keep everything in one repository: `pipeline/`, `contracts/`, `web/`, `docs/`, `literature/`, `scripts/`, with local-only `data/`.

## Consequences

- One versioned output contract shared by pipeline and web; a format change breaks the web build instead of failing silently.
- Docs, hypotheses and code evolve in the same commits and PRs.
- CI must handle two toolchains (Python and Node).

## Alternatives considered

- Separate repos for pipeline and web: cleaner toolchains, but the contract drifts and the story is split.
