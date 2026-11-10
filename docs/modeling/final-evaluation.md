# Final evaluation on the test seasons

**Status: pre-registered 2026-11-10, not run.**

- **Before this was written,** only the per-season presence totals of the test seasons had been seen ([ADR-0015](../adr/0015-presence-only-validation.md)). No test-season row has been loaded.
- **Once only:** the evaluation runs once. Its result is reported whatever it shows.
- **Two parts, run together:**
    1. Scores of the frozen models and baselines, by the rules on this page.
    2. The confirmatory runs pre-registered earlier, with their own specifications unchanged:
        - [H5](hypothesis-tests.md#h5-the-season-peaks-later-at-low-coastal-sites), refitted on the test rows;
        - [H14](hypothesis-tests.md#h14-confirmatory-test-on-the-frozen-test-seasons), with M1 as the offset;
        - [the H11 binary episode](hypothesis-tests.md#h11-binary-episode-confirmatory-test-on-the-frozen-test-seasons), with M1 as the offset.

## Models

Every model is fitted once, on all training cell-weeks with fungal effort (seasons ≤ 2022). Nothing is refitted or tuned on test rows, except the parameters each confirmatory run estimates (above).

| Model | Definition |
|---|---|
| Constant, climatology, climatology by cluster × week, rain rule, heuristic | The baselines of [ADR-0015](../adr/0015-presence-only-validation.md) ([baselines](baselines.md)) |
| **M1** | [ADR-0016](../adr/0016-first-model.md) with amendment 2: ERA5-Land rain, penalties from `m1.json` |
| **M2** | [ADR-0021](../adr/0021-m2-station-rain.md): XEMA rain, terms and penalties from `m2.json`. Selected 2026-11-10 as M2-lean, λ = (1000, 1) ([M2](m2.md)) |

## Rows

- **Test rows:** cell-weeks with fungal effort whose Monday falls 2023-08-01 … 2026-07-31 (split `test`).
- **Windows:** the primary window is weeks starting September–December, as in training. All weeks are also reported.
- **Same rows for every model.** If a row lacks an input for any model, it is dropped for all of them, and the number dropped is reported.
- **Confirmatory runs:** H14 and the H11 episode use these same rows, within their own months. H5 needs no weather, so it uses every test row with effort in its own months.

## Metrics

- **Primary:** pooled binomial deviance per observer-day, primary window.
- **Also reported, with no verdict:**
    - **AUC** of presence cell-weeks, pooled over the test rows. Pooling is fair here because each model makes a single fit; in CV it was not. The heuristic is ranked by its own score, as in training.
    - **Boyce index,** and a **calibration table** (10 bins of predicted share: mean predicted share vs observed share).
    - **Calibration intercept and slope:** the logistic regression of the share on each model's logit.
    - **Deviance by season,** with presence cell-weeks and effort cell-weeks per season.
    - **Optimism:** each model's test deviance next to its training spatial-CV deviance.

## Uncertainty

- **Method:** cluster bootstrap over weeks (`week_start`), 2,000 resamples, seed 0, percentile 95% intervals.
    - **Why weeks `[INF]`:** all cells of a week share its weather, and weather is where the models differ.
- **Quantity compared:** the relative difference R(a, b) = (D_a − D_b) / D_b of pooled deviances, primary window. R < 0 means a fits better than b.

## Decision rules

### (a) M2 against M1 (margin 0.5%, as in H10b and ADR-0021)

| Verdict | Condition |
|---|---|
| **M2 better** | the interval of R(M2, M1) lies below 0, and R̂ ≤ −0.5% |
| **M2 not better** | the interval's lower bound is above −0.5%, so a gain of ≥ 0.5% is excluded |
| **Inconclusive** | any other outcome |

### (b) Each of M1 and M2 against each baseline

- **The baselines judged:** climatology, rain rule and heuristic, the three that [ADR-0008](../adr/0008-validation-protocol.md) makes mandatory. The constant and the cluster climatology are reported only.

| Verdict, per pair | Condition |
|---|---|
| **Beats** | the interval of R(model, baseline) lies below 0 |
| **Worse** | the interval lies above 0 |
| **Tie** | any other outcome |

- **"Beats all baselines" (ADR-0008):** the model beats all three.

## Expected precision `[INF]`

- **The test seasons hold 65 presence cell-weeks** in all months, against 287 in training. Fewer fall in the primary window.
- **(a) is likely inconclusive.** M2's main change gave a 1.14% gain in training, and it sat exactly at H10's threshold with 285 presence cell-weeks.
- **(b) has a better chance.** In training, M1's spatial-CV deviance was 6.5% below the climatology's ([M1](m1.md)).
- **Reading a test failure:** a model that fails to beat the baselines is reported as such (ADR-0008).

## Implementation

- **Command:** `rovellons evaluate final --final-evaluation`.
    - It refuses to run without the flag.
    - It refuses to run if `data/processed/final.json` already exists.
- **Where test rows load:** only through this command. The training loader keeps refusing them.
- **Data versions:** the output records the GBIF DOIs and the weather files named in the table manifest, and the creation dates of `rain_xema.nc`, `m1.json` and `m2.json`.
- **Check before running:** the code is checked against this text before the run.
    - **Dry run (2026-11-10):** the whole code path ran on training seasons only, fitted on seasons ≤ 2019 and scored on 2020–2022. These data had been seen, so the run is no evidence. It found one bug, a presence count on a Boolean column, which was fixed before any test-season row was loaded.
- **Clarification (2026-11-10, before the run):** in H14 and the H11 binary episode, the maximum-likelihood fit of β may not converge. For example, no presence among the episode rows sends β̂ to −∞, and then there is no Wald interval. The outcome is then `inconclusive (not converged)`, and β̂ is reported. The dry run met this case for the H11 episode on 2020–2022 rows. The original texts had not covered it.
