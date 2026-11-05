# ADR-0016: First model: binomial GAM with a boosting reference

- **Status**: Proposed
- **Date**: 2026-11-05

## Context

- **Response and splits:** [ADR-0015](0015-presence-only-validation.md) fixes the response: the binomial share of fungal observer-days with a *Deliciosi* record. It also fixes the splits.
- **Baselines to beat:** the [baselines](../modeling/baselines.md) set the bar under spatial CV, September–December: deviance 0.3912 per observer-day and AUC 0.55 `[DATA]`.
- **Hypotheses:** H1–H4 and H14 ask for the shape of rain and temperature effects ([hypotheses](../modeling/hypotheses.md)). That needs a model whose terms can be read, not only scored.
- **Phenology:** the peak shifts by ≈6–7 weeks between montane and meso-Mediterranean regions [@morera2024ecoinf](../literature/notes/morera2024ecoinf.md) `[PR-FT]` (visual reading, Fig. 2).
- **Python routes** ([ADR-0010](0010-r-verification.md)), checked 2026-11-05 `[DATA]`:
    - statsmodels `GLMGam`: additive smooths only, with no tensor-product term.
    - `pygam` 0.12: has `te()` and cyclic bases, and runs on Python 3.14 with numpy 2.5. It requires `scipy < 1.17`. Its binomial distribution takes one fixed number of trials.

## Decision (owner, 2026-11-05)

1. **Main model: binomial GAM.**
    - **Library:** `pygam`, with `scipy` pinned below 1.17 as `pygam` requires.
    - **Binomial with varying trials:** each cell-week becomes two weighted rows: success (weight `n_pres_obsdays`) and failure (weight `n_bg_obsdays − n_pres_obsdays`). The likelihood is the same as the binomial's `[INF]`.
    - **Verification:** cross-check against `mgcv` in `reference/` (ADR-0010).
2. **Reference model: gradient boosting.**
    - **Library:** scikit-learn `HistGradientBoostingClassifier`, on the same weighted rows and with the same inputs.
    - **Purpose:** it shows how much signal the GAM's smooth additive form leaves out. It is not a candidate for hypothesis tests.
3. **Terms of the first model (M1):**

| Term | Variables (from the [weekly table](../data/weekly-table.md)) |
|---|---|
| Smooth | `p_28d` (rain, 28 days) |
| Smooth | `wet_28d` (rain days, 28 days) |
| Smooth | `p_season` (rain since 1 August) |
| Smooth | `tmax_14d`, `tmin_14d` (one smooth each) |
| Tensor smooth | ISO week of year (cyclic basis) × `clim_tmax`. `clim_tmax` is the cell's mean daily Tmax for August–November over the training seasons, from its ERA5-Land point: a continuous stand-in for region and altitude |

4. **Later terms:** every other variable enters later, through the hypothesis that names it, as a nested comparison against M1. Examples: the lagged blocks for H1, `p_sep` for H14.
5. **Tuning** (amended 2026-11-05, see [Amendment](#amendment-2026-11-05-two-smoothing-penalties)):
    - GAM: two smoothing penalties, one shared by the single smooths and one for the week × climate tensor, picked from a 2-D log grid. Originally: one multiplier shared by all terms.
    - Boosting: learning rate, depth and number of iterations, from a small grid.
    - Both are chosen by mean binomial deviance under environmental CV (ADR-0008, ADR-0015).
    - Scores are then reported under spatial and environmental CV. The primary window is September–December, and models are compared with the baselines.
6. **Order of work:** the effort-as-covariate sensitivity model (ADR-0015) reuses the M1 terms, and comes after M1.

## Consequences

- One new dependency (`pygam`). `scipy` drops from 1.18 to 1.16 until `pygam` lifts its pin. `pygam`'s smoothing selection is less refined than `mgcv` REML (ADR-0010), so tuning by CV is the main control.
- Doubling the rows (success and failure) doubles memory. At ≈8,000 training cell-weeks this is negligible `[INF]`.
- `clim_tmax` under environmental CV: the held-out cluster's climate can fall outside the training range. The tensor smooth then extrapolates, and that is the error the scheme is meant to show.

## Alternatives considered

- **Statsmodels `GLMGam`:** no tensor term. Week × climate would need a hand-built basis and penalty.
- **Boosting as the main model:** more flexible, but its rain curves can be read only through partial dependence (owner's choice).
- **All ~30 weather variables, penalised:** correlated inputs make the terms hard to read.
- **Week × climate cluster as a factor:** undefined under environmental CV.

## Amendment 2026-11-05: two smoothing penalties

The owner approved replacing the single shared penalty after the `mgcv` cross-check ([M1](../modeling/m1.md#cross-check-with-mgcv-adr-0010)). Status stays Proposed.

| Fact (2026-11-05) | Evidence |
|---|---|
| With λ = 100 for all terms, `pygam` gives the week × climate tensor 4.7 effective degrees of freedom. `mgcv` REML, with one penalty per term and the same bases, gives it 13.9, and shrinks `wet_28d`, `p_season` and `tmax_14d` to straight lines | `reference/m1/m1_crosscheck.R` `[DATA]` |
| The M1 conclusions moved with the smoothing. The 28-day rain contrast fell from +1.15 to +0.79 (interval reaching 0), and warmer fortnights turned from −0.65 (not clear) to −1.88 (clear) | same `[DATA]` |

Decision: tune λ_smooth ∈ {10, 100, 1000, 10000} × λ_tensor ∈ {0.1, 1, 10, 100} under environmental CV. Result `[DATA]`: λ_smooth = 100, λ_tensor = 1. The tensor gets 6.4 effective degrees of freedom, environmental-CV deviance falls from 0.3760 to 0.3725, and the `pygam`–`mgcv` fitted logits correlate at 0.985 (from 0.962) ([M1](../modeling/m1.md)). Effects and hypothesis tests read the chosen pair from the tuning output, so they cannot drift from it. One penalty per term would be finer but needs a 6-D search; it stays an option if the `mgcv` check still disagrees.
