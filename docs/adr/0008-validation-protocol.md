# ADR-0008: Validation protocol

- **Status**: Accepted
- **Date**: 2026-10-19

## Context

In the Morera thesis, the same random forest shows RMSE ≈110 kg/ha/yr under random k-fold and ≈141 under environmental CV (Ch. I, Table 2, p. 51; `[INF]` √MSE) [@morera2024phd]. More predictors increase extrapolation (Ch. I §3.3). The current benchmark for *L. deliciosus* is RMSE 30.03 kg/ha/yr under 10-fold environmental CV at annual-per-plot scale [@morera2024ecoinf] (Table S3) `[PR-SUPP]`.

## Decision

- Model selection with **environmental block CV**; also report **spatial block CV**.
- **Held-out seasons** (most recent years) never used for tuning; live predictions frozen weekly before observation.
- Metrics: RMSE/MAE (kg scale, when available), AUC, Brier score, calibration curve, interval coverage; Boyce index and target-group background for presence-only data.
- Mandatory baselines: regional climatology, a tuned rain rule, an untrained heuristic score.
- Any comparison with Morera 2024 uses annual-per-plot aggregation and environmental CV; otherwise it is labelled "not comparable".
- Maps carry an area-of-applicability mask.
- Details: `docs/modeling/validation.md`.

## Consequences

- Reported errors will look worse than random-CV numbers — and be honest.
- Benchmark comparison (H13) requires CTFC plot data.

## Alternatives considered

- Random k-fold only: optimistic, rejected.
- Temporal holdout only: does not measure spatial transfer, which the map needs.
