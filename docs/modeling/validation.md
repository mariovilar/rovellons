# Validation protocol

How the model will be evaluated, and why. The protocol is fixed before any model is fitted (see [ADR-0008](../adr/0008-validation-protocol.md)).

## Lessons from the literature

### The cross-validation scheme nearly doubles the estimated error

Chapter I of the Morera thesis [@morera2024phd] (Table 2, p. 51; published as Morera et al. 2021, *Forest Ecosystems* 8:21) compares resampling schemes for total mushroom productivity. With a random forest and 15 predictors:

| Scheme | MSE | RMSE (kg/ha/yr) `[INF]` \(= \sqrt{\text{MSE}}\) |
|---|---|---|
| Random k-fold | 12,148 | ≈110 |
| Spatial CV | 18,356 | ≈135 |
| Environmental CV | 19,875 | ≈141 |

`[PR-FT]` / `[THESIS]`

Random k-fold measures error under conditions similar to training. Spatial or environmental blocks measure error in **new places or new climates**, which is what a map of Catalonia needs. The ranking between algorithms held across schemes (tree-based models best), but the absolute error did not.

### More predictors, more extrapolation

Going from 5 to 15 predictors increased the area with low and medium climatic similarity to the training data by 58% and 50% respectively, and the models overestimated productivity on the coast (thesis Ch. I, §3.3, p. 52) [@morera2024phd]. `[INF]` The map must therefore carry an **area-of-applicability mask** (Meyer & Pebesma 2021 approach: dissimilarity index to training data in predictor space) instead of painting predictions everywhere.

### How the current benchmark was obtained

The only published, species-specific Catalan model for *L. deliciosus* [@morera2024ecoinf] (thesis Ch. III, §2.2, pp. 127–128):

- Random forest (`ranger`), monthly \(P\) and mean Tmax for August–November (8 predictors).
- Predictor selection by importance, Spearman correlation and prior knowledge; same subset for all species.
- Hyperparameters tuned by Bayesian optimisation (`mlr3mbo`) minimising RMSE under **10-fold environmental CV**.
- Daily Meteocat (SMC) and AEMET station data, interpolated and altitude-corrected to 1 km with `meteoland`.
- Result: **RMSE 30.03 kg/ha/yr** for *L. deliciosus* (Table S3) `[PR-SUPP]`. Observed regional means are 0.40–9.72 kg/ha/yr (Table S1), so the error is several times the mean.

## Comparability rules `[INF]`

To claim we beat the benchmark (hypothesis H13):

1. **Same response scale.** Aggregate weekly predictions to **annual kg/ha per plot** before computing RMSE.
2. **Same scheme.** 10-fold **environmental** CV with blocks defined in the same predictor space (Aug–Nov monthly \(P\) and Tmax). Also report spatial-block CV.
3. **Same population.** Plots and years covered by the CTFC network subset we receive; report overlap with 1997–2022.
4. A weekly RMSE, or any RMSE from random k-fold, is **not** comparable with 30.03 and must not be presented as such.
5. **Two references.** Report the error against the published 30.03 *and* against our replication of the benchmark with its original tools (`ranger`, `mlr3mbo`, `meteoland`) in `reference/` ([ADR-0010](../adr/0010-r-verification.md)). Until the replication exists, list the implementation differences (`scikit-learn`, `optuna`, our weather inputs) next to any comparison.

Without CTFC plot data, H13 cannot be tested; the model is then evaluated on presence data only. The response, the estimand (recorded presence conditional on mycological activity, not ecological presence), the frozen test seasons and the block rules are in [ADR-0015](../adr/0015-presence-only-validation.md). Baseline results: [baselines](baselines.md).

## Protocol

### Splits

| Purpose | Split | Notes |
|---|---|---|
| Model selection / tuning | Environmental block CV (10 folds) | Blocks by k-means in climate space |
| Spatial generalisation | Spatial block CV | Block size ≥ residual spatial autocorrelation range |
| Temporal generalisation | **Held-out seasons** (e.g. train ≤ 2022, test 2023–2025) | Never tuned on |
| Live check | Current season, predictions frozen weekly before observation | Logged with timestamp |

### Metrics

- Kilogram-scale (if plot yields available): RMSE and MAE at annual-plot scale; weekly RMSE separately.
- Occurrence: AUC, Brier score, **calibration** (reliability curve), not only discrimination.
- Presence-only data (GBIF, citizen science): presence–background AUC with **target-group background** to control sampling bias toward roads and popular areas; Boyce index.
- Uncertainty: interval coverage (e.g. 80% intervals should contain ≈80% of observations).

### Baselines (the model must beat all of them)

1. **Climatology**: mean weekly productivity/occurrence by region and week of year (e.g. from the regional calendar in [@morera2024ecoinf] Fig. 2).
2. **Simple rain rule**: "\(\ge X\) mm in the last \(N\) days" with \(X\), \(N\) tuned on training data only.
3. **Heuristic score**: a literature-weighted score without fitting (the approach of apps like the one that inspired this project). Defined in [heuristic](heuristic.md).

Reporting a model that does not beat the rain rule is acceptable and will be published as such.

### Published validation targets (usable without CTFC data)

- 2014 record year in Catalonia: marketed group 74.3 kg/ha vs mean 23.1 [@alday2017funeco] `[PR-FT]`.
- Means by pine type [@demiguel2014foreco], [@martinezdearagon2007foreco] `[PR-FT]`.
- 23 Solsonès plots with km-precision UTM coordinates and 1997–2001 medians [@martinezdearagon2007foreco] (Table 1) `[PR-FT]`.
- *L. deliciosus* at Poblet: 2.9 kg/ha/yr [@liu2016foreco]; *Lactarius* group at Poblet 3.7 / 58.8 / 105.9 kg/ha in 2008 / 2009 / 2010 [@bonet2012foreco] (Table 1) `[PR-FT]`.
- Regional calendar (onset, peak, end) by bioclimatic region [@morera2024ecoinf] Fig. 2 (visual reading).
