# Final evaluation on the test seasons

**Status: pre-registered 2026-11-10, run once 2026-11-11.** The [results](#results-2026-11-11-data) are at the end. Everything above them is the text as pre-registered, with its two dated notes.

- **Before this was written,** only the per-season presence totals of the test seasons had been seen ([ADR-0015](../adr/0015-presence-only-validation.md)). No test-season row had been loaded.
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
| **M2** | [ADR-0021](../adr/0021-m2-station-rain.md): XEMA rain, terms and penalties from `m2.json`. Selected 2026-11-10 as M2-lean, \(\lambda = (1000, 1)\) ([M2](m2.md)) |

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
- **Quantity compared:** the relative difference \(R(a, b) = (D_a - D_b) / D_b\) of pooled deviances, primary window. \(R < 0\) means \(a\) fits better than \(b\).

## Decision rules

### (a) M2 against M1 (margin 0.5%, as in H10b and ADR-0021)

| Verdict | Condition |
|---|---|
| **M2 better** | the interval of \(R(\text{M2}, \text{M1})\) lies below 0, and \(\hat{R} \le -0.5\%\) |
| **M2 not better** | the interval's lower bound is above −0.5%, so a gain of ≥ 0.5% is excluded |
| **Inconclusive** | any other outcome |

### (b) Each of M1 and M2 against each baseline

- **The baselines judged:** climatology, rain rule and heuristic, the three that [ADR-0008](../adr/0008-validation-protocol.md) makes mandatory. The constant and the cluster climatology are reported only.

| Verdict, per pair | Condition |
|---|---|
| **Beats** | the interval of \(R(\text{model}, \text{baseline})\) lies below 0 |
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
- **Clarification (2026-11-10, before the run):** in H14 and the H11 binary episode, the maximum-likelihood fit of \(\beta\) may not converge. For example, no presence among the episode rows sends \(\hat{\beta}\) to \(-\infty\), and then there is no Wald interval. The outcome is then `inconclusive (not converged)`, and \(\hat{\beta}\) is reported. The dry run met this case for the H11 episode on 2020–2022 rows. The original texts had not covered it.

## Results (2026-11-11) `[DATA]`

Run once, with `rovellons evaluate final --final-evaluation` at commit d6fe199. Output: `data/processed/final.json` and `data/processed/final_h5.json`.

- **Data versions:** GBIF downloads [10.15468/dl.sv2w8y](https://doi.org/10.15468/dl.sv2w8y) (*Deliciosi*) and [10.15468/dl.dgudhp](https://doi.org/10.15468/dl.dgudhp) (fungi).
    - Weather: ERA5-Land through Earth Data Hub, retrieved 2026-10-28 (rain) and 2026-10-29 (temperature).
    - XEMA retrieved 2026-10-28. `rain_xema.nc` built 2026-11-10.
    - `m1.json` created 2026-11-05, `m2.json` 2026-11-10.
- **Rows:**
    - Primary window: 1,486 test cell-weeks, 61 of them with a presence.
    - All weeks: 2,595 cell-weeks, 65 with a presence.
    - No row lacked an input, so none was dropped.

### Scores, primary window (weeks starting September–December)

| Model | Deviance per observer-day | \(R\) vs M1 | AUC | Boyce | Calibration intercept, slope |
|---|---|---|---|---|---|
| Constant | 0.3167 | +9.6% | 0.50 | — | — |
| Climatology | 0.3139 | +8.6% | 0.51 | 0.42 | −1.19, 0.68 |
| Climatology by cluster × week | 0.3070 | +6.3% | 0.70 | 0.13 | −1.49, 0.52 |
| Rain rule | 0.3269 | +13.1% | 0.50 | — | −3.61, −0.13 |
| Heuristic | 0.3163 | +9.5% | 0.54 | 0.34 | −2.01, 0.36 |
| **M1** | **0.2889** | — | **0.73** | 0.30 | 0.77, 1.36 |
| **M2** | 0.2903 | +0.5% | **0.73** | 0.60 | 0.10, 1.07 |

- **\(R\) vs M1** is \((D_\text{model} - D_\text{M1}) / D_\text{M1}\), for orientation only. The verdicts below use the bootstrap.
- **Missing values:** the Boyce index is undefined for the constant and the rain rule, whose predictions take one or two values only. The constant has no slope to fit.

### Verdicts (pre-registered rules)

| Comparison | \(\hat{R}\) | 95% interval (week bootstrap) | Verdict |
|---|---|---|---|
| **(a) M2 vs M1** | +0.49% | (−3.92%, +7.08%) | **Inconclusive** |
| (b) M1 vs climatology | −7.96% | (−11.54%, −4.26%) | Beats |
| (b) M1 vs rain rule | −11.62% | (−19.12%, −3.89%) | Beats |
| (b) M1 vs heuristic | −8.66% | (−14.10%, −3.09%) | Beats |
| (b) M2 vs climatology | −7.50% | (−12.12%, −2.68%) | Beats |
| (b) M2 vs rain rule | −11.18% | (−15.65%, −5.88%) | Beats |
| (b) M2 vs heuristic | −8.21% | (−15.43%, −1.44%) | Beats |

- **M1 and M2 each beat all three baselines** of [ADR-0008](../adr/0008-validation-protocol.md).
- **Reported only, no verdict:**

    | Pair | \(\hat{R}\) | 95% interval |
    |---|---|---|
    | M1 vs constant | −8.77% | (−13.67%, −2.72%) |
    | M1 vs cluster climatology | −5.91% | (−11.66%, +0.05%) |
    | M2 vs constant | −8.32% | (−13.94%, −2.45%) |
    | M2 vs cluster climatology | −5.45% | (−12.58%, +2.45%) |

### By season, primary window

| Season | Cell-weeks | Presence cell-weeks | Climatology | Cluster climatology | M1 | M2 |
|---|---|---|---|---|---|---|
| 2023 | 263 | 9 | 0.2760 | 0.2745 | 0.2490 | **0.2378** |
| 2024 | 702 | 29 | 0.3315 | 0.3213 | 0.3178 | **0.3102** |
| 2025 | 521 | 23 | 0.3095 | 0.3045 | **0.2711** | 0.2902 |

### All weeks

| Model | Deviance | AUC | Boyce |
|---|---|---|---|
| Climatology | 0.2012 | 0.70 | 0.68 |
| Climatology by cluster × week | 0.2021 | 0.79 | 0.12 |
| Heuristic | 0.2055 | 0.68 | 0.34 |
| M1 | 0.1827 | 0.82 | 0.31 |
| M2 | 0.1827 | 0.83 | 0.71 |

### Optimism

| Model | Training spatial CV | Test | Gap to climatology, training → test |
|---|---|---|---|
| Constant | 0.3961 | 0.3167 | — |
| Climatology | 0.3912 | 0.3139 | — |
| M1 | 0.3658 | 0.2889 | −6.5% → −8.0% |
| M2 | 0.3612 | 0.2903 | −7.7% → −7.5% |

- **Absolute deviances fall for every model, the constant too.** The test rows are easier to score, so absolute values cannot be compared across the two periods `[INF]`. The gap to the climatology can.

### Confirmatory runs

Details in [hypothesis tests](hypothesis-tests.md#confirmatory-runs-on-the-test-seasons-data).

| Test | Preconditions | Estimate (95% interval) | Verdict |
|---|---|---|---|
| H5: peak later at low coastal sites | — (hump in the fit and in all resamples) | \(\Delta = +5.5\) weeks (+1.9, +10.2) | **Supported** |
| H14: September step at 70 mm, M1 offset | met: 23% of rows below 70 mm, 44 presence cell-weeks | \(\beta = -0.21\) (−0.53, +0.11) | **Not supported** |
| H11 binary episode, M1 offset | met: 86 episode rows, 61 presence cell-weeks | \(\beta = -0.80\) (−2.21, +0.61) | **Inconclusive** |

### Reading `[INF]`

- **Both models beat the baselines on unseen seasons.** The gap to the climatology holds from training CV to the test seasons: about 8% in deviance. AUC rises from 0.51 (climatology) and 0.70 (cluster climatology) to 0.73.
- **Station rain did not show its gain on the test seasons.**
    - M2 is better in 2023 and 2024, but worse in 2025, so it ends level with M1 overall. The interval of \(R\) runs from −3.9% to +7.1%. It cannot exclude the 1–2% gain seen in training, or a loss of similar size.
    - As expected, (a) is inconclusive: with 61 presence cell-weeks the interval is several times wider than the gain sought.
- **M2 is better calibrated.**
    - Its calibration slope is 1.07, against M1's 1.36, and its Boyce index is higher (0.60 vs 0.30).
    - A slope above 1 means the model's spread of predictions is too narrow. M2's is close to right.
    - No verdict was pre-registered on calibration, so this is descriptive.
- **The cluster climatology is the strongest baseline.** Neither model's interval against it clears 0. It was not one of the judged baselines.
- **For live use:** both models pass ADR-0008's requirement. The test seasons give no ground to prefer either on deviance. Choosing one was an owner's decision, outside this protocol: **M2** (2026-11-11, [ADR-0021](../adr/0021-m2-station-rain.md#decision-owner-2026-11-11-m2-is-the-live-model)).
