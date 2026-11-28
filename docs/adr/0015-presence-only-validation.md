# ADR-0015: Presence-only response and validation splits

- **Status**: Accepted (owner, 2026-11-13)
- **Date**: 2026-10-29

## Context

- CTFC plot yields are not expected, so H13 is untestable and the model learns from GBIF records only ([validation](../modeling/validation.md)). [ADR-0008](0008-validation-protocol.md) fixes the kinds of split, metric and baseline; it does not say what the response is or how the splits are drawn for presence-only data.
- The H3 × week table ([weekly table](../data/weekly-table.md)) of 2026-10-29 `[DATA]`:

| Fact | Value |
|---|---|
| Cell-weeks with fungal effort (\(\texttt{n\_bg\_obsdays} \ge 1\)) | 10,818 in 2,574 cells |
| …with a *Deliciosi* record | 352 (3.3%) in 221 cells; 371 observer-days |
| …of which in weeks starting September–December | 324 |
| Presence cell-weeks without effort, or with `n_pres_obsdays` > `n_bg_obsdays` | 0 (the background contains the presences) |
| Presence cell-weeks by season (August–July), 2022 / 2023 / 2024 / 2025 / 2026 | 17 / 9 / 32 / 24 / 0 |
| Spatial blocks with effort / with presences / largest block's share of presences | H3 res 4: 32 / 28 / 82 of 352; H3 res 5: 160 / 84 / 64 of 352 |

- Effort and fruiting are confounded: after rain, both other fungi and recorders go out `[INF]`. Dividing by fungal effort removes part of the rain signal; ignoring effort mixes fruiting with recorder behaviour. Without independent survey data, no model separates the two `[INF]`.
- The season-2026 count is 0 because GBIF publishes with a lag, not because there were no rovellons `[INF]`.

## Decision

### Response (owner, 2026-10-29)

1. **Main model**: binomial share. Rows are cell-weeks with \(\texttt{n\_bg\_obsdays} \ge 1\); successes `n_pres_obsdays`, trials `n_bg_obsdays`.
2. **Estimand**: the probability that a fungal observer-day in a cell-week includes a *Deliciosi* record. That is **recorded presence conditional on mycological activity**, not ecological presence. Results answer "which weather favours recording rovellons relative to other fungi". They do not answer "how likely are rovellons in this cell". The second question needs assumptions on sampling and detection that these data cannot check. Docs, web and commits must not word results as the second question.
3. **Sensitivity model**: the same rows and the same weather features, but the response is presence (`pres`) with `log(n_bg_obsdays)` as a covariate whose coefficient is estimated.
    - Report how predictions (rank correlation) and the estimated rain relationships (partial dependence) differ from the main model.
    - A conclusion that holds in only one of the two is reported as **not robust to the effort treatment**.

### Splits (owner, 2026-10-29)

| Split | Rule |
|---|---|
| **Test seasons** | Seasons 2023, 2024 and 2025: weeks whose Monday falls from 2023-08-01 to 2026-07-31. Frozen now; not used for fitting, tuning, feature or model choice until the final evaluation. 65 presence cell-weeks; 287 remain for training `[DATA]` |
| Live check | Season 2026 onwards (ADR-0008: predictions frozen weekly before observation) |
| **Spatial CV** | Blocks = H3 res-5 parent of the cell (≈253 km²). Blocks go to 10 folds, balanced by presence count: blocks in decreasing order of presences, each to the fold with the fewest so far. Recheck the block size against the range of residual spatial autocorrelation of the first fitted model; if the range exceeds the block width (≈17 km), move to res 4 |
| Environmental CV (tuning) | As ADR-0008: k-means, \(k = 10\), on per-point climatology of the training seasons, from daily ERA5-Land. Variables: monthly \(P\) for August–November and mean Tmax for August–November (the predictor space of [@morera2024ecoinf](../literature/notes/morera2024ecoinf.md)), standardised. Cells inherit their point's cluster; one cluster per fold |

The test seasons use the GBIF downloads named in the table manifest at fit time. A rerun on a newer download is reported separately with its DOIs.

### Metrics (owner, 2026-10-29)

- **Primary window**: weeks starting September–December. Metrics over all weeks are reported as secondary. The model is fitted on all weeks.
- **Selection metric** (proposed): mean binomial deviance on held-out folds. It is a proper score, so it rewards calibrated shares, not only ranking `[INF]`.
- **Also reported**: AUC (presence vs effort cell-weeks without presence), Boyce index, and a calibration curve of predicted vs observed share.

### Baselines (proposed; refines ADR-0008)

| Baseline | Definition |
|---|---|
| Climatology | Training share by ISO week of year. A cluster × week version uses the environmental clusters, but only in spatial and temporal splits: an environmental fold holds out its whole cluster |
| Rain rule | Share as a step function of "\(\ge X\) mm in the last \(N\) days", \(N \in \{7, 14, 21, 28, 35\}\), \(X\) and \(N\) tuned on training folds |
| Heuristic score | As ADR-0008; untrained |

## Consequences

- Effect sizes for rain are expected to be **underestimated** in the main model, because part of the rain signal also raises effort `[INF]`. The sensitivity model shows how much the conclusion depends on that.
- The map shows relative recording propensity, and its legend must say so. It is not a fruiting probability.
- With 287 training presences, fold metrics are noisy. Report each fold and the spread, not only the mean.
- The per-season presence counts above were seen before the freeze. Nothing else about the test seasons has been looked at.

## Alternatives considered

- **Effort as covariate as the main model**: more flexible, but the weather effect is harder to interpret. Kept as sensitivity.
- **Effort from non-fungal GBIF records** (all taxa): it measures people in the field independently of fruiting, but needs a large download. Not now; it could replace the sensitivity model later.
- **Test seasons 2022–2025 or 2024–2025**: more test data with less training data, or the other way round.
- **H3 res-4 blocks**: one block holds 23% of presences, which leaves the folds very unbalanced.
- **Metrics over all weeks as primary**: AUC would mostly reward knowing that rovellons are autumnal.
