# ADR-0006: Handling of restricted data

- **Status**: Accepted
- **Date**: 2026-10-19

## Context

The CTFC–UdL plot data are "not publicly available due to legal and privacy constraints as they are owned by different institutions and affect private forest ownerships" [@morera2024phd]. A data request is being prepared (see `docs/data/access-requests.md`). Other sources carry non-commercial licences (FungaCAT, Observation.org, E-OBS).

## Decision

- Data received under agreement live in `data/restricted/<provider>/` only. That path is gitignored and excluded by pre-commit hooks.
- Never commit, upload, paste into issues/chats/logs, or publish: raw rows, plot coordinates, or any product that allows locating plots. Published outputs aggregate to grid cells or regions, as allowed by the agreement.
- The agreement terms (permitted uses, location precision, retention, citation, sharing of results) are recorded in this ADR when known, and the code reading restricted data checks a local flag before running.
- Licences of every source are tracked in `docs/data/sources.md`; NC-licensed data are not used in any commercial context.

## Consequences

- The public repo is reproducible only up to the restricted step; results depending on restricted data are documented, not redistributable.
- CI cannot run restricted steps.

## Agreement terms

_To be filled when (if) access is granted._

## Alternatives considered

- Encrypting restricted data in the repo: still redistribution; rejected.
