# ADR-0005: Hypothesis register drives experiments

- **Status**: Accepted
- **Date**: 2026-10-19

## Context

The value of the project is testing open questions (lags, thresholds, phenology shifts) rather than producing yet another score. Without a register, experiments drift toward whatever improves a metric.

## Decision

- `docs/modeling/hypotheses.md` holds H1, H2, … with statement, evidence, novelty, status and a one-line test plan.
- IDs are stable; reformulations keep history.
- Every experiment, notebook or model config states the hypothesis ID it tests and updates its status with a link to results. Negative results are recorded.

## Consequences

- Results can be reported as "H14 supported / not supported" with evidence.
- Some exploratory work needs a new hypothesis entry first.

## Alternatives considered

- Experiment tracking only (MLflow-style): tracks runs, not questions.
