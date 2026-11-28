# ADR-0021: M2: M1 with station rain, and leaner if no worse

- **Status**: Accepted (owner, 2026-11-13)
- **Date**: 2026-11-10

## Context

All facts below are from the training seasons (≤ 2022); the test seasons are untouched.

| Fact | Evidence |
|---|---|
| Of all the training-season tests, only station rain improved prediction: arm B (XEMA interpolation) beat ERA5-Land rain in 8 of 10 spatial folds, with 1.14% lower pooled deviance. The win sits exactly at H10's threshold | [H10b](../modeling/hypothesis-tests.md#h10b-the-verdict-data) `[DATA]` |
| The owner then kept ERA5-Land rain in M1 for now, and arm B as the documented alternative | [ADR-0017](0017-h10-station-rain.md), item 7 |
| The dry-wind index (H11a) has the expected direction but no predictive gain: 5 of 10 folds, −0.15%. North-facing × week (H8b) is fragile and gains nothing either: 6 of 10 folds, −0.22%. The static or season-level cell covariates (H6 NDVI, H7 basal area, H9 lithology, H12 soil stress) never improved spatial-CV deviance | [hypothesis tests](../modeling/hypothesis-tests.md#results) `[DATA]` |
| M1 shows no detectable effect of rain days `wet_28d` (+0.24 [−0.48, +0.96]) or season rain `p_season` (−0.55 [−1.47, +0.36]). `mgcv` REML gives them 2.1 and 1.0 effective degrees of freedom | [M1](../modeling/m1.md) `[DATA]` |
| The XEMA open-data mirror holds daily rain to 2026-10-24, so the arm-B method can cover the test seasons (to 2026-07-31) | `data/raw/xema/daily_1300.parquet` `[DATA]` |

## Decision (owner, 2026-11-10)

1. **M1 stays frozen** as defined in [ADR-0016](0016-first-model.md), with amendment 2 and the penalties chosen in `m1.json`.
    - It stays the reference model of the pre-registered confirmatory runs (H14 and the H11 binary episode).
    - It is scored at the final evaluation.
2. **M2 is M1 with all its rain inputs from XEMA:** `p_28d`, \(\sqrt{\texttt{p\_28d}}\), `wet_28d`, `p_season`, and the October terms.
    - **Rain product:** the arm-B method of ADR-0017, with its calibration unchanged, applied to XEMA alone from 1 August 1996 to 31 July 2026. It is written to `data/processed/rain_xema.nc` by `rovellons build rain-xema`.
    - **Stations:** XEMA stations with ≥ 1,000 valid days in that span, the H10 threshold. Over 1996–2022 the product can therefore differ slightly from H10's arm B: a station that reaches 1,000 days only by counting 2023–2026 enters it.
    - **Unchanged from M1:** temperatures and `clim_tmax` stay ERA5-Land, and the terms and bases are M1's.
3. **Simplification rule,** fixed before any M2 fit:
    - **Two candidates,** both with XEMA rain, fitted on M1's rows (all training cell-weeks with fungal effort):
        - **M2-full:** M1's terms.
        - **M2-lean:** M1's terms without the smooths of `wet_28d` and `p_season`.
    - **Penalties:** each candidate gets its own pair from M1's grid, chosen by environmental-CV deviance, September–December ([ADR-0016](0016-first-model.md), item 5).
    - **Scores:** pooled deviance per observer-day, weeks starting September–December, under three schemes:
        - spatial CV;
        - environmental CV;
        - leave-one-season-out CV ([ADR-0008](0008-validation-protocol.md) amendment), because `p_season` accumulates over the season.
    - **Rule:** M2 is M2-lean if its pooled deviance is at most 0.5% above M2-full's in all three schemes. Otherwise M2 is M2-full. The 0.5% margin is H10b's `[INF]`.
    - **Reported, with no verdict:**
        - folds won in each scheme;
        - M2 against M1 (ERA5-Land rain) under the same schemes;
        - M2's 28-day rain contrast.
4. **The boosting reference is not refitted for M2.** It served to measure M1's additive form (ADR-0016), and M2 keeps that form.
5. **Final evaluation:** M1 and M2 are refitted once on all training seasons with their own penalties, then frozen. Both are scored on the test seasons next to the baselines.
    - The final evaluation's protocol is pre-registered separately, before any test-season row is loaded.

## Result (2026-11-10) `[DATA]`

Details in [M2](../modeling/m2.md).

- **Rain product:** 236 XEMA stations, 10,957 consecutive days with no missing values. A first build lost three days to a status-filter bug, which was fixed (commit 8f425a9).
- **Penalties:** (1000, 1) for both candidates, as for M1.
- **Decision: M2 is M2-lean.** Its pooled deviance is below M2-full's in all three schemes: −0.15% spatial, −0.50% environmental, −0.05% leave-one-season-out.
- **M2 against M1 (no verdict):** −1.26% spatial (7 of 10 folds), −2.08% environmental (8 of 9), −1.68% leave-one-season-out (17 of 23 seasons with presences).
- **Test seasons ([final evaluation](../modeling/final-evaluation.md#results-2026-11-11-data), 2026-11-11):**
    - M2 vs M1 is **inconclusive**: \(R = +0.49\%\) (−3.9%, +7.1%).
    - Both models beat all three ADR-0008 baselines.

## Decision (owner, 2026-11-11): M2 is the live model

- **Live forecasts use M2,** as frozen for the final evaluation (`m2.json`, XEMA rain).
- **Why `[INF]`:** on the test seasons M2 ties M1 on deviance (\(R\) +0.49%, −3.9% to +7.1%) and beats all three ADR-0008 baselines. It is also better calibrated (slope 1.07 vs 1.36) and simpler, with two smooths fewer.
- **M1 stays frozen** as the reference model of the H-tests nested on it.

## Consequences

- **Optimism:** M2's changes were chosen on the training seasons, so its training-CV scores are optimistic. The test seasons neither confirmed nor excluded the gain.
- **Live forecasts with M2 depend on XEMA's open data arriving in time.** On 2026-10-28 the mirror held data to 2026-10-24 ([sources](../data/sources.md)) `[DATA]`, a lag of a few days.
- **Run time:** the rain product takes about 50 minutes to build; the arm-B build to 2022 took 46 minutes. The selection then runs two penalty grids.
- **Tests nested on M1 stay on M1.** H1–H14 were tested against M1, and their verdicts are not rerun on M2.

## Alternatives considered

- **Add the dry-wind index (H11a):** no predictive gain, and live use would need hourly ERA5-Land every week.
- **One smoothing penalty per term** (ADR-0016 amendment 1, deferred option): it might settle the `pygam`–`mgcv` gap on temperature, but it needs a 6-D search, and no prediction gain is in sight.
- **M2 replaces M1 everywhere,** including as the offset of the confirmatory runs: rejected. It would deviate from those pre-registrations, and it would lose the test-season comparison of M2 with M1.
- **Arm B′ (XEMA + AEMET):** it did not beat ERA5-Land in H10b (6 of 10 folds), and it adds a second network to keep current.
