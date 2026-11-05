# Baselines

Cross-validated results of the [ADR-0015](../adr/0015-presence-only-validation.md) baselines on the **training seasons** (≤ 2022). They set the bar every model must clear. The test seasons 2023–2025 were not loaded. To reproduce: `rovellons build folds`, then `rovellons evaluate baselines`. Full output, with per-fold metrics and calibration tables, is written to `data/processed/baselines.{md,json}`.

## Folds (2026-11-05) `[DATA]`

- **Training rows**: 8,143 cell-weeks with fungal effort, 287 of them with a *Deliciosi* record.
- **Spatial folds** (H3 res-5 blocks): 25–26 presence cell-weeks per fold, except one fold with 58. That fold is a single block holding 58 training presences, which cannot be split. Effort per fold ranges from 309 to 1,243 cell-weeks.
- **Environmental folds** (k-means clusters): presences range from 1 to 73 per fold. Two clusters have 1 presence each (40 and 87 effort cell-weeks), so their fold metrics are close to meaningless.

## Results, weeks starting September–December (primary window) `[DATA]`

| Baseline | Spatial CV: deviance / obs-day | Spatial CV: AUC | Environmental CV: deviance / obs-day | Environmental CV: AUC |
|---|---|---|---|---|
| Constant (overall training share) | 0.3961 | 0.50 | 0.3983 | 0.50 |
| Climatology (ISO week) | **0.3912** | 0.48 ± 0.05 | **0.3935** | 0.47 ± 0.13 |
| Climatology by cluster × week | 0.4065 | 0.58 ± 0.05 | — (not defined) | — |
| Rain rule | 0.3927 | 0.55 ± 0.05 | 0.3956 | 0.52 ± 0.17 |

- Deviance is pooled over all out-of-fold predictions. AUC is the mean ± s.d. over folds.
- **Rain rule**: in most folds it picks "≥ 60 mm in the last 28 days"; in the rest, "≥ 80 mm in 35 days".
- **Over all weeks** the climatology reaches AUC 0.68 (spatial CV). The difference from the autumn-only 0.48 is the seasonality the primary window removes.

## Reading `[INF]`

- **Within autumn, the baselines barely beat a constant.** The best gain in deviance is 1.2% (climatology). Climatology does not rank cell-weeks within autumn at all (AUC < 0.5). This fits the estimand: the other fungi in the denominator follow the same seasonal and rain rhythm, so most of the common signal cancels.
- **Bar to beat:** the climatology deviance, 0.3912 under spatial CV and 0.3935 under environmental CV. AUC must also exceed the rain rule's (0.55 spatial).
- **The cluster × week climatology ranks better (AUC 0.58) but calibrates worse** than the constant. This points to a spatial signal, and to too little shrinkage for groups with few records. A fitted model with a smooth spatial or climatic term should capture it.
- **The rain-rule threshold is not evidence for H14.** "≥ 60 mm / 28 days" has the same order of magnitude as the ≈60–80 mm September threshold, but it is a different quantity: a rolling window in any month, applied to the share rather than to fruiting.

## Implementation choices `[INF]`

These are not fixed by ADR-0015.

| Choice | Rule |
|---|---|
| Shrinkage | Every group share is shrunk towards its parent share with the weight of 1 observer-day: cluster × week towards week, week towards overall. No share is ever exactly 0 |
| Rank metrics | AUC and Boyce are computed within each fold and then averaged. Pooled across folds, they would rank one fold's model against another's: a constant scored AUC 0.31 that way |
| Boyce | Undefined for fewer than 3 distinct scores, so it is undefined for the constant and the rain rule |
| Heuristic score | Not implemented: ADR-0008 does not define it yet |
