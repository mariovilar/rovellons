# Baselines

Cross-validated results of the [ADR-0015](../adr/0015-presence-only-validation.md) baselines on the **training seasons** (≤ 2022). They set the bar every model must clear.

No test-season response (2023–2025) enters any fit or metric. Weather of those seasons is read from disk but filtered out before the climate clustering.

To reproduce: `rovellons build folds`, then `rovellons evaluate baselines`. Full output, with per-fold metrics and calibration tables, is written to `data/processed/baselines.{md,json}`.

## Folds (2026-11-05) `[DATA]`

- **Training rows**: 8,143 cell-weeks with fungal effort, 287 of them with a *Deliciosi* record.
- **Spatial folds** (H3 res-5 blocks): 25–26 presence cell-weeks per fold, except one fold with 58. That fold is a single block holding 58 training presences, which cannot be split.
    - Effort per fold ranges from 309 to 1,243 cell-weeks. The imbalance comes from the balancing rule: folds are balanced on presences, and the tie-break sends the blocks without presences to the folds that have the fewest presences so far.
- **Environmental folds** (k-means clusters): presences range from 1 to 73 per fold. Two clusters have 1 presence each (40 and 87 effort cell-weeks).
    - Their per-fold AUC and Boyce are reported but left out of the mean.

## Results, weeks starting September–December (primary window) `[DATA]`

| Baseline | Spatial CV: deviance / obs-day (pooled) | Spatial CV: AUC (folds) | Spatial CV: Boyce (folds) | Environmental CV: deviance / obs-day (pooled) | Environmental CV: AUC (folds) |
|---|---|---|---|---|---|
| Constant (overall training share) | 0.3961 | 0.50 | — | 0.3983 | 0.50 |
| Climatology (ISO week) | **0.3912** | 0.48 ± 0.05 | 0.37 ± 0.25 | **0.3935** | 0.51 ± 0.06 |
| Climatology by cluster × week | 0.4065 | 0.58 ± 0.05 | −0.06 ± 0.42 | — (not defined) | — |
| Rain rule | 0.3927 | 0.55 ± 0.05 | — | 0.3956 | 0.57 ± 0.07 |
| [Heuristic score](heuristic.md) (untrained rules) | 0.3918 | 0.55 ± 0.06 | 0.52 ± 0.43 | 0.3962 | **0.58 ± 0.09** |

- **How the columns are computed:** deviance is pooled over all out-of-fold predictions. AUC and Boyce are the mean ± s.d. over folds with at least 5 presence cell-weeks: 10 of 10 spatial folds, 8 of 10 environmental folds.
- **Rain rule:** in most folds it picks "≥ 60 mm in the last 28 days"; in the rest, "≥ 80 mm in 35 days".
- **Over all weeks**, the climatology reaches AUC 0.68 (spatial CV). The difference from the autumn-only 0.48 is the seasonality that the primary window removes.

## Reading `[INF]`

- **Within autumn, the baselines barely beat a constant.** The best gain in deviance is 1.2% (climatology), and climatology does not rank cell-weeks within autumn (AUC ≈ 0.5). This fits the estimand: the other fungi in the denominator follow the same seasonal and rain rhythm, so most of the common signal cancels.
- **Bar to beat:** the climatology deviance, 0.3912 under spatial CV and 0.3935 under environmental CV. AUC must also exceed the rain rule's under spatial CV (0.55, tied with the heuristic) and the heuristic's under environmental CV (0.58).
- **The cluster × week climatology ranks better (AUC 0.58) but calibrates worse than the constant**, and its Boyce is ≈ 0. This points to a spatial signal, and to too little shrinkage for groups with few records. A fitted model with a smooth spatial or climatic term should capture it.
- **The rain-rule threshold is not evidence for H14.** "≥ 60 mm / 28 days" is of the same order as the ≈60–80 mm September threshold, but it is a different quantity: a rolling window in any month, applied to the share rather than to fruiting.

## Implementation choices `[INF]`

These are not fixed by ADR-0015.

| Choice | Rule |
|---|---|
| Climate space | ADR-0015 names "monthly \(P\) for August–November and mean Tmax for August–November". Read as 8 variables, as in Morera et al. 2024: monthly \(P\) and monthly mean Tmax for each of the four months |
| Shrinkage | Every group share is shrunk towards its parent share with the weight of 1 observer-day: cluster × week towards week, week towards overall. No share is ever exactly 0 |
| Rain-rule tuning | \(N\) and \(X\) minimise the in-sample deviance on each outer training set; no nested CV. The held-out fold never enters the choice |
| Cluster × week climatology | Implemented for the spatial split only. ADR-0015 also allows it in a temporal split, which does not exist yet inside the training seasons |
| Rank metrics | AUC and Boyce are computed within each fold, then averaged. Pooled across folds, they would rank one fold's model against another's: a constant scored AUC 0.31 that way. Folds with fewer than 5 presence cell-weeks are left out of the mean |
| Boyce | Undefined for fewer than 3 distinct scores, so it is undefined for the constant and the rain rule |
| Calibration | Bins of ≈equal observer-days, by predicted share. Tied predictions always share a bin |
| Heuristic score | Rules of [heuristic](heuristic.md), approved by the owner. AUC and Boyce use the raw score. Deviance uses a share per score level, shrunk to the overall share and made monotone by isotonic regression on the training folds |
