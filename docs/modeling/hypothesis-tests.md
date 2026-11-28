# Hypothesis tests on M1

Tests of register entries ([hypotheses](hypotheses.md)) built as models nested on M1 ([ADR-0016](../adr/0016-first-model.md), [M1](m1.md)).

- **Pre-registration:** each test's specification and decision rules were committed **before** the test was run. The results sections were added afterwards. The specification is our own design `[INF]`: ADR-0005 asks for a test plan, not for these thresholds.
- **Data:** training seasons only (≤ 2022), cell-weeks with fungal effort, the binomial share of ADR-0015. The exception is the three confirmatory runs (H5, H14, the H11 binary episode), run once on the test seasons at the [final evaluation](final-evaluation.md) ([results](#confirmatory-runs-on-the-test-seasons-data)).
- **Settings:** M1's tuned penalties, read from `m1.json`. Since the ADR-0016 amendment of 2026-11-05 these are \(\lambda_\text{smooth} = 100\) and \(\lambda_\text{tensor} = 1\). The first run used \(\lambda = 100\) for every term.
- **Intervals:** 95% model-based intervals from `pygam`'s covariance, conditional on \(\lambda\).
- **Effect sizes:** a smooth's effect is its 5th → 95th training-percentile contrast on the logit scale, other inputs at their medians, as in [M1](m1.md#partial-effects-and-the-effort-sensitivity-model).

## H1: rain acts with a 15–20-day lag

### Specification (pre-registered 2026-11-05)

- **Model M1-H1:** M1 with `s(p_28d)` replaced by one smooth per lag block: `p_7d` (days 1–7 before the cutoff), `p_d8_14`, `p_d15_21`, `p_d22_28`, `p_d29_35`. The other M1 terms are unchanged.
- **Lag mapping `[INF]`:**
    - Rain on day \(k\) before the cutoff precedes the days of the response week by \(k+1\) to \(k+7\) days.
    - So block 8–14 covers lags 9–21 days and block 15–21 covers 16–28. Both contain the 15–20-day lag.
    - Block 1–7 covers lags 2–14; blocks 22–35 cover lags ≥ 23.
    - Weekly grain blurs the lag by up to 6 days ([weekly table](../data/weekly-table.md#known-limitations-inf)), so the test can locate the lag only to within a block.
- **Decision:**
    - **Supported:** the largest positive block contrast is in block 8–14 or 15–21, its interval excludes 0, and the point estimate of block 1–7 is smaller.
    - **Not supported:** the largest positive contrast with an interval excluding 0 is in block 1–7 or in a block ≥ 22.
    - **Inconclusive:** any other outcome, including no block whose interval excludes 0.
- **Also reported, not used in the decision:** spatial-CV deviance (September–December) of M1-H1 vs M1.

## H14: September rain acts as a threshold at ≈60–80 mm

### Specification (pre-registered 2026-11-05)

- **Rows:** cell-weeks whose week starts October–December. September has closed, so `p_sep` is the full September total.
- **Model M1-H14:** M1 plus an unpenalised step term \(\beta \cdot 1[\texttt{p\_sep} \ge b]\).
- **Breakpoint:**
    - \(b\) is profiled over 20, 30, …, 200 mm; \(\hat{b}\) is the value with the lowest deviance.
    - **Profile interval:** every \(b\) whose deviance is within 3.84 of the minimum. This is approximate, because breakpoints violate the regularity the \(\chi^2\) rule assumes.
- **Step effect:** \(\beta\) at \(\hat{b}\) with its 95% interval. It is optimistic, because it is conditional on \(\hat{b}\).
- **Prediction:** spatial-CV deviance of M1-H14 with \(b\) fixed in advance at **70 mm** (the literature midpoint, so nothing is tuned), compared with M1 refitted on the same rows.
- **Decision:**
    - **Supported:** \(\beta > 0\) with its interval excluding 0 at \(\hat{b}\); the profile interval overlaps 60–80 mm; and the CV deviance at 70 mm is not worse than M1's.
    - **Not supported:** \(\beta\)'s interval at \(\hat{b}\) includes 0. If \(\beta > 0\) is clear but the profile interval excludes 60–80 mm, the result is "not supported as stated", and the location is reported.
    - **Inconclusive:** any other outcome.

## H3: functional form of the rain effect

### Specification (pre-registered 2026-11-05)

H3 asks which published form of the rain effect fits our data ([hypotheses](hypotheses.md)). We test it in two parts, on the training seasons, with M1's tuned penalties. The rules apply the [lessons](#lessons-for-later-pre-registrations-inf) of the H1/H14 tests: no "largest" without a margin, and preconditions before any verdict.

**What had been seen before this was written:**

- The M1 contrast of the 28-day rain smooth (5th → 95th percentile). Its curve shape was saved in `m1_effects.json` but not inspected.
- The distribution of `p_oct` on the H3b rows. That is a predictor, not the response.
- Nothing about `p_oct` and the response together.

#### H3a: form of the 28-day rain effect

- **Rows:** all training cell-weeks with effort, as in M1. Score on weeks starting September–December.
- **Models:** M1 with `s(p_28d)` replaced by unpenalised parametric terms. Everything else is unchanged.

| Form | Term(s) | Literature analogue |
|---|---|---|
| linear | `p_28d` | exponential in mm: yield ×1.33 per +10 mm Aug+Sep [@bonet2012foreco](../literature/notes/bonet2012foreco.md) `[PR-FT]` |
| log | \(\log(1 + \texttt{p\_28d})\) | \(\ln P\) in occurrence [@taye2016funeco](../literature/notes/taye2016funeco.md), [@bonet2010cjfr](../literature/notes/bonet2010cjfr.md) `[PR-FT]` |
| hump | \(\texttt{p\_28d} + \sqrt{\texttt{p\_28d}}\) | \(-0.045\cdot P + 1.006\cdot\sqrt{P}\) for October rain [@karavani2018agrformet](../literature/notes/karavani2018agrformet.md) `[PR-SUPP]` |
| spline | `s(p_28d)` (M1 itself) | flexible reference |

- The literature forms concern seasonal sums (Aug–Sep, Aug–Oct, October). Applying them to the 28-day rolling sum is our analogue, not a replication `[INF]`.
- **Score:** per-fold deviance per observer-day (September–December) under spatial CV, 10 folds.
- **Comparison rule:** form A **beats** form B when A's fold deviance is lower in at least 8 of the 10 folds. A one-sided sign test gives \(p \approx 0.055\) for 8 of 10, so a single noisy fold cannot decide.
- **Decision:**
    - **Supported: *form*** — one parametric form beats both other parametric forms. The report also states whether it beats the spline.
    - **Inconclusive** — no parametric form beats both others; the forms are not distinguishable.
    - There is no "not supported": H3a asks *which* form, not *whether*.

#### H3b: the October hump (optimum ≈125 mm)

- **Rows:** training cell-weeks with effort, weeks starting November–December. October has closed, so `p_oct` is the full October total. 1,632 rows, 81 with a presence.
- **Model:** M1 plus unpenalised \(\beta_1\cdot\texttt{p\_oct} + \beta_2\cdot\sqrt{\texttt{p\_oct}}\). The hump's optimum is \(P^* = (\beta_2 / (2\cdot|\beta_1|))^2\), with a delta-method 95% interval.
- **Preconditions:**
    - at least 30 presence cell-weeks (81: met);
    - the 90th percentile of \(\texttt{p\_oct} \ge 175\) mm, so there are data beyond the claimed optimum (220 mm: met).
- **Decision:**
    - **Supported:** \(\beta_1 < 0\) and \(\beta_2 > 0\), both intervals excluding 0; \(P^*\) inside the 10th–90th percentile of `p_oct` (39–220 mm); and \(P^*\)'s interval overlaps 75–175 mm and is at most 150 mm wide.
    - **Not supported as stated:** a clear hump (as above), but \(P^*\)'s interval excludes 75–175 mm. The location is reported.
    - **Not supported:** the fitted effect still rises beyond 125 mm. That is, the contrast \(f(220\text{ mm}) - f(125\text{ mm})\), with \(f = \beta_1\cdot P + \beta_2\cdot\sqrt{P}\), has an interval whose lower bound is > 0.
    - **Inconclusive:** any other outcome, including no clear curvature.
- **Also reported, not used in the decisions:** spatial-CV deviance (November–December) of the H3b model vs M1 on the same rows. The decision does not use it, because a hump can be real without improving prediction at this sample size `[INF]`.

## H2: spread rain beats concentrated rain, for equal totals

### Specification (pre-registered 2026-11-05)

**What had been seen before this was written:**

- M1's rain-day contrast (`wet_28d`, no detectable effect).
- Correlations between the predictors on the training rows: `wet_28d` with `p_28d_maxshare` −0.67, `wet_28d` with `p_28d` +0.74, `p_28d_maxshare` with `p_28d` −0.36.
- Their quartiles: `wet_28d` 7 / 11 / 14 days, `p_28d_maxshare` 0.208 / 0.274 / 0.372.
- Nothing about `p_28d_maxshare` and the response together.

**Specification:**

- **Rows:** training cell-weeks with effort and a defined `p_28d_maxshare`. 8,126 rows: the 17 dry windows (< 1 mm in 28 days) have no maximum share. Scored on weeks starting September–December.
- **Model M1-H2:** M1 as defined when the test is run, plus `s(p_28d_maxshare)`. M1 already holds the 28-day total and `s(wet_28d)`, so both spread terms are conditional on the total.
- **Primary quantity: a joint "spread" contrast** at the median 28-day total, logit scale with a 95% interval.
    - From *concentrated*: `wet_28d` at its 25th percentile (7 days) and `p_28d_maxshare` at its 75th (0.372).
    - To *spread*: `wet_28d` at its 75th percentile (14 days) and `p_28d_maxshare` at its 25th (0.208).
    - Because the two inputs are correlated (\(r = -0.67\)), the joint move stays inside the data, which moving each alone would not (lesson from Tmax/Tmin).
- **Practical margin:** an odds ratio of 1.25 (0.223 logit), as for H14.
- **Decision:**
    - **Supported:** the interval's lower bound is > 0 and the estimate ≥ 0.223.
    - **Not supported:** the interval's upper bound is < 0.223, i.e. a practically relevant benefit of spread rain is excluded.
    - **Inconclusive:** any other outcome.
- **Also reported, not used in the decision:**
    - the single 5th → 95th contrasts of `wet_28d` and `p_28d_maxshare`;
    - spatial-CV deviance (September–December) of M1-H2 vs M1, with folds won.
- **Reruns:** if M1 changes, the test is rerun on the new M1 with the same rules, and the current result replaces the old one in the text.

## H4: autumn temperature helps in cold regions and hurts in warm ones

### Specification (pre-registered 2026-11-06)

**What had been seen before this was written:**

- M1's 14-day temperature contrasts.
- On the H4 rows, the predictors only, not the response:
    - the anomaly `A` (defined below) has an s.d. of 1.3 K, with 5th / 50th / 95th percentiles of −1.98 / −0.04 / +2.18 K;
    - `clim_tmax` has 10th / 50th / 90th percentiles of 17.52 / 21.32 / 22.60 °C;
    - `A` correlates at 0.16 with `tmax_14d` and at 0.02 with `clim_tmax`.

**Specification:**

- **Rows:** training cell-weeks with effort, weeks starting October–December, with a defined `tmax_octnov` (mean daily Tmax since 1 October, up to the cutoff). 3,306 rows, 187 with a presence.
- **Temperature quantity: the anomaly `A`** = `tmax_octnov` minus the cell's mean `tmax_octnov` for the same ISO week over the training seasons (weather only). An anomaly separates "a warmer autumn than usual here" from "a warm place". `clim_tmax` already carries the latter.
- **Model M1-H4:** M1 plus unpenalised \(\beta_a\cdot A + \beta_b\cdot A\cdot(\texttt{clim\_tmax} - 21.32)\).
- **Slopes:** \(s(c) = 1.3\cdot(\beta_a + \beta_b\cdot(c - 21.32))\) is the effect of a +1 s.d. (1.3 K) warmer autumn in cells with climate \(c\), logit scale, with a 95% interval.
    - Cold cells: \(s_\text{cold}\) at \(c = 17.52\) °C.
    - Warm cells: \(s_\text{warm}\) at \(c = 22.60\) °C.
    - Their difference: \(\Delta = s_\text{warm} - s_\text{cold}\).
- **Practical margin:** 0.223 logit (odds ratio 1.25) per s.d., as for H2 and H14.
- **Decision:**
    - **Supported:** \(s_\text{cold}\)'s lower bound > 0, \(s_\text{warm}\)'s upper bound < 0, and \(\Delta\)'s upper bound < −0.223. That is the sign switch the hypothesis states, with a practically relevant difference.
    - **Not supported:** \(\Delta\)'s lower bound > −0.223. A practically relevant decline of the temperature effect from cold to warm cells is then excluded; this covers an opposite gradient.
    - **Inconclusive:** any other outcome.
- **Descriptive note:** if \(\Delta\)'s upper bound < −0.223 but one end is not clear, it is reported as "gradient without a clear sign switch". This is not a separate verdict.
- **Also reported, not used in the decision:** spatial-CV deviance (October–December) of M1-H4 vs M1 on the same rows, with folds won.
- **Limits `[INF]`:** the 10th–90th range of `clim_tmax` (17.5–22.6 °C) excludes the coldest montane and subalpine cells, where the literature places the positive effect. The cold end is extrapolated thinly.

## H5: the season peaks later at low, coastal sites

### Specification (pre-registered 2026-11-06)

**What had been seen before this was written:**

- **M1's share by month** for the coldest and warmest fifth of cell-weeks by `clim_tmax` ([M1](m1.md#model-implied-phenology-share-of-fungal-observer-days-by-month-data)): the share rises from August–September in the coldest cells, and only from October in the warmest.
    - Over the training rows, `clim_tmax` correlates −0.87 with cell elevation. So the direction along elevation has largely been seen, and **this training-season run is not confirmatory**.
- **Presence cell-weeks by month** of the week's Monday: August 13, September 75, October 107, November 67, December 14, January 3, any other month ≤ 2.
- **The site covariates alone:** across cells, elevation and distance to the coast correlate 0.79. Their relation to the response had not been looked at.

**Site covariates:**

- **\(E\):** mean elevation of the cell, km (`h3r7_elevation.parquet`).
- **\(C\):** distance from the cell's centroid to the coast, in units of 100 km.
    - The coast is taken as the land pixels of the ICGC terrain model (90 m) that are ≤ 5 m high and next to a no-data pixel. The WCS returns the sea as no-data, and the land borders lie higher.
    - This is an approximation `[INF]`. It yields 4,356 pixels from the mouth of the Sénia to Portbou.

**Rows:** training cell-weeks with fungal effort whose Monday falls from 1 August to 31 January of a season. \(t\) is the number of weeks from 1 August of the season to the week's Monday.

**Model:** a binomial GLM of the share (`n_pres_obsdays` of `n_bg_obsdays`), unpenalised, fitted by IRLS:

\[ \operatorname{logit} p = \beta_0 + \beta_1 t + \beta_2 t^2 + \beta_E\cdot E + \beta_C\cdot C + \beta_{EE}\cdot E^2 + \beta_{CC}\cdot C^2 + \beta_{EC}\cdot E\cdot C + \gamma_E\cdot t\cdot E + \gamma_C\cdot t\cdot C \]

- **Peak week:** with \(\beta_2 < 0\) the share is a hump in \(t\), peaking at \(\mu(E, C) = -(\beta_1 + \gamma_E\cdot E + \gamma_C\cdot C) / (2\beta_2)\).
- **Shape assumption `[INF]`:** the width is the same at every site, so the onset moves with the peak. Onset is not tested on its own.

**Primary quantity:** \(\Delta = \mu(\text{low coastal}) - \mu(\text{high inland})\), in weeks.

- **Low coastal:** the 10th percentile of \(E\) and the 10th percentile of \(C\).
- **High inland:** the 90th percentiles of both.
- **Percentiles:** taken over the distinct cells in the rows.
- **Why this contrast `[INF]`:** it runs along the axis where elevation and distance to the coast move together, which is where the data are.

**Interval:** a cluster bootstrap over H3 res-5 blocks (`block` in `h3r7_folds.parquet`): 2,000 resamples, seed 0, percentile 95% interval.

**Decision** (margin: 1 week):

- **Inconclusive** if \(\beta_2 \ge 0\) in the full fit, or in more than 2.5% of the resamples: there is no hump to place a peak on.
- **Not supported** if the upper bound of \(\Delta\) is below 1 week, so a delay of ≥ 1 week at low coastal sites is excluded.
- **Supported**, otherwise, if the lower bound of \(\Delta\) is above 0.
- **Inconclusive** in any other case.

**Also reported (no verdict):**

- \(\gamma_E\) and \(\gamma_C\) as peak shifts per km of elevation and per 100 km from the coast, with bootstrap intervals. They are collinear, so read them with care.
- \(\mu\) at both profiles.
- By elevation tercile of the cells: the weeks of presences (weighted by `n_pres_obsdays`) and of fungal effort (weighted by `n_bg_obsdays`). The effort weeks show whether the fungal season itself shifts.

**Confirmatory run:** the same model and rule, run **once** on the test seasons (weeks starting 1 August – 31 January of seasons 2023–2025) at the final evaluation, refitted on those rows only. With 65 presence cell-weeks in the test seasons, the power is expected to be low `[INF]`.

**Cautions `[INF]`:**

- **The estimand is the share of fungal records (ADR-0015).** \(\Delta\) is the shift of the peak of rovellons' share among fungal records.
    - It equals rovellons' own shift if the other fungi shift with them or have a flat season.
    - A shift of the other fungi alone would also move it.
    - The effort weeks by tercile help tell these apart.
    - *Corrected 2026-11-06, after the run:* the first text said that \(\Delta\) is \(\approx 0\) when all fungi shift alike. That is wrong: a common shift moves the share's hump too. The rule is unaffected.
- **The margin is small on purpose.** Published calendars shift ≈6–7 weeks from montane to meso-Mediterranean ([@morera2024ecoinf](../literature/notes/morera2024ecoinf.md) `[PR-FT]`, Fig. 2, visual reading), but that is absolute timing, and part of it may be shared with other fungi.
- **The year-to-year shift with weather is not tested.** That was the register's original plan, for plot productivity data. With 279 presence cell-weeks, peaks per region and year cannot be estimated.

## H8: the north-facing effect depends on altitude or month

### Specification (pre-registered 2026-11-06)

**Why `[INF]`:**

- On the same Pyrenean plots, one analysis finds no aspect preference for marketed *Lactarius* ([@bonet2004foreco](../literature/notes/bonet2004foreco.md) `[PR-FT]`, §3.3).
- A later analysis of 24 of those plots has a positive \(\cos(\text{aspect})\) term ([@bonet2008annforsci](../literature/notes/bonet2008annforsci.md) `[PR-FT]`, Eq. 11).
- One way both could hold is an effect that changes with site or season. That is what this test looks for.

**What had been seen before this was written:**

- **Coordinate precision of the cleaned records** (all seasons; uncertainty only, no response):
    - presences: 600 records, 420 without a stated uncertainty, 67 with ≤ 100 m;
    - non-lichenised fungi: 40,082 records, 31,625 without a stated uncertainty, 3,386 with ≤ 100 m.
    - So aspect at the record's point cannot be trusted, and the test works at the cell scale.
- **The terrain covariates over the 6,454 cells** (no response):
    - `north_balance` has an s.d. of 0.28. Its correlation is −0.01 with elevation, 0.03 with distance to the coast and −0.04 with mean slope.
    - Its spread is similar in every elevation band (s.d. 0.25–0.32).
- **On the H8 rows** (defined below), covariates and counts only: 4,442 rows, 1,465 cells, 151 blocks, 263 presence cell-weeks.
    - Over the distinct cells, \(N\) has 10th / 50th / 90th percentiles of −0.303 / −0.021 / +0.234.
    - \(E\) has 10th / 90th percentiles of 88 / 1,482 m.
- **H5's results:** how the share moves with elevation, distance to the coast and season week. They do not involve \(N\).
- **The relation of \(N\) or slope to the response had not been looked at.**

**Site covariate \(N\), `north_balance`** in `h3r7_elevation.parquet`:

- **Per sample:** from the ICGC terrain model (90 m), slope and \(\cos(\text{aspect})\), i.e. the north component of the downslope direction, by centred differences. Samples flatter than 5° count as 0.
- **Per cell:** the mean over its samples.
- **Range:** from −1 (all south-facing slopes) to +1 (all north-facing). Flat cells sit at 0 `[INF]`.

**Rows:** training cell-weeks with fungal effort whose Monday falls in September–December. \(t\), \(E\) (km) and \(C\) (100 km) are as in H5.

**Model:** H5's binomial GLM of the share, fitted by IRLS, plus three terms:

\[ \operatorname{logit} p = [\text{H5 terms: } 1, t, t^2, E, C, E^2, C^2, E\cdot C, t\cdot E, t\cdot C] + \beta_N\cdot N + \beta_{NE}\cdot N\cdot E + \beta_{Nt}\cdot N\cdot t \]

- **North contrast** \(\nu(E, t) = \Delta N\cdot(\beta_N + \beta_{NE}\cdot E + \beta_{Nt}\cdot t)\), with \(\Delta N = N_{90} - N_{10}\): the logit change from a cell at the 10th to one at the 90th percentile of \(N\), at elevation \(E\) and week \(t\).
- **H8a, altitude:** \(D_E = \nu(E_{90}, t) - \nu(E_{10}, t) = \Delta N\cdot\beta_{NE}\cdot(E_{90} - E_{10})\). It is the same for every \(t\).
- **H8b, season:** \(D_t = \nu(E, t_\text{late}) - \nu(E, t_\text{early}) = \Delta N\cdot\beta_{Nt}\cdot(t_\text{late} - t_\text{early})\).
    - \(t_\text{early} = 45/7\) (Monday ≈ 15 September); \(t_\text{late} = 106/7\) (≈ 15 November).
    - Together they span the bulk of the presences (September 75, October 107, November 67).
- **Percentiles** of \(N\) and \(E\) are taken over the distinct cells in the rows, as in H5.

**Interval:** a cluster bootstrap over H3 res-5 blocks: 2,000 resamples, seed 0, percentile 95% interval.

- **Why a bootstrap:** \(N\) does not vary within a cell. Model-based intervals would treat each observer-day as independent and be too narrow.
- **Convergence:** if more than 2.5% of the resamples fail to converge, both parts are inconclusive.

**Decision** for each of H8a and H8b (margin: 0.223 logit, odds ratio 1.25, as for H2, H4 and H14):

- **Not supported:** the 95% interval of \(D\) lies within (−0.223, +0.223). A practically relevant dependence is excluded in both directions.
- **Supported:** otherwise, if the interval excludes 0.
- **Inconclusive:** in any other case.

**Overall H8:**

- **Supported** if H8a or H8b is supported.
- **Not supported** if both are not supported.
- **Inconclusive** otherwise.
- With two parts, the chance of at least one false "supported" when nothing depends on altitude or season is about 10% `[INF]`.

**Expected direction `[INF]`, not used in the rule:** if north-facing slopes help by keeping the soil moist, they should help more at low, warm sites and early in the season, so \(D_E < 0\) and \(D_t < 0\). A positive \(D\) is reported as such.

**Also reported (no verdict):**

- \(\nu\) at the four corners (\(E_{10}\) or \(E_{90}\) × \(t_\text{early}\) or \(t_\text{late}\)) and at the middle (median \(E\), \(t = 75.5/7\), ≈ 15 October), with bootstrap intervals. The middle one answers whether there is any north-facing effect on average.
- **Sensitivity on the M1 base:** M1 plus unpenalised linear \(E\), \(N\), \(N\cdot E\) and \(N\cdot t\).
    - Reported: \(D_E\) and \(D_t\) with model-based intervals, flagged as too narrow.
    - Also reported: spatial-CV deviance (September–December) against M1, with folds won.
- No test-season run is planned. Nothing about \(N\) and the response had been seen, so this training run is the test itself.

**Cautions `[INF]`:**

- **Scale.** The literature measures aspect on 100 m² plots; \(N\) is a 5 km² mean, and recorders visit particular slopes within a cell. The effect is diluted towards 0, which biases the test towards "inconclusive" or "not supported".
- **Estimand (ADR-0015).** The share compares rovellons with other recorded fungi. A north-facing advantage shared by all fungi does not show in the share.
- **Range.** The published plots lie at 846–1,528 m in Scots pine ([@bonet2008annforsci](../literature/notes/bonet2008annforsci.md) `[PR-FT]`, Table I). Our rows reach down to the coast, where *L. sanguifluus* and Aleppo pine are commoner.

## H6: previous-year forest NDVI adds predictive skill

### Specification (pre-registered 2026-11-08)

**Why `[INF]`:**

- **For:** in Soria, previous-year NDVI is kept next to rain in the best *L. deliciosus* model ([@olano2020agrformet](../literature/notes/olano2020agrformet.md) `[PR-FT]`). Previous-year summer GNDVI and winter NDVI rank among the top predictors ([@martinezrodrigo2024sustain](../literature/notes/martinezrodrigo2024sustain.md) `[PR-FT]`).
- **Against:** other long series show no carry-over from one year to the next ([@agreda2015gcb](../literature/notes/agreda2015gcb.md) `[PR-FT]`, p. 3505; more in [conflicts](../research/conflicts.md)).
- **Inputs:** the source and the forest mask are set by [ADR-0018](../adr/0018-h6-previous-year-ndvi.md). The second CV comes from the [ADR-0008 amendment](../adr/0008-validation-protocol.md#amendment-2026-11-07-leave-season-out-cv-for-year-level-covariates).

**What had been seen before this was written** `[DATA]`, from `h3r7_ndvi_month.parquet` and the training rows (2026-11-08). Only predictors and counts were examined; \(A\) was never set against the response, in any table or plot.

- **NDVI table:**
    - 4,352 study cells hold forest pixels, and 3,596 of them have ≥ 10.
    - Forest pixels per cell: median 37; 10th–90th percentile 6–95.
    - 99.7% of April–October months of these cells hold a kept observation.
- **\(A\):**
    - Defined for every cell-year with ≥ 10 forest pixels. The 5-of-7-month rule removes none: 95,453 of 97,092 have all 7 months.
    - Over the 79,112 cell-seasons 2001–2022: s.d. 0.026 NDVI; 5th–95th percentile −0.042 to +0.042.
    - The s.d. of season means (0.020) is close to the within-season s.d. (0.017), so much of \(A\) is a year signal shared across cells.
- **Pearson \(r\) of \(A\) with M1's predictors** on the H6 rows: all \(\vert r\vert \le 0.05\). These cover `wet_28d`, `p_season`, `tmax_14d`, `tmin_14d`, `clim_tmax`, `p_28d` and `oct_p`. With `p_season` and `clim_tmax` at the cell-season level, \(r\) is −0.07 and +0.07.
- **Rows and losses** (training cell-weeks with effort, seasons 2001–2022):

    | | Cell-weeks | Cells | Presence cell-weeks | Of them Sep–Dec: cell-weeks / presences |
    |---|---|---|---|---|
    | All | 7,891 | 2,064 | 265 | 4,327 / 243 |
    | H6 rows (cells with ≥ 10 forest pixels) | 4,916 | 1,262 | 221 | 2,773 / 202 |

    The forest rule removes 38% of cell-weeks and 17% of presences. The month rule removes none.
- **Presences per season, September–December:**
    - Median 7.5 per season, maximum 28 (2018).
    - Seasons 2002 and 2004 have none, and five seasons have ≤ 2.
    - A season without presences still has a deviance: the model that predicts the lower share wins it. The win count of the season CV is therefore noisy. The rule was left unchanged.

**Covariate \(A\)** of season \(S\), from `h3r7_ndvi_month.parquet`:

- **Cells:** only cells with ≥ 10 forest pixels (≈ 62 ha of CLC 312/313) are used.
- **Months:** April–October of calendar year \(S - 1\).
    - These are the pines' growing months and are mostly free of snow, so winter snow cover does not enter `[INF]`.
    - The months used in the Soria papers could not be checked: neither full text is in the local corpus. Olano's "NDVI increment" is not reproduced.
- **Monthly anomaly:** the month's forest NDVI minus the cell's mean for that calendar month over 2000–2021, the previous years of the training seasons.
    - The climatology uses NDVI only, never the response.
    - A month with no kept observation is skipped.
- **\(A\):** the mean of the cell's monthly anomalies. It is defined when at least 5 of the 7 months have data.
- **Why an anomaly `[INF]`:** H6 is a claim about years, a greener year before a better one. The cell's NDVI level mostly measures forest density, which is a habitat contrast that H6 does not state.

**Rows:** training cell-weeks with fungal effort, seasons 2001–2022, with \(A\) defined. Both models are fitted on all the weeks of these rows and scored on weeks starting September–December.

**Model M1-H6:** M1 with its tuned penalties, plus an unpenalised linear term \(\beta_A\cdot A\). M1 is refitted on the same rows for the comparison.

**Scores:**

- Out-of-fold binomial deviance per observer-day, pooled over weeks starting September–December.
- \(R = 1 - D(\text{M1-H6}) / D(\text{M1})\): the relative reduction in deviance.
- Two CVs:
    - **spatial:** the 10 spatial folds of ADR-0015;
    - **season:** each training season 2001–2022 left out in turn (22 refits).

**Verdict for each CV** (margin: \(R \ge 0.5\%\), as in H10b):

- **Beats:** \(R \ge 0.5\%\), and M1-H6 has the lower deviance in ≥ 8 of 10 folds (spatial) or ≥ 15 of 22 seasons (season CV).
    - A fair coin reaches 8 of 10 with probability 0.055 and 15 of 22 with 0.067, so the two thresholds are about as strict.
- **Ties:** \(R < 0.5\%\) and M1-H6 wins at most half: ≤ 5 of 10 folds, or ≤ 11 of 22 seasons.
- **Unclear:** any other outcome.

**Decision for H6:**

- **Supported:** M1-H6 beats M1 under both CVs.
- **Not supported:** M1-H6 ties under the season CV, whatever the spatial CV says.
    - Spatial CV keeps every season in training. There, \(A\) can take credit for year-to-year differences M1 misses, which says nothing about a new season (ADR-0008 amendment).
- **Inconclusive:** any other outcome.

**Expected direction `[INF]`, not used in the rule:** \(\beta_A > 0\), a greener previous year before more rovellons. A negative \(\beta_A\) is reported as such.

**Also reported (no verdict):**

- \(\beta_A\) and the logit contrast of +1 s.d. of \(A\), with a model-based interval flagged as too narrow.
- The deviance of each fold and each season.
- No test-season run is planned. Nothing about \(A\) and the response had been seen, so this training run is the test itself.

**Cautions `[INF]`:**

- **Estimand (ADR-0015).** A carry-over shared by all fungi does not show in the share. It shows only if rovellons respond more than other fungi.
- **Scale.** \(A\) is an average over the forest pixels of ≈ 5 km², while the Soria plots are 150 m². Dilution pushes the test towards "not supported".
- **Mask.** CORINE 2018 is static: stands burnt or felled during 2000–2022 count as forest throughout. At 250 m, edge pixels mix forest with other cover.

## H7: rovellons favour more open stands than fungi as a whole

### Specification (pre-registered 2026-11-08)

**Why `[INF]`:**

- **On the same Pyrenean plots,** the *Lactarius* yield model peaks at a basal area of ≈9.6 m²/ha, the total-mushroom model at ≈19.4 m²/ha ([@bonet2008annforsci](../literature/notes/bonet2008annforsci.md) `[PR-FT]`, Eq. 11; optima from the coefficients). Other optima for broader groups lie at ≈15–22 m²/ha ([site and stand](../research/site-stand.md)).
- **Our response is a share** of fungal records (ADR-0015). If rovellons peak at lower basal area than fungi as a whole, the share falls as basal area rises. That is the form the owner chose for H7 (2026-11-08, [ADR-0019](../adr/0019-h7-basal-area.md)).
- **Size of the prediction.** Subtracting Bonet's total model from the *Lactarius* one gives \(-1.467 \ln G + 0.022\, G\). That falls with \(G\) up to ≈67 m²/ha. Between the 10th and 90th percentiles of our cells (below), it amounts to a log-ratio of yields of about −0.65. A log-ratio of yields is only a rough scale for the logit of a small share.

**What had been seen before this was written** `[DATA]`, from `h3r7_basal_area.parquet`, the elevation table and the H7 rows (2026-11-08). Only covariates and counts were examined; \(G\) was never set against the response.

- **Cell basal area:**
    - 4,510 study cells hold CORINE 312/313 pixels, and 2,990 of them have ≥ 1,550 pixels with a value.
    - The cell mean and median correlate at \(r = 0.994\).
- **On the H7 rows** (defined below): 2,315 cell-weeks, 786 cells, 119 blocks, 186 presence cell-weeks.
    - The forest rule removes 48% of the September–December cell-weeks with effort (from 4,442) and 29% of their presences (from 263).
    - Seasons 2012–2022 alone: 1,640 cell-weeks, 667 cells, 115 blocks, 132 presences.
- **\(G\) over the 786 distinct cells:**
    - 10th / 25th / 50th / 75th / 90th percentiles: 16.1 / 19.0 / 22.5 / 27.0 / 31.6 m²/ha; s.d. 6.3.
    - No cell averages 10 m²/ha: a 5 km² mean mixes open and dense stands.
- **\(G\) follows site.** Its correlation over these cells is +0.61 with elevation, +0.58 with distance to the coast, −0.69 with the cell's summer Tmax (`clim_tmax`) and +0.15 with `north_balance`.
- **\(\ln G\) and \(G\)** correlate at \(r = 0.98\) in this range. Their separate coefficients will be unstable; \(D\), a combination of both, is what the rule uses.
- **Results already known:** H5's results (how the share moves with elevation, distance to the coast and season week) and H8's. Neither involves \(G\).

**Covariate \(G\):** the cell's `g_mean` in `h3r7_basal_area.parquet`.

- **Source and pixels** ([ADR-0019](../adr/0019-h7-basal-area.md)): ICGC–CREAF basal area 2016–2017, mean over the 20 m pixels inside CORINE 312/313 that hold a value.
- **Cells:** only cells with ≥ 1,550 such pixels (≈ 62 ha, the forest area H6 required) `[INF]`.

**Rows:** H5's training cell-weeks with fungal effort, weeks starting September–December, in cells with \(G\) defined. \(t\), \(E\) (km) and \(C\) (100 km) are as in H5.

**Model:** H5's binomial GLM of the share, fitted by IRLS, plus two terms in the form of the literature:

\[ \operatorname{logit} p = [\text{H5 terms: } 1, t, t^2, E, C, E^2, C^2, E\cdot C, t\cdot E, t\cdot C] + b_1\cdot\ln G + b_2\cdot G \]

- **Contrast** \(D = \operatorname{logit} p(G_{90}) - \operatorname{logit} p(G_{10}) = b_1\cdot\ln(G_{90}/G_{10}) + b_2\cdot(G_{90} - G_{10})\). \(G_{10}\) and \(G_{90}\) are the 10th and 90th percentiles of \(G\) over the distinct cells in the rows.
- \(D\) is the same at every week and site, because \(G\) has no interactions.
- **Conditioning on site:** the H5 terms in \(E\) and \(C\) carry elevation and distance to the coast, so \(D\) compares cells at the same \(E\) and \(C\).

**Interval:** a cluster bootstrap over H3 res-5 blocks: 2,000 resamples, seed 0, percentile 95% interval. If more than 2.5% of the resamples fail to converge, the decision is inconclusive.

**Decision** (margin: 0.223 logit, odds ratio 1.25, as for H2, H4, H8 and H14):

- **Not supported:** the 95% interval of \(D\) lies within (−0.223, +0.223), so a relevant change is excluded in both directions. Also not supported if the interval lies entirely above 0, the opposite direction.
- **Supported:** otherwise, if the interval lies entirely below 0.
- **Inconclusive:** in any other case.

**Also reported (no verdict):**

- The logit change from the median cell to each of \(G\) at the 10th, 25th, 75th and 90th percentiles, with bootstrap intervals: the shape of the response.
- **Seasons 2012–2022:** the same model and bootstrap on seasons closer to the 2016–2017 map, with the decision the rule would give.
- **Sensitivity on the M1 base:** M1 plus unpenalised \(\ln G\) and \(G\). \(D\) comes with a model-based interval, flagged as too narrow. Spatial-CV deviance (September–December) is compared with M1's, with folds won.
- No test-season run is planned. Nothing about \(G\) and the response had been seen, so this training run is the test itself.

**Cautions `[INF]`:**

- **Scale.** The literature's optima are for 100–150 m² plots; \(G\) is a cell mean, and recorders visit particular stands within a cell. Dilution pushes \(D\) towards 0, which biases the test towards "inconclusive" or "not supported".
- **Confounding with site.** \(G\) is closely tied to elevation, distance to the coast and heat. The H5 terms condition on the first two, but not on everything that goes with them. The interval will be wide.
- **Estimand (ADR-0015).** The share compares rovellons with recorded fungi, not with "marketed" species. The comparison group is closest to Bonet's total group.
- **Time.** The map shows 2016–2017; stands burnt, thinned or grown since 1996 are not tracked.
- **Map error.** The product's 95% intervals per class reach ±15–33% (specification v1.1, Annex C) `[INST]`. Cell means average much of the pixel error, but not any bias of the models.

## H9: rovellons are rarer over siliceous than over carbonate rock

### Specification (pre-registered 2026-11-08)

**Why `[INF]`:**

- **The monograph** places every species of the complex under pine on neutral to calcareous soils, except *L. quieticolor* on acid soils ([@nuytinck2005mycotaxon](../literature/notes/nuytinck2005mycotaxon.md) `[PR-FT]`, qualitative; [taxonomy and hosts](../research/taxonomy-hosts.md)).
- **H9 as registered** names clearly acid soils (\(\text{pH} < 5\)). SoilGrids has no forest pixel of our cells below pH 5.5, so that threshold cannot be tested ([ADR-0020](../adr/0020-h9-lithology.md)).
- **The owner chose lithology** (2026-11-08): the share of rovellons should be lower where the pine forest lies over clearly siliceous rock than over carbonate rock.
- **Against:** at Poblet, *L. vinosus* dominates on siliceous soil at pH 6.1–6.6 ([@castano2017soilbiol](../literature/notes/castano2017soilbiol.md) `[PR-FT]`).

**What had been seen before this was written** `[DATA]`, from `h3r7_lithology.parquet`, the SoilGrids check, the elevation and basal-area tables, and the H9 rows (2026-11-08). Only covariates and counts were examined. \(S\) and \(K\) were never set against the response.

- **SoilGrids pH** over the H6 forest pixels (0–5 cm mean): 1st / 50th / 90th percentiles 5.8 / 6.9 / 7.5.
- **Lithology of the forest:** of all CORINE 312/313 pixels in study cells, 20% lie over siliceous, 17% over carbonate and 63% over mixed groups.
    - 3,226 of the 4,510 cells have ≥ 1,550 forest pixels.
- **On the H9 rows** (defined below): 2,512 cell-weeks, 842 cells, 123 blocks, 207 presence cell-weeks.
- **\(S\), over the 842 distinct cells:**
    - 438 cells have \(S = 0\), 247 have \(S \ge 0.5\) (in 59 blocks, 923 cell-weeks) and 117 have \(S \ge 0.9\).
    - 75th / 90th percentiles: 0.65 / 0.94.
- **\(K\), over the same cells:**
    - 490 cells have \(K = 0\), 137 have \(K \ge 0.5\) (in 43 blocks, 299 cell-weeks) and 37 have \(K \ge 0.9\).
    - 75th / 90th percentiles: 0.34 / 0.74.
- **Correlations over the cells:**
    - \(S\): −0.04 with elevation, −0.08 with distance to the coast, −0.04 with `clim_tmax` and +0.23 with cell basal area.
    - \(K\): +0.05, −0.09, +0.09 and −0.17 with the same.
    - \(S\) with \(K\): −0.40.
- **Results already known:** H5, H7 and H8. None involves lithology. H7 involves basal area, which correlates weakly with \(S\).

**Covariates**, from `h3r7_lithology.parquet` ([ADR-0020](../adr/0020-h9-lithology.md)):

- **\(S\)** = `frac_siliceous`: the fraction of the cell's CORINE 312/313 pixels (20 m) over groups whose chemistry is only Q or Si.
- **\(K\)** = `frac_carbonate`: the same, over groups whose dominant chemistry is Ca or Do.
- **Reference:** mixed and other groups.
- **Cells:** only cells with ≥ 1,550 forest pixels (≈ 62 ha, as in H6 and H7).

**Rows:** H5's training cell-weeks with fungal effort, weeks starting September–December, in cells with \(S\) and \(K\) defined. \(t\), \(E\) (km) and \(C\) (100 km) are as in H5.

**Model:** H5's binomial GLM of the share, fitted by IRLS, plus two terms:

\[ \operatorname{logit} p = [\text{H5 terms: } 1, t, t^2, E, C, E^2, C^2, E\cdot C, t\cdot E, t\cdot C] + b_S\cdot S + b_K\cdot K \]

- **Contrast** \(D = b_S - b_K\): the logit difference between a cell whose forest lies wholly over siliceous rock and one wholly over carbonate rock, at the same week, elevation and distance to the coast.

**Interval:** a cluster bootstrap over H3 res-5 blocks: 2,000 resamples, seed 0, percentile 95% interval. If more than 2.5% of the resamples fail to converge, the decision is inconclusive.

**Decision** (margin: 0.223 logit, odds ratio 1.25, as for H2, H4, H7, H8 and H14):

- **Not supported:** the 95% interval of \(D\) lies within (−0.223, +0.223). Also not supported if the interval lies entirely above 0, the opposite direction.
- **Supported:** otherwise, if the interval lies entirely below 0.
- **Inconclusive:** in any other case.

**Also reported (no verdict):**

- \(b_S\) and \(b_K\), each against the mixed groups, with bootstrap intervals.
- **Sensitivity on the M1 base:** M1 plus unpenalised \(S\) and \(K\).
    - Reported: \(D\) with a model-based interval, flagged as too narrow.
    - Also reported: the spatial-CV deviance (September–December) against M1, with folds won.
- **After the run only, for reading:** presence and effort counts by dominant class of the cell.
- No test-season run is planned. Nothing about lithology and the response had been seen, so this training run is the test itself.

**Cautions `[INF]`:**

- **Lithology is not pH.** Siliceous rock can carry soils of pH 6 or more (Poblet). The test asks whether the complex avoids siliceous substrates, a weaker claim than H9's \(\text{pH} < 5\).
- **Scale.** The map is at 1:250,000 and the cells are 5 km². Local outcrops, colluvium and soil depth are averaged out, which dilutes \(D\) towards 0.
- **Estimand (ADR-0015).** The share compares rovellons with other recorded fungi. If fungi as a whole also prefer one substrate, only the difference shows.
- **Species mix.** *L. vinosus* and *L. quieticolor* may tolerate siliceous soils. A complex-level test cannot separate species.

## H11: a dry-wind week lowers the next week's share; moon phase has no effect

### Specification (pre-registered 2026-11-09)

**Why `[INF]`:**

- **Dry wind:** a severe dry-wind event makes fruit bodies disappear within days, and fruiting resumes only after more rain ([@martinezdearagon2007foreco](../literature/notes/martinezdearagon2007foreco.md) `[PR-FT]`, Discussion). That is a qualitative observation, never tested.
- **Moon:** a widespread popular belief links fruiting to the moon `[ANEC]`. No mechanism is known, so H11 states no effect.
- **Owner's choices (2026-11-09):**
    - The training-season test uses a continuous dry-wind index.
    - The binary episode, already partly seen (below), is tested only on the test seasons.
    - The moon enters as a test of no effect.

**What had been seen before this was written** `[DATA]`, all on the training cell-weeks with effort, weeks starting September–December:

- **A mistake, disclosed:** an exploratory table of the binary episode (defined below) included the presence count among the episode rows.
    - 153 cell-weeks followed an episode, with 3 presence cell-weeks among them (2.0%), against 263 of 4,442 overall (5.9%).
    - This is why the binary episode is not tested on the training seasons.
    - Nothing about the dry-wind index or the moon was set against the response.
- **Daily inputs** over all land points and days: daily max VPD has 1st / 50th / 99th percentiles 0.09 / 0.88 / 4.31 kPa. Daily mean wind has 0.57 / 1.69 / 6.63 m/s.
- **On the H11 rows** (4,442 cell-weeks, 1,465 cells, 387 weeks, 263 presence cell-weeks):
    - `dwi_7d` has 10th / 25th / 50th / 75th / 90th percentiles of 1.08 / 1.45 / 2.16 / 3.42 / 5.19.
    - 3.4% of the rows follow a binary episode.
- **Correlations of `dwi_7d`** with M1's inputs:
    - +0.48 with `tmax_14d` and +0.49 with `tmin_14d`;
    - +0.45 with `clim_tmax`;
    - −0.29 with `wet_28d`, −0.18 with `p_28d`, −0.36 with `p_season` and −0.15 with `oct_p`.
- **The moon terms** correlate with every M1 input and with `dwi_7d` at \(\vert r\vert \le 0.05\).

**Dry-wind index `dwi_7d`** (`era5_dryness_week.parquet`, from ERA5-Land hourly data, [ADR-0013](../adr/0013-weather-base-source.md)):

- **Per day:** the maximum hourly vapour-pressure deficit (Tetens, kPa) times the mean hourly 10 m wind speed (m/s).
- **Per cell-week:** the maximum over the 7 days ending on the cutoff (the Sunday before the week), at the cell's grid point. Like every weather feature, nothing from the response week enters.
- **Why a product `[INF]`:** drying needs both a dry atmosphere and wind. The product is large only when both are.

**Moon:** \(\theta\), the mean lunar phase angle at Thursday 12:00 UTC of the response week: 0 at new moon, \(\pi\) at full moon.

- It comes from the mean synodic month (29.530588861 days) and the mean new moon of 2000-01-06 (Meeus) `[INF]`. That is within about a day of the true phase, which is enough at weekly resolution.
- It is checked against the new moon of 2024-10-02 and the full moon of 2024-10-17.

**Rows:** training cell-weeks with fungal effort, weeks starting September–December (4,442).

**Model M1-H11:** M1 with its tuned penalties, refitted on these rows, plus three unpenalised linear terms:

\[ \operatorname{logit} p = [\text{M1}] + b_D\cdot\texttt{dwi\_7d} + b_C\cdot\cos\theta + b_S\cdot\sin\theta \]

- **H11a:** \(D_a = b_D\cdot(\text{DWI}_{90} - \text{DWI}_{10}) = b_D\cdot(5.19 - 1.08)\). It is the logit change from a calm week before to a dry, windy one, at equal rain and temperature.
- **H11b:** \(D_b = \operatorname{logit} p(\text{full moon}) - \operatorname{logit} p(\text{new moon}) = -2\cdot b_C\).

**Intervals:** a cluster bootstrap over weeks, because all cells of a week share its weather.

- 2,000 resamples, seed 0, with M1's penalties fixed; percentile 95% intervals.
- Model-based intervals are reported too and flagged as too narrow.

**Decisions** (margin 0.223 logit, odds ratio 1.25, as for the other tests):

- **H11a,** which predicts \(D_a < 0\):
    - **not supported** if the interval lies within (−0.223, +0.223), or entirely above 0;
    - **supported** otherwise, if the interval lies entirely below 0;
    - **inconclusive** in any other case.
- **H11b,** which states no effect:
    - **supported** if the interval of \(D_b\) lies within (−0.223, +0.223);
    - **not supported** if it excludes 0 and is not within the margin;
    - **inconclusive** in any other case.
- **Overall H11:** each part is reported on its own. They are separate claims.

**Also reported (no verdict):**

- \(2\cdot b_S\), the first-quarter vs last-quarter contrast, with its interval.
- Spatial-CV deviance (September–December) of M1-H11 against M1, with folds won.
- No test-season run of the index is planned: nothing about it and the response had been seen. The binary episode has its own test-season run (next section).

**Cautions `[INF]`:**

- **Scale.** A 9 km ERA5-Land point stands for each cell. Local wind exposure and canopy shelter are lost, which dilutes \(D_a\).
- **Collinearity with heat.** The index rises with temperature, which M1 already holds. \(D_a\) is the effect of dryness and wind beyond M1's 14-day temperatures.
- **Recording, not fruiting.** A drop in the share could also come from fewer rovellon recorders after a windy week. The share compares rovellons with other fungi, which wind may also affect.

## H11 binary episode: confirmatory test on the frozen test seasons

### Specification (pre-registered 2026-11-09)

Run **once**, at the final evaluation, on the test seasons (weeks whose Monday falls 2023-08-01 … 2026-07-31), like H5's and H14's confirmatory runs. Written before any test-season row was looked at. On the training seasons, this episode had already been seen against the response (H11 above).

- **Episode** (`ep90_7d`): one or more of the 7 days before the week had both daily max VPD and daily mean wind at or above the grid point's 90th percentiles. The percentiles are taken over September–December days of the training seasons.
- **Rows:** test-season cell-weeks with fungal effort, weeks starting September–December.
- **Frozen reference model:** M1 fitted on the training seasons only. Its linear predictor enters each test row as a fixed offset.
- **Primary quantity:** \(\beta\) in \(\operatorname{logit} p = \text{offset} + \beta\cdot\texttt{ep90\_7d}\), by binomial maximum likelihood on the test rows, with a Wald 95% interval.
- **Preconditions,** checked before \(\beta\) is looked at:
    - at least 20 test rows after an episode;
    - at least 20 presence cell-weeks among the test rows.
    - If either fails, the outcome is `inconclusive (not testable)`.
- **Decision** (margin 0.223):
    - **Supported:** the interval lies entirely below 0 and \(\hat{\beta} \le -0.223\).
    - **Not supported:** the interval's lower bound is > −0.223, so a relevant drop is excluded.
    - **Inconclusive:** any other outcome.
- **Expected precision `[INF]`:** episodes follow ≈3% of cell-weeks, and the test seasons hold 65 presence cell-weeks in all months. "Not testable" or "inconclusive" is the likely outcome.
- **Implementation:** written and checked against this text before the test seasons are loaded, behind the same final-evaluation flag as H14.

## H12: a hot, dry summer soil lowers the following autumn's share

### Specification (pre-registered 2026-11-09)

**Why `[INF]`:**

- **At Poblet,** the soil mycelium of *L. vinosus* fell when the soil was both above 20 °C and below 0.10 m³/m³ ([@castano2017soilbiol](../literature/notes/castano2017soilbiol.md) `[PR-FT]`).
    - That comes from one year at one site, with probes at 10 cm.
    - The study measured mycelium, not fruiting.
    - H12 asks whether summers with more such days are followed by fewer rovellons.
- **The literal thresholds do not transfer to ERA5-Land** `[DATA]`.
    - Over June–September 2003–2022 at the 380 grid points of our cells, layer-1 moisture (0–7 cm) fell below 0.10 on 3% of days, at only 54 points.
    - Its minimum depends on the soil texture the model assigns to each point.
    - The soil was above 20 °C on most summer days, with a median of 22 °C even at 00 UTC.
- **Owner's choice (2026-11-09):** a relative threshold. A day counts when the soil is drier than usual for that point in summer and warmer than 20 °C.
- **Source:** ERA5-Land layer 1, as [ADR-0013](../adr/0013-weather-base-source.md) foresaw for H12. The daily means come from hourly data.

**What had been seen before this was written** `[DATA]`. Only covariates and counts were examined; stress days were never set against the response.

- **The literal-threshold check** above.
- **Stress days per point and summer** (training seasons):
    - 10th / 25th / 50th / 75th / 90th percentiles 0 / 0 / 6 / 13 / 19; mean 7.9.
    - 30% of point-summers have none.
    - Season means range from 0.3 to 21.5 days.
- **On the H12 rows** (defined below): 4,442 cell-weeks, 1,465 cells, 26 seasons (1997–2022), 263 presence cell-weeks.
    - Stress days: 10th / 50th / 90th percentiles 0 / 5 / 22; 35% of rows are 0.
    - Between and within seasons, the s.d. of stress days is 7.4 and 6.4 (cell-seasons).
- **Correlations with M1's inputs** on the rows: −0.11 with `wet_28d`, +0.15 with `clim_tmax`, and \(\vert r\vert \le 0.07\) with `p_28d`, `p_season`, `tmax_14d`, `tmin_14d` and `oct_p`.

**Covariate `stress_days`** (`era5_soil_stress.parquet`):

- **Daily inputs:** daily means over UTC days of hourly `stl1` and `swvl1` (ERA5-Land layer 1, 0–7 cm), at the cell's grid point.
- **Stress day:** a 1 June – 31 August day with `swvl1` below the point's 10th percentile of June–August days of the training seasons, and `stl1` above 20 °C.
- **Per cell-season \(S\):** the stress days of June–August of calendar year \(S\). That summer ends before the first scored week (September), so nothing from the response weeks enters.

**Rows:** training cell-weeks with fungal effort, weeks starting September–December, with `stress_days` defined (4,442).

**Model M1-H12:** M1 with its tuned penalties, refitted on these rows, plus an unpenalised \(b_D\cdot\texttt{stress\_days}\).

- **Contrast** \(D = b_D\cdot(\text{SD}_{90} - \text{SD}_{10}) = b_D\cdot(22 - 0)\): the logit change from a summer without stress days to one with 22, at equal autumn rain and temperature.

**Interval:** a cluster bootstrap over seasons, because all cells of a season share its summer.

- 2,000 resamples, seed 0, with M1's penalties fixed; percentile 95% interval.
- The model-based interval is reported too, flagged as too narrow.

**Decision** (margin 0.223 logit; H12 predicts \(D < 0\)):

- **Not supported:** the interval lies within (−0.223, +0.223), or entirely above 0.
- **Supported:** otherwise, if the interval lies entirely below 0.
- **Inconclusive:** any other case.

**Also reported (no verdict):** spatial-CV deviance (September–December) of M1-H12 against M1, with folds won. No test-season run is planned: nothing about the stress days and the response had been seen.

**Cautions `[INF]`:**

- **Mycelium is not fruiting.** Castaño's finding is about mycelium biomass in summer. A summer loss could be made up by autumn rain, which M1 already holds.
- **Model soil.** ERA5-Land's soil is a 9 km model column with an assigned texture, not a forest soil under a canopy.
- **Few clusters.** 26 seasons carry the interval, which will be wide.
- **Species.** The thresholds come from *L. vinosus* on siliceous soil. The rest of the complex may respond differently.

## H10: station rain beats reanalysis rain

### Specification (pre-registered 2026-11-06)

The arms are set by [ADR-0017](../adr/0017-h10-station-rain.md):

| Arm | Rain |
|---|---|
| A | ERA5-Land |
| B | Own interpolation of XEMA (Daymet method as documented by `meteoland`) |
| B′ | B with XEMA + AEMET, sensitivity only |
| C | ERA5-Land + interpolated XEMA residuals |
| D | ROCIO_IBEB v2 |

**What had been seen before this was written:**

- ROCIO's grid, completeness and annual means.
- The day-boundary correlations of all series with ERA5-Land.
- Station altitudes against the terrain model.
- Nothing about any arm and the response.

**Period:** training cell-weeks whose 35-day weather windows end by 31 December 2022, the last ROCIO day. That is seasons ≤ 2021 plus the weeks of season 2022 up to the end of December 2022. The test seasons are not touched.

#### H10a: rain accuracy at held-out XEMA stations (supporting evidence, no verdict)

- **Held-out stations:** each XEMA station with ≥ 1,000 valid days is left out in turn. Arms B, B′ and C are rebuilt without it; A and D use no XEMA data and need no refit.
- **Daily errors:** MAE (mm), bias, and wet-day agreement (≥ 1 mm) of daily rain for the 00–24 UTC arms A, B and C. B′ and D mix or use 07–07 UTC days, so they are not scored daily.
- **Weekly errors:** MAE of 7-day totals over the table's response weeks, for all arms. A 7-hour day shift is small against a week `[INF]`.
- **Reported by period:** 1997–2004, 2005–2013 and 2014–2022, because the XEMA network doubles over the period.

#### H10b: model skill (the verdict)

- **Model:** for each arm, M1 with all its rain inputs computed from that arm's daily rain per cell: `p_28d` and \(\sqrt{\texttt{p\_28d}}\), `wet_28d`, `p_season`, and the October terms. A takes ERA5-Land through the cell → point map; B, B′ and C are per cell; D takes the nearest ROCIO grid point (≈5 km). Temperature and the other terms are unchanged. The penalties are M1's tuned pair.
- **Score:** spatial-CV deviance per observer-day, weeks starting September–December, 10 folds, on the common rows.
- **Comparison rule:** arm X **beats** A if X has the lower fold deviance in ≥ 8 of 10 folds **and** its pooled deviance is ≥ 0.5% below A's. A **beats or ties** X if X's pooled deviance is not ≥ 0.5% below A's **and** X wins ≤ 5 of 10 folds.
- **Decision for H10** (station arms: B, C, D; B′ is sensitivity only):
    - **Supported:** at least one station arm beats A.
    - **Not supported:** A beats or ties every station arm.
    - **Inconclusive:** any other outcome.
- **Also reported:** each arm's 28-day rain contrast in M1 and the B′ result. If B′ beats A while B does not, that is reported as "the extra AEMET stations matter", not as a verdict.
- **Cautions `[INF]`:**
    - The estimand is the share of fungal records (ADR-0015). Better rain can still leave the share unchanged if all fungi respond to it alike.
    - Arm B's interpolation parameters are calibrated by leave-one-out on XEMA. That is chosen before H10b and fixed for it.

## H14 confirmatory test on the frozen test seasons

### Specification (pre-registered 2026-11-05)

The training-season test of H14 is `inconclusive` (owner, 2026-11-05) and those data have now been seen. This test is the confirmatory one: it is run **once**, at the final evaluation, on the test seasons of ADR-0015 (weeks whose Monday falls 2023-08-01 … 2026-07-31). The rules below correct the defects found in the training run ([lessons](#lessons-for-later-pre-registrations-inf)). They were written before any test-season row was looked at; only the per-season presence totals were seen earlier (ADR-0015).

- **Rows:** test-season cell-weeks with fungal effort, weeks starting October–December. September has closed, so `p_sep` is the full September total.
- **Frozen reference model:** M1 as defined in ADR-0016 (its terms and the amended two-penalty tuning), fitted on the training seasons only. Its linear predictor for each test row enters as a fixed offset. Nothing is refitted on test data except \(\beta\).
- **Primary quantity:** \(\beta\) in \(\operatorname{logit} P = \text{offset} + \beta \cdot 1[\texttt{p\_sep} \ge 70\text{ mm}]\), estimated by binomial maximum likelihood on the test rows, with a Wald 95% interval.
    - The breakpoint is fixed at **70 mm** (the literature midpoint of ≈60–80 mm, [@morera2024ecoinf](../literature/notes/morera2024ecoinf.md) `[PR-SUPP]`, visual reading Fig. S2). It is not estimated.
- **Practical margin:** an odds ratio of 1.25 (\(\beta = \log 1.25 \approx 0.223\)) is the smallest step that counts as a threshold `[INF]`.
- **Preconditions,** checked before \(\beta\) is looked at:
    - at least 10% of test rows on each side of 70 mm;
    - at least 20 presence cell-weeks among the test rows.
    - If either fails, the outcome is `inconclusive (not testable)` and \(\beta\) is not reported as evidence.
- **Decision:**
    - **Supported:** the interval's lower bound is > 0 **and** \(\hat{\beta} \ge 0.223\).
    - **Not supported:** the interval's upper bound is < 0.223, i.e. a step of practical size is excluded.
    - **Inconclusive:** any other outcome.
- **Secondary, descriptive only (no decision):**
    - A profile of \(\beta\) over \(b \in \{40, 50, \ldots, 120\}\) mm, keeping only breakpoints with ≥ 10% of rows on each side.
    - \(\hat{b}\), and whether the set of breakpoints within 3.84 deviance units of the minimum is contiguous and at most 40 mm wide.
- **Data versions:** the GBIF downloads and ERA5-Land files named in the table manifest when the test is run (ADR-0015). Their DOIs are recorded with the result.
- **Implementation:** the code will be written and checked against this text **before** the test seasons are loaded. It will refuse to run without an explicit final-evaluation flag.
- **Expected precision `[INF]`:**
    - In training, \(\beta\) at 70 mm had a standard error of 0.19 with 188 presence cell-weeks.
    - The test seasons hold 65 presence cell-weeks in all months, and fewer in October–December.
    - That gives an expected interval half-width of about 0.6–0.9 logit. "Supported" would need \(\hat{\beta} \gtrsim 0.7\), and "not supported" \(\hat{\beta} \lesssim -0.5\).
    - So **`inconclusive` is the most likely outcome** unless the true step is large. We state this now so that the result is not read as a surprise.

## Results

To reproduce: `rovellons evaluate m1` (tunes the penalties), then `rovellons evaluate hypotheses`. Full output goes to `data/processed/hypothesis_tests.json`.

!!! note "History (2026-11-05)"
    All tests are nested on M1 and were rerun each time M1 changed:

    - **Run 1:** v1, one penalty \(\lambda = 100\).
    - **Run 2:** amendment 1, two penalties.
    - **Run 3 (current):** amendment 2, parametric rain terms, \(\lambda_\text{smooth} = 1000\), \(\lambda_\text{tensor} = 1\).

    H3 was first run with run 2's model, and H2 first with run 2's model too. The tables give run 3. Verdicts of earlier runs are listed where they differ.

### H1 `[DATA]`

| Lag block (days before the cutoff) | Lags covered | Contrast, 5th → 95th percentile (≈0 → ≈62 mm) |
|---|---|---|
| 1–7 | 2–14 days | −0.01 [−0.40, +0.38] |
| 8–14 | 9–21 days | +0.38 [−0.03, +0.79] |
| 15–21 | 16–28 days | **+0.43 [+0.07, +0.79]** |
| 22–28 | 23–35 days | +0.38 [+0.00, +0.76] |
| 29–35 | 30–42 days | +0.21 [−0.13, +0.55] |

- **Pre-registered rule, run 3: supported.** Block 15–21 is the largest positive contrast, its interval excludes 0, and block 1–7 is smaller.
- **Earlier runs:**
    - Run 1: supported, with block 8–14 largest.
    - Run 2: not supported, with block 22–28 largest.
    - The verdict has flipped in each of the three runs.
- **Also reported:** spatial-CV deviance, September–December. M1-H1 scores 0.3676 and M1 scores 0.3658. With the parametric 28-day term, lag blocks no longer improve prediction (−0.5%).
- **Reading `[INF]`:**
    - Blocks 8–14, 15–21 and 22–28 are indistinguishable in every run, with differences far inside their intervals.
    - What stays stable across all runs is a **broad lag**: rain 1–4 weeks before the response week raises the share, and rain in the last week does not detectably do so.
    - A sharp 15–20-day lag is neither shown nor excluded.
- **Owner's decision (2026-11-05): H1 is `inconclusive`**, overriding the flipping rule. Run 3 confirms why.
- **A sharper test** needs daily dates at record level, as the [weekly table](../data/weekly-table.md#known-limitations-inf) already notes. Its rule must require the 15–20-day lags to beat their neighbours by a margin.

### H2 `[DATA]`

- **Data:** 8,126 training cell-weeks (the 17 dry windows excluded), scored on weeks starting September–December.

| Quantity | Run 3 | Run 2 |
|---|---|---|
| Spread contrast: (7 days, max share 0.372) → (14 days, max share 0.208) at the median total | +0.12 [−0.21, +0.44] | +0.11 [−0.27, +0.50] |
| `wet_28d` alone, 3 → 19 days | −0.01 [−0.90, +0.89] | −0.22 [−1.17, +0.73] |
| `p_28d_maxshare` alone, 0.145 → 0.572 | −0.26 [−0.85, +0.33] | −0.37 [−0.98, +0.25] |
| Spatial-CV deviance, M1-H2 vs M1 | 0.36635 vs 0.36609 | 0.36636 vs 0.36607 |
| Folds won by M1-H2 | 4 of 10 | 6 of 10 |

- **Pre-registered rule: inconclusive in both runs.** The interval includes 0 and also reaches above the 0.223 margin.

**Reading `[INF]`:**

- **For equal 28-day totals, spreading the rain over more days shows no detectable benefit for the share.** The point estimate is small and positive (+0.12, an odds ratio of 1.13). The data cannot exclude a benefit of practical size (up to +0.44) or a small harm.
- **Adding the concentration term does not improve prediction.**
- **H2 was formulated for fruiting.** As with H14, a pattern common to all fungi would cancel in the share.

### H3a `[DATA]`

Spatial CV, 10 folds, deviance per observer-day for weeks starting September–December. Every form also carries M1's October term.

| Form of the 28-day rain effect | Pooled deviance | Folds won against linear | against log | against hump | against spline |
|---|---|---|---|---|---|
| linear | 0.3692 | — | 2 | 2 | 1 |
| log | 0.3677 | 8 | — | 2 | 5 |
| **hump** | **0.3658** | **8** | **8** | — | **8** |
| spline | 0.3674 | 9 | 5 | 2 | — |

- **Pre-registered rule: supported — hump**, in both runs.
    - Run 3: it beats linear (8 of 10 folds), log (8) and the spline (8).
    - Run 2: it beat linear (8) and log (9) but tied the spline (5).
    - Run 3's spline uses \(\lambda_\text{smooth} = 1000\), tuned for the parametric M1, so it is smoother than run 2's. That probably explains why the spline now loses `[INF]`.
- **Fitted in M1 on all training rows,** the hump is \(\beta_P = -0.024\) (s.e. 0.008) and \(\beta_{\sqrt{P}} = +0.56\) (s.e. 0.17). Its optimum is ≈133 mm in 28 days.
- **Fitted effect relative to 14 mm** (logit): +1.00 at 50 mm, +1.43 at 100 mm, +1.42 at 172 mm (95th percentile), +1.04 at 250 mm (beyond the 99th percentile, 223 mm).

**Reading `[INF]`:**

- **The share rises steeply up to ≈100 mm of rain in 28 days, then levels off.** The decline past the optimum lies in the top 5% of rows, so the curve is mostly *saturating*. A real decline above ≈170 mm is weakly supported.
- **Linear in mm** (the analogue of Bonet's exponential yield model) **and log fit worse.** The linear form misses the saturation. The log form saturates too slowly at the low end and never declines.
- **The ≈133 mm optimum is not a replication of Karavani's ≈125 mm,** despite the similar number. Theirs is monthly October rain against yield; ours is 28-day rain against the share.
- **Consequence:** the hump form is now M1's rain term (ADR-0016 amendment 2).

### H3b `[DATA]`

- **Data:** 1,632 cell-weeks starting November–December, 81 with a presence. `p_oct` 10th–90th percentile: 39–220 mm.
- **Model:** M1 fitted on these rows, so its October terms are `p_oct` and \(\sqrt{\texttt{p\_oct}}\).

| Quantity | Run 3 | Run 2 |
|---|---|---|
| \(\beta\), `p_oct` | +0.027 [+0.002, +0.052] | +0.039 [+0.011, +0.066] |
| \(\beta\), \(\sqrt{\texttt{p\_oct}}\) | −0.57 [−1.09, −0.06] | −0.79 [−1.35, −0.24] |
| Optimum \(P^*\) | none: U, with a minimum at ≈112 mm | none: U, with a minimum at ≈106 mm |
| \(f(220\text{ mm}) - f(125\text{ mm})\) | +0.48 [−0.19, +1.15] | **+0.76 [+0.03, +1.49]** |
| Spatial-CV deviance, Nov–Dec, with vs without the October terms | 0.3480 vs 0.3502 (−0.6%) | 0.3490 vs 0.3532 (−1.2%) |
| Pre-registered rule | **inconclusive** | not supported |

- **Fitted effect relative to 125 mm, run 3** (logit): +0.50 at 39 mm, +0.21 at 60 mm, +0.02 at 90 mm, +0.11 at 160 mm, +0.48 at 220 mm.

**Reading `[INF]`:**

- **No sign of the published October hump (optimum ≈125 mm) in this estimand.** Fitted on November–December rows, the shape is a U in both runs, the opposite of Karavani's hump for yield.
- **The verdict moved from "not supported" to "inconclusive"** once M1's rain term changed, because the lower bound crossed 0. The run-2 verdict was already flagged as borderline. The shape itself is stable, but whether the share still rises beyond 125 mm is not.
- **The shape depends on the rows used.** Fitted inside M1 on all weeks, the October term is nearly monotone increasing (minimum ≈44 mm; see [M1](m1.md)).
- **One possible reading of the U within the estimand (ADR-0015):** after a dry October few other fungi fruit, so the *share* of rovellons rises even if rovellons themselves are scarce. This cannot be checked with presence-only data.
- **October rain still improves late-season prediction,** so it stays in M1 for prediction.

### H4 `[DATA]`

Run 3 (current M1). 3,306 cell-weeks starting October–December, 187 with a presence. Observed s.d. of the anomaly: 1.3 K, as pre-registered.

| Effect of a +1 s.d. (1.3 K) warmer autumn than usual (logit) | Estimate [95% interval] |
|---|---|
| Cold cells (`clim_tmax` 17.5 °C) | −0.07 [−0.28, +0.14] |
| Median cells (21.3 °C) | −0.02 [−0.27, +0.23] |
| Warm cells (22.6 °C) | −0.00 [−0.29, +0.29] |
| Difference, warm − cold | +0.06 [−0.20, +0.32] |
| Spatial-CV deviance, Oct–Dec, M1-H4 vs M1 | 0.3556 vs 0.3541 (M1-H4 wins 2 of 10 folds) |

- **Pre-registered rule: not supported.** The difference's lower bound (−0.20) is above −0.223, so a practically relevant decline of the temperature effect from cold to warm cells is excluded. The exclusion is narrow: the bound clears the margin by 0.03.

**Reading `[INF]`:**

- **A warmer-than-usual autumn has no detectable effect on the share in any climate:** all three slopes are close to 0, with intervals within ±0.3 logit per s.d. The data rule out the region-dependent sign switch at the size we defined as relevant.
- **Adding the anomaly worsens prediction.**
- **Differences from the evidence behind H4,** so this does not refute [@morera2024ecoinf](../literature/notes/morera2024ecoinf.md):
    - Their effect is on annual yield; ours is the share of fungal records. A temperature effect common to all fungi would cancel.
    - They use absolute October Tmax by bioclimatic region; we use an anomaly against each cell's normal.
    - Our coldest decile (\(\texttt{clim\_tmax} < 17.5\) °C), where they find the positive effect in montane and subalpine pine, is outside the range where the slopes were evaluated.

### H5 `[DATA]`

Run 2026-11-06 (`rovellons evaluate h5`, output `data/processed/h5.json`).

- **Data:** 5,367 training cell-weeks with effort, weeks starting August–January; 1,663 cells, 156 H3 res-5 blocks, 279 presence cell-weeks.
- **Fit:** IRLS converged. The hump is clear (\(\beta_2 = -0.028\), so the share curve has an SD of ≈4.2 weeks). Every one of the 2,000 resamples converged and had a hump.

| Site profile | \(E\) (m) | \(C\) (km) | Peak week from 1 August (95% CI) | Approx. date |
|---|---|---|---|---|
| Low coastal (10th percentiles) | 90 | 5 | 15.9 (14.3, 16.9) | 20 November |
| High inland (90th percentiles) | 1,568 | 130 | 8.1 (6.7, 9.2) | 27 September |
| **\(\Delta\), low coastal − high inland** | | | **+7.8 weeks (5.8, 9.7)** | |

- **Peak shift per covariate**, each adjusted for the other (collinear, read with care):
    - −3.5 weeks per km of elevation (−5.7, −1.3);
    - −2.1 weeks per 100 km from the coast (−4.7, +0.8).
- **Decision: supported** on the training seasons. The interval of \(\Delta\) lies above 0 and reaches past the 1-week margin.
    - This run is **not confirmatory**: the direction along elevation had been seen through M1's phenology.
    - The confirmatory run on the test seasons (2026-11-11) also gives **supported**: \(\Delta = +5.5\) weeks (+1.9, +10.2) ([below](#confirmatory-runs-on-the-test-seasons-data)).

**By elevation tercile of the cells** (weighted mean week from 1 August):

| Tercile (elevation) | Presence week | Fungal-effort week | Presence / effort cell-weeks |
|---|---|---|---|
| 1 (≤ 316 m) | 13.7 | 14.1 | 42 / 1,840 |
| 2 (316–838 m) | 12.7 | 12.3 | 111 / 1,740 |
| 3 (> 838 m) | 8.2 | 8.8 | 126 / 1,787 |

**Reading `[INF]`:**

- **The season peaks about 8 weeks later at low coastal sites than at high inland ones.** That is the size of the published montane → meso-Mediterranean shift (≈6–7 weeks, [@morera2024ecoinf](../literature/notes/morera2024ecoinf.md) `[PR-FT]`, Fig. 2, visual reading).
- **Elevation carries the clearer part.** The coast effect, adjusted for elevation, is negative but its interval includes 0. With a correlation of 0.79 between the two, the data cannot split the shift between them.
- **The fungal recording season shifts too.**
    - From the lowest to the highest tercile, the mean week of fungal effort moves 5.3 weeks earlier and that of rovellon records 5.5 weeks. Within each tercile, rovellon records follow the fungal season to within 0.35–0.54 weeks.
    - So rovellons fruit later at low sites together with the other recorded fungi, not against them.
    - Whether this is fruiting or recorders going out later at low sites cannot be told apart here. Recorders follow the fungi, so the two move together.
- **Not tested:** onset on its own (the model keeps the width fixed) and the year-to-year shift with weather.

### H8 `[DATA]`

Run 2026-11-06 (`rovellons evaluate h8`, output `data/processed/h8.json`).

- **Data:** 4,442 training cell-weeks with effort, weeks starting September–December; 1,465 cells, 151 H3 res-5 blocks, 263 presence cell-weeks.
- **Contrast points:**
    - \(\Delta N = 0.538\), from \(N = -0.303\) to +0.234;
    - \(E\) at 88 / 560 / 1,482 m (10th / 50th / 90th percentiles).
- **Fit:** IRLS converged, and so did all 2,000 resamples.

| Part | \(D\) (logit, 95% interval) | Decision |
|---|---|---|
| H8a, altitude: \(D_E\), 1,482 m vs 88 m | −0.21 (−1.07, +0.76) | inconclusive |
| H8b, season: \(D_t\), ≈15 November vs ≈15 September | **−1.01 (−1.76, −0.18)** | **supported** |
| **H8 overall** | | **supported** (by H8b) |

**North contrast \(\nu\)** (logit, \(N\) at the 90th vs the 10th percentile):

| Site | ≈15 September | ≈15 October | ≈15 November |
|---|---|---|---|
| Low (88 m) | +0.84 (−0.10, +1.64) | | −0.16 (−1.00, +0.80) |
| Median (560 m) | | +0.27 (−0.28, +0.85) | |
| High (1,482 m) | +0.64 (+0.10, +1.16) | | −0.37 (−1.08, +0.45) |

**M1 sensitivity** (M1 plus \(E\), \(N\), \(N\cdot E\) and \(N\cdot t\); model-based intervals, too narrow by design):

- **\(D_E\):** −0.21 (−1.13, +0.72).
- **\(D_t\):** −0.81 (−1.63, +0.01). Even with too-narrow intervals, the season part just reaches 0 on this base.
- **Spatial CV, September–December:** the deviance of M1-H8 is 0.3687, against 0.3679 for M1 (+0.22%). M1-H8 wins 6 of 10 folds.

**Not pre-registered (post hoc, for reading only):**

- **Peak shift.** In this GLM, \(D_t\) is a shift of the season peak: \(-\beta_{Nt}\cdot\Delta N/(2\beta_2)\). North-facing cells peak 2.3 weeks earlier than south-facing ones (−3.8, −0.3; same bootstrap).
- **Clustering.** The model-based s.e. of \(D_t\) in the GLM is 0.45, against a bootstrap s.e. of ≈0.40. \(N\cdot t\) is identified within cells across weeks, so clustering does not widen its interval.
- **By \(N\) tercile of the cells** (weighted mean week from 1 August):

| Tercile (\(N\)) | Mean \(E\) (km) | Presence week | Fungal-effort week | Presence / effort cell-weeks |
|---|---|---|---|---|
| 1, south-facing (≤ −0.113) | 0.71 | 12.0 | 11.8 | 93 / 1,489 |
| 2 (−0.113 to +0.026) | 0.45 | 11.4 | 12.5 | 84 / 1,642 |
| 3, north-facing (> +0.026) | 0.76 | 10.0 | 11.5 | 86 / 1,311 |

**Reading `[INF]`:**

- **The north-facing effect changes through the season.**
    - North-facing cells hold a larger share of fungal records in September, and none in November. Put another way, their rovellon season comes ≈2 weeks earlier.
    - Unlike the elevation shift of H5, this one is not shared with the fungal recording season.
        - In the most north-facing third of cells, rovellon records come 1.5 weeks before the fungal effort.
        - In the most south-facing third, they come at the same time.
        - These two thirds lie at similar mean elevations (0.71 and 0.76 km).
- **There is no clear north-facing effect averaged over the season** (\(\nu\) at the median site in mid-October: +0.27, interval −0.28 to +0.85).
    - An effect that changes sign within the season can average out in season totals. That is one way the null of [@bonet2004foreco](../literature/notes/bonet2004foreco.md) and the positive term of [@bonet2008annforsci](../literature/notes/bonet2008annforsci.md) could both hold.
    - This is untested: plot-scale aspect is not cell-scale \(N\).
- **Whether the effect depends on altitude stays open.** The interval of \(D_E\) spans −1.07 to +0.76.
- **The mechanism cannot be told apart.** Cooler north-facing slopes may behave like higher sites, which peak earlier (H5). Or moister slopes may allow fruiting before the autumn rains. The two predict the same sign.
- **The result is fragile:**
    - On the M1 base, the season part's too-narrow interval reaches 0.
    - The terms add no out-of-sample skill (+0.22% deviance, 6 of 10 folds).
    - The two-part rule carries a ≈10% chance of a false "supported".
    - So this is a lead for the season's timing, not a reason to add aspect to M1.

### H6 `[DATA]`

Run 2026-11-08 (`rovellons evaluate h6`, output `data/processed/h6.json`). The run came after the specification was committed (1f38a36).

- **Data:** 4,916 training cell-weeks with effort, seasons 2001–2022, in 1,262 cells with ≥ 10 forest pixels. They hold 221 presence cell-weeks, 202 of them in weeks starting September–December.
- **\(A\)** over the cell-seasons of these rows: s.d. 0.023 NDVI.

| CV | \(D(\text{M1})\) | \(D(\text{M1-H6})\) | \(R\) | M1-H6 wins | Verdict |
|---|---|---|---|---|---|
| Spatial, 10 folds | 0.4251 | 0.4259 | −0.19% | 4 of 10 | ties |
| Season, 22 seasons left out | 0.4137 | 0.4161 | −0.58% | 9 of 22 | ties |
| **H6** | | | | | **not supported** |

\(D\) is the out-of-fold binomial deviance per observer-day, weeks starting September–December.

- **Coefficient:** +1 s.d. of \(A\) moves the logit by +0.017. The model-based interval, too narrow by design, runs from −0.126 to +0.161.
- **By season:**
    - \(R\) lies within ±0.7% in 19 of 22 seasons.
    - M1-H6's largest wins are in 2002 (+1.3%) and 2004 (+0.7%), the two seasons without September–December presences.
    - Its largest losses are in 2021 (−6.4%) and 2007 (−2.9%).
- **By spatial fold:** \(R\) runs from −0.58% to +0.04%.

**Reading `[INF]`:**

- **The previous year's forest greenness adds no skill to M1 here.** That holds for new places and for new seasons alike.
    - Both CVs land on the "ties" side of the pre-registered rule, and \(R\) is negative in both. Neither verdict is near a threshold.
    - The fitted effect is small next to M1's terms, and its too-narrow interval spans both signs.
- **This is a null at the cell scale and for the share,** not a refutation of plot-scale carry-over (cautions above).
    - \(A\) averages ≈ 5 km² of forest, where the Soria results come from 150 m² plots ([@olano2020agrformet](../literature/notes/olano2020agrformet.md) `[PR-FT]`).
    - A carry-over shared with other fungi would not show in the share.
- **It sides with the series that find no carry-over** ([@agreda2015gcb](../literature/notes/agreda2015gcb.md) `[PR-FT]`), at the scale this model works at. M1 keeps no previous-year term.

### H7 `[DATA]`

Run 2026-11-08 (`rovellons evaluate h7`, output `data/processed/h7.json`), after the specification was committed (359d801).

- **Data:** 2,315 training cell-weeks with effort, weeks starting September–December. They lie in 786 cells and 119 blocks and hold 186 presence cell-weeks.
- **Contrast points:** \(G_{10} = 16.1\) and \(G_{90} = 31.6\) m²/ha.
- **Fit:** IRLS converged, and so did all 2,000 resamples.

| | \(D\) (logit, 95% interval) | Decision |
|---|---|---|
| **H7**, all training seasons | +0.08 (−0.72, +1.14) | **inconclusive** |
| Seasons 2012–2022 (sensitivity) | −0.32 (−1.28, +0.58) | inconclusive if the rule were applied |
| M1 base (model-based interval, too narrow) | −0.36 (−0.89, +0.17) | no verdict |

**Shape** (logit change from the median cell, 22.5 m²/ha; all training seasons):

| \(G\) percentile | 10th (16.1) | 25th (19.0) | 75th (27.0) | 90th (31.6) |
|---|---|---|---|---|
| Change | −0.15 (−1.05, +0.27) | −0.05 (−0.42, +0.14) | −0.00 (−0.28, +0.23) | −0.06 (−0.78, +0.36) |

- **Spatial CV, September–December, M1 base:** \(\text{M1} + \ln G + G\) has deviance 0.4746, against 0.4684 for M1 (\(R = -1.33\%\)). It wins 2 of 10 folds.

**Reading `[INF]`:**

- **The data cannot say which way the share moves with basal area.**
    - The interval of \(D\) runs from a relevant decline (−0.72) to a large rise (+1.14).
    - It holds both the rough size expected from Bonet's plots (≈ −0.65) and 0.
    - The point estimates are close to 0 across the range of cells.
- **The sensitivities lean towards the predicted direction,** with \(D \approx -0.3\) on recent seasons and on the M1 base. Their intervals also span 0, and they were not part of the rule.
- **Basal area adds no predictive skill.** On the M1 base it makes the spatial-CV deviance worse in 8 of 10 folds.
- **Why so little power:**
    - Cell means span only 16–32 m²/ha between the 10th and 90th percentiles.
    - They are tied to elevation and distance to the coast (\(r \approx 0.6\)), which the model must also carry.
    - There are only 186 presence cell-weeks.
- **What might resolve it:** a stand-scale covariate, for example the share of open forest in the cell (an alternative in ADR-0019), or records with precise coordinates. Either would need a new pre-registration. M1 keeps no basal-area term.

### H9 `[DATA]`

Run 2026-11-08 (`rovellons evaluate h9`, output `data/processed/h9.json`), after the specification was committed (da18eec).

- **Data:** 2,512 training cell-weeks with effort, weeks starting September–December. They lie in 842 cells and 123 blocks and hold 207 presence cell-weeks.
- **Fit:** IRLS converged, and so did all 2,000 resamples.

| | Logit (95% interval) | Decision |
|---|---|---|
| **H9**: \(D = b_S - b_K\), all siliceous vs all carbonate | +0.22 (−0.87, +1.19) | **inconclusive** |
| \(b_S\), siliceous vs mixed | +0.43 (−0.41, +1.43) | |
| \(b_K\), carbonate vs mixed | +0.21 (−0.84, +1.76) | |
| \(D\) on the M1 base (model-based interval, too narrow) | +0.05 (−0.56, +0.65) | no verdict |

- **Spatial CV, September–December, M1 base:** \(\text{M1} + S + K\) has deviance 0.4839, against 0.4709 for M1 (\(R = -2.76\%\)). It wins 0 of 10 folds.

**By dominant class of the cell** (after the run, for reading only; presence observer-days ÷ background observer-days; no model):

| Dominant class | Cells | Cell-weeks | Presence cell-weeks | Raw ratio | Mean \(E\) (km) | Mean \(C\) (100 km) |
|---|---|---|---|---|---|---|
| Carbonate | 149 | 329 | 27 | 28 / 361 = 0.078 | 0.85 | 0.50 |
| Mixed or other | 442 | 1,254 | 123 | 130 / 1,455 = 0.089 | 0.78 | 0.65 |
| Siliceous | 251 | 929 | 57 | 57 / 1,122 = 0.051 | 0.71 | 0.45 |

**Reading `[INF]`:**

- **The data cannot say whether rovellons avoid siliceous rock.**
    - The interval of \(D\) runs from a relevant deficit over siliceous rock (−0.87) to a large surplus (+1.19).
    - The point estimate lies on the side opposite to the hypothesis.
- **The raw counts point the other way from the model.** Siliceous-dominated cells have the lowest raw ratio (0.051, against 0.078 over carbonate). But they lie lower and nearer the coast, where H5 already places a lower share. Once elevation and distance to the coast are held equal, the deficit disappears.
    - This reading is post hoc, and the raw ratios ignore the week of the records.
- **Lithology adds no predictive skill.** It worsens M1's spatial-CV deviance in all 10 folds.
- **This is not a test of acid soils.** The registered threshold (\(\text{pH} < 5\)) is beyond what SoilGrids shows for these forests. Siliceous rock in Catalonia may mostly carry soils near pH 6, as at Poblet.
- **M1 keeps no lithology term.**

### H11 `[DATA]`

Run 2026-11-09 (`rovellons evaluate h11`, output `data/processed/h11.json`), after the specification was committed (5a8d400).

- **Data:** 4,442 training cell-weeks with effort, weeks starting September–December. They lie in 1,465 cells and 387 weeks and hold 263 presence cell-weeks.
- **Contrast points:** \(\text{DWI}_{10} = 1.08\) and \(\text{DWI}_{90} = 5.19\).

| Part | Logit (95% interval, week bootstrap) | Model-based interval (too narrow by design) | Decision |
|---|---|---|---|
| **H11a**, dry wind: \(D_a\), \(\text{DWI}_{90}\) vs \(\text{DWI}_{10}\) | **−0.48 (−1.14, −0.01)** | (−1.01, +0.06) | **supported** |
| **H11b**, moon: \(D_b\), full vs new | +0.25 (−0.11, +0.62) | (−0.10, +0.60) | **inconclusive** |
| First vs last quarter (\(2\cdot b_S\)) | −0.13 (−0.54, +0.28) | (−0.48, +0.22) | no verdict |

- **Spatial CV, September–December:** M1-H11 has deviance 0.3685, against 0.3679 for M1 (\(R = -0.15\%\)). It wins 5 of 10 folds.

**Reading `[INF]`:**

- **A drier, windier week before goes with a lower share of rovellons the next week,** beyond what M1's rain and 14-day temperatures carry.
    - The odds fall by about 38% from a calm week (10th percentile of the index) to a dry, windy one (90th) [INF: e^−0.48 ≈ 0.62].
    - The direction matches the field observation of [@martinezdearagon2007foreco](../literature/notes/martinezdearagon2007foreco.md).
- **The result sits at the threshold.**
    - The bootstrap interval clears 0 by 0.01. The model-based interval, which ignores the weekly clustering in the other direction, reaches +0.06.
    - On a slightly different M1, the verdict could flip, as H1's did ([lessons](#lessons-for-later-pre-registrations-inf)). Read it as "probably negative, size uncertain".
- **It adds no predictive skill.** The spatial-CV deviance is unchanged (5 of 10 folds), so M1 does not take the index for now.
- **The moon question stays open.** The point estimate puts a higher share at full moon. Its interval holds no effect and also effects beyond the margin, so neither "no effect" nor an effect can be claimed. No mechanism is known, and recording behaviour (more outings on bright nights) could also act.
- **The binary episode** was tested on the test seasons (2026-11-11): inconclusive ([below](#confirmatory-runs-on-the-test-seasons-data)).

### H12 `[DATA]`

Run 2026-11-09 (`rovellons evaluate h12`, output `data/processed/h12.json`), after the specification was committed (a01d4d4).

- **Data:** 4,442 training cell-weeks with effort, weeks starting September–December. They lie in 1,465 cells and 26 seasons (1997–2022) and hold 263 presence cell-weeks.
- **Contrast points:** \(\text{SD}_{10} = 0\) and \(\text{SD}_{90} = 22\) stress days.

| | \(D\) (logit, 95% interval) | Decision |
|---|---|---|
| **H12**, season bootstrap | +0.03 (−0.38, +0.31) | **inconclusive** |
| Model-based interval (too narrow by design) | +0.03 (−0.24, +0.29) | no verdict |

- \(b_D = +0.0012\) logit per stress day.
- **Spatial CV, September–December:** M1-H12 has deviance 0.3692, against 0.3679 for M1 (\(R = -0.36\%\)). It wins 2 of 10 folds.

**Reading `[INF]`:**

- **No sign that summers with more hot, dry soil days are followed by fewer rovellons,** at equal autumn rain and temperature.
    - The estimate is essentially 0.
    - The interval is narrow enough to exclude a large drop (below −0.38), but not one of the margin's size. So the verdict stays inconclusive rather than "not supported".
- **This fits the caution about mycelium.** Castaño et al. found a summer dip of mycelium biomass, and its recovery with the first autumn rains. M1 already holds those rains.
- **Stress days add no predictive skill** (2 of 10 folds), so M1 does not take them.

### H10a, all arms `[DATA]`

Run 2026-11-06 (`rovellons evaluate h10-accuracy`): 230 XEMA stations with ≥ 1,000 valid days, 1996-08 to 2022-12. B, B′ and C are leave-one-out: each held-out station is dropped from the weights, the regression and (C) the residual mean, with the fixed calibration of [ADR-0017](../adr/0017-h10-station-rain.md). Same 1,522,224 station-days and 213,172 station-weeks for every arm.

| Arm | Daily MAE (mm) | Daily bias (mm) | Wet-day agreement (≥ 1 mm) | Weekly MAE (mm) | Weekly bias (mm) |
|---|---|---|---|---|---|
| A, ERA5-Land (nearest land point) | 1.58 | +0.32 | 0.84 | 7.62 | +2.25 |
| B, XEMA interpolation | **0.76** | +0.01 | **0.95** | 3.93 | +0.05 |
| B′, XEMA + AEMET interpolation | — (mixed days) | — | — | 3.77 | +0.06 |
| C, ERA5-Land + XEMA residuals | 0.94 | +0.06 | 0.92 | 4.70 | +0.40 |
| D, ROCIO_IBEB (nearest grid point) | — (07–07 UTC days) | — | — | **3.73** | +0.35 |

- **Weekly MAE by period (mm):**

| Arm | 1997–2004 | 2005–2013 | 2014–2022 |
|---|---|---|---|
| A | 7.44 | 7.29 | 7.95 |
| B | 4.07 | 3.80 | 3.92 |
| B′ | 3.99 | 3.64 | 3.72 |
| C | 4.75 | 4.54 | 4.75 |
| D | 3.69 | 3.51 | 3.91 |

- **Reading `[INF]`:**
    - Every station arm halves ERA5-Land's weekly error at XEMA stations. ERA5-Land overestimates by ≈2 mm a week, consistent with frequent light rain in reanalysis.
    - B, scored on stations it never saw, is almost unbiased and gets the wet/dry state right on 95% of days.
    - C errs more than B: correcting ERA5-Land with residuals keeps part of its error pattern, and the residual mean has no elevation term.
    - B′ is 4% better than B weekly, most of it in 2005–2022 rather than in the sparse early years, so the extra AEMET stations help even across the day mismatch.
    - D's weekly MAE equals B′'s, but D is probably not scored on unseen stations (caution below), while B and B′ are.
    - B's daily MAE (0.76 mm) is below the calibration's 0.83 mm. On the 600 calibration days this run gives exactly 0.830 mm, which confirms it uses the calibrated method; on the other days it gives 0.756 mm. Seasons are evenly represented in both, so the sample just happened to hold harder days `[DATA]`. Daily MAE by season: DJF 0.50, MAM 0.81, JJA 0.79, SON 0.94 mm.
- **Caution, D's independence is not verified.** ROCIO v2 uses "all available observations" of AEMET's database (README). If that database holds Meteocat stations, D is scored partly on its own inputs, and its error here is too low.
- **Data diagnostic (`h10.rocio_independence`, weekly MAE of D):**

| Stations | Count | ROCIO MAE (mm) | ERA5-Land MAE (mm) |
|---|---|---|---|
| AEMET (OpenData climatological), certainly ROCIO inputs, same 07–07 days | 82 | 3.35 | — |
| XEMA, all | 230 | 3.73 | 7.62 |
| XEMA < 3 km from one of those AEMET stations | 29 | 3.38 | 7.62 |
| XEMA 3–10 km away | 118 | 3.72 | 7.87 |
| XEMA > 10 km away | 83 | 3.86 | 7.26 |

- **Reading of the diagnostic `[INF]`:** it does not settle the question.
    - ROCIO errs only 11% more at XEMA stations than at its certain inputs, even though the XEMA comparison also carries the 7-hour day shift.
    - Its error grows only mildly with distance to our AEMET stations. Our inventory lists 82 of AEMET's stations, not its many manual rain gauges, so this distance overstates the gap to ROCIO's real inputs.
    - Both readings stay open: "ROCIO contains XEMA", or "AEMET's own network is dense enough".
    - Only AEMET could settle it. The owner decided not to ask (2026-11-07), so the question stays open.
- **No verdict here:** H10a carries no verdict; H10b decides. D's place in H10b's decision rule stands, with this caveat attached to any result it drives.

### H10b, the verdict `[DATA]`

Run 2026-11-06 (`rovellons evaluate h10b`): 7,958 training cell-weeks with effort whose windows end by 2022-12-31 (285 with presences), the same rows for every arm. M1 with the tuned penalties (1000, 1); only the rain inputs change. Spatial-CV deviance per observer-day, weeks starting September–December.

| Arm | Pooled deviance | Gain vs A | Folds won vs A | Beats A? | 28-day rain contrast, 5th→95th (logit, 95% CI) |
|---|---|---|---|---|---|
| A, ERA5-Land | 0.3661 | — | — | — | +1.41 (0.58, 2.23) |
| **B, XEMA interpolation** | **0.3619** | **1.14%** | **8** | **yes** | +1.60 (0.79, 2.41) |
| B′, XEMA + AEMET (sensitivity) | 0.3631 | 0.82% | 6 | no | +1.32 (0.50, 2.14) |
| C, ERA5-Land + XEMA residuals | 0.3627 | 0.92% | 7 | no | +1.05 (0.22, 1.88) |
| D, ROCIO_IBEB | 0.3618 | 1.15% | 7 | no | +0.80 (−0.00, 1.60) |

- **Fold deviances (folds 0–9):**

| Arm | 0 | 1 | 2 | 3 | 4 | 5 | 6 | 7 | 8 | 9 |
|---|---|---|---|---|---|---|---|---|---|---|
| A | 1.115 | 0.662 | 0.707 | 0.743 | 0.246 | 0.260 | 0.221 | 0.396 | 0.281 | 0.250 |
| B | 1.113 | 0.673 | 0.694 | 0.741 | 0.244 | 0.257 | 0.218 | 0.397 | 0.272 | 0.239 |
| B′ | 1.122 | 0.674 | 0.707 | 0.741 | 0.245 | 0.258 | 0.221 | 0.394 | 0.268 | 0.240 |
| C | 1.113 | 0.663 | 0.707 | 0.740 | 0.246 | 0.259 | 0.218 | 0.393 | 0.272 | 0.243 |
| D | 1.126 | 0.667 | 0.683 | 0.755 | 0.246 | 0.253 | 0.219 | 0.387 | 0.269 | 0.244 |

- **Decision: supported.** B beats A (8 of 10 folds, 1.14% lower pooled deviance). C and D are neither better nor tied: their pooled gains pass the 0.5% margin, but they win only 7 folds. B′ does not beat A, so "the extra AEMET stations matter" does not apply.
- **Reading `[INF]`:**
    - **The win sits exactly at the threshold.** B wins 8 folds, the minimum, and each fold holds only 19–57 presence cell-weeks. One fold flipping would make H10 inconclusive. All four station arms lower the pooled deviance by 0.8–1.2%, a consistent but small gain.
    - **Better rain at stations did not rank the arms for the model.** At XEMA stations D and B′ had the lowest weekly error (H10a), but B wins here and B′ wins fewest folds. The model gain is too small to tell apart rain errors that differ by a few per cent.
    - **The rain effect keeps its sign** in every arm. It is largest with B and weakest with D, whose interval touches 0.
    - **Scope:** the gain is on the share of fungal records (ADR-0015), in the training seasons up to 2022. ROCIO ends in 2022, so D cannot serve later seasons. B and C need XEMA data up to the forecast week.
- **Owner's decision (2026-11-06):** M1 keeps ERA5-Land's rain, and arm B stays the documented alternative ([ADR-0017](../adr/0017-h10-station-rain.md), item 7).
- **Since 2026-11-10:** M2 takes arm B's method on XEMA alone as its rain ([ADR-0021](../adr/0021-m2-station-rain.md), [M2](m2.md)). The frozen M1 keeps ERA5-Land.

### H14 `[DATA]`

- **Data:** 3,345 cell-weeks starting October–December, 188 of them with a presence.

| Breakpoint \(b\) | Rows above \(b\) | Step \(\beta\) (logit), run 3 |
|---|---|---|
| 20 mm | 97.5% (the 85 rows below have no presence) | 16.1 [−3,501, +3,533]: separation, meaningless |
| **70 mm** (literature midpoint) | 63.2% | **−0.12 [−0.49, +0.24]** |
| 190 mm (\(\hat{b}\) in runs 1 and 3) | 1.6% (54 rows, 7 with a presence) | +1.10 [+0.30, +1.90] |

- **Profile:** the deviance profile is flat: every breakpoint lies within 6.0 deviance units of the minimum. The set within 3.84 is not contiguous: 20, 120, 170–200 mm.
- **Spatial-CV deviance, October–December:** M1-H14 at 70 mm scores 0.352846, worse than M1's 0.352453.
- **Pre-registered rule, by run:**
    - Run 3: inconclusive (clear \(\beta\) at \(\hat{b} = 190\) mm, "interval" 20–200 mm, CV worse).
    - Run 2: not supported (\(\hat{b} = 20\) mm, the separation artefact).
    - Run 1: supported (\(\hat{b} = 190\) mm and a CV tie).
- **Why every verdict is degenerate:**
    1. \(\hat{b}\) falls on a separation artefact (20 mm) or on 1.6% of rows (190 mm).
    2. The profile interval spans the whole grid, so its overlap with 60–80 mm says nothing.
    3. "Not worse" has been decided by ties.

**Owner's decision (2026-11-05): H14 is `inconclusive`** (option A), overriding the pre-registered rule. A confirmatory test of a corrected rule is possible only on data not yet seen. The frozen test seasons 2023–2025 qualify, and the corrected rule is pre-registered [above](#h14-confirmatory-test-on-the-frozen-test-seasons). Its run (2026-11-11) gives **not supported** ([below](#confirmatory-runs-on-the-test-seasons-data)).

**Reading `[INF]`:**

- **No evidence of a 60–80 mm September step in this estimand.** At 70 mm the step is −0.12 [−0.49, +0.24] (run 3) and −0.21 [−0.58, +0.15] (run 2).
- **This does not contradict [@morera2024ecoinf](../literature/notes/morera2024ecoinf.md):** their step is in annual yield, while ours is the share of fungal records. A threshold in rain that is common to all fungi would cancel in the share (ADR-0015).

### Confirmatory runs on the test seasons `[DATA]`

Run once on 2026-11-11, at the [final evaluation](final-evaluation.md), by the specifications above, unchanged. Test seasons: weeks whose Monday falls 2023-08-01 … 2026-07-31. Frozen M1: fitted on the training seasons only.

#### H5, test seasons

- **Data:** 1,676 test cell-weeks with effort, weeks starting August–January; 962 cells, 133 blocks, 63 presence cell-weeks.
- **Fit:** IRLS converged. \(\beta_2 = -0.036\). All 2,000 resamples converged and had a hump.

| Site profile | \(E\) (m) | \(C\) (km) | Peak week from 1 August (95% CI) | Approx. date |
|---|---|---|---|---|
| Low coastal (10th percentiles) | 71 | 4 | 15.1 (12.5, 17.7) | 14 November |
| High inland (90th percentiles) | 1,544 | 120 | 9.6 (6.7, 11.5) | 7 October |
| **\(\Delta\), low coastal − high inland** | | | **+5.5 weeks (+1.9, +10.2)** | |

- **Peak shift per covariate:** −1.3 weeks per km of elevation (−4.7, +2.3); −3.1 weeks per 100 km from the coast (−8.0, +1.5). They are collinear, and neither interval excludes 0 on its own.
- **Decision: supported.** The lower bound of \(\Delta\) is above 0, and the upper bound is above the 1-week margin.

| Tercile (elevation) | Presence week | Fungal-effort week | Presence / effort cell-weeks |
|---|---|---|---|
| 1 (≤ 273 m) | 13.0 | 13.5 | 7 / 614 |
| 2 (273–794 m) | 13.7 | 12.6 | 18 / 565 |
| 3 (> 794 m) | 9.1 | 9.1 | 38 / 497 |

#### H14, test seasons

- **Rows:** 1,078 cell-weeks starting October–December, 44 with a presence.
- **Preconditions:** met. 77% of rows lie at or above 70 mm (23% below), and there are 44 presence cell-weeks.
- **Step at 70 mm:** \(\beta = \mathbf{-0.21}\) (Wald −0.53, +0.11); the fit converged.
- **Decision: not supported.** The upper bound (+0.11) is below the 0.223 margin, so a step of practical size (odds ratio ≥ 1.25) is excluded.
- **Profile, descriptive:**
    - \(\beta\) is negative at every breakpoint from 50 to 120 mm. At 40 mm, fewer than 10% of rows lie below, so it is left out.
    - \(\hat{b} = 110\) mm, where \(\beta = -1.18\). It is the only breakpoint within 3.84 deviance units of the minimum.

#### H11 binary episode, test seasons

- **Rows:** 1,486 cell-weeks starting September–December; 86 follow an episode, and 61 hold a presence. Both preconditions are met.
- **Estimate:** \(\beta = \mathbf{-0.80}\) (Wald −2.21, +0.61); the fit converged.
- **Decision: inconclusive.** The interval includes 0, and it also reaches below −0.223.

#### Reading `[INF]`

- **H5 holds out of sample.** The low-coastal peak is later than the high-inland one in the test seasons too.
    - The delay is about 5.5 weeks, against 7.8 in training; the two intervals overlap.
    - As in training, rovellon records follow the fungal recording season to within about a week in each tercile (0.0–1.1 weeks), so the other recorded fungi shift with them.
- **No September step at 60–80 mm in the share.**
    - Training gave −0.12 at 70 mm and the test seasons −0.21, so the signs agree.
    - This is the result for the share of fungal records, not for yield. A threshold common to all fungi would cancel in the share (ADR-0015), so it does not contradict [@morera2024ecoinf](../literature/notes/morera2024ecoinf.md).
- **The dry-wind episode points the expected way, but the test seasons are too small to decide.**
    - The estimate (−0.80) agrees in sign with H11a's training result.
    - Its interval spans from a large drop to a moderate rise.

### Lessons for later pre-registrations `[INF]`

- **Breakpoints:** require a minimum share of rows on each side of \(b\) (e.g. ≥ 10%), and a contiguous profile interval narrower than a stated width.
- **"Not worse":** state a margin, not a bare inequality.
- **"The largest" between noisy estimates:** require the target to beat the others by a stated margin, or by non-overlapping intervals. Otherwise the verdict flips with small model changes, as H1 did between the two runs.
- **Lags:** require the target blocks to beat the neighbouring blocks, not only the first one.
- **Every decision path needs a margin, including "not supported".** H3b's run-2 verdict turned on a lower bound of +0.03, and flipped to inconclusive in run 3.
- **A margin makes an informative null possible.** H4's "not supported" rests on a difference whose interval excludes a relevant decline. Without a margin, the only verdicts would have been "supported" or "inconclusive".
- **Verdicts near a threshold flip when the base model changes.** H1 flipped in each of three runs, and H3b in one. Report every run's verdict and the stable part (the shape, the broad lag), not only the latest verdict.
- **Check a covariate's spread at the cell scale before borrowing plot-scale reference points.** In H7, no cell averaged the published optimum (10 m²/ha), so the contrast had to move to the cells' own percentiles.
- **Keep exploratory tables free of the response.** In H11, a frequency table of a candidate covariate carried the presence count by mistake, and that covariate had to move to a test-season run. Count rows and cells, never presences, by a covariate before its pre-registration.
- **Leave-season-out win counts need seasons with presences.** In H6, two of 22 seasons had no September–December presence, so the model that predicted the lower share won them. State a minimum number of presences per counted season, or rest the rule on the pooled \(R\).
- **Inspect the fitted shape before naming it.** A "hump" form \(P + \sqrt{P}\) can be monotone, a hump or a U depending on the signs. H3a's hump is mostly saturating within the data, and H3b's is a U.
