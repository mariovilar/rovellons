# Hypothesis tests on M1

Tests of register entries ([hypotheses](hypotheses.md)) built as models nested on M1 ([ADR-0016](../adr/0016-first-model.md), [M1](m1.md)).

- **Pre-registration:** each test's specification and decision rules were committed **before** the test was run. The results sections were added afterwards. The specification is our own design `[INF]`: ADR-0005 asks for a test plan, not for these thresholds.
- **Data:** training seasons only (≤ 2022), cell-weeks with fungal effort, the binomial share of ADR-0015.
- **Settings:** M1's tuned penalties, read from `m1.json`. Since the ADR-0016 amendment of 2026-11-05 these are λ_smooth = 100 and λ_tensor = 1. The first run used λ = 100 for every term.
- **Intervals:** 95% model-based intervals from `pygam`'s covariance, conditional on λ.
- **Effect sizes:** a smooth's effect is its 5th → 95th training-percentile contrast on the logit scale, other inputs at their medians, as in [M1](m1.md#partial-effects-and-the-effort-sensitivity-model).

## H1: rain acts with a 15–20-day lag

### Specification (pre-registered 2026-11-05)

- **Model M1-H1:** M1 with `s(p_28d)` replaced by one smooth per lag block: `p_7d` (days 1–7 before the cutoff), `p_d8_14`, `p_d15_21`, `p_d22_28`, `p_d29_35`. The other M1 terms are unchanged.
- **Lag mapping `[INF]`:**
    - Rain on day *k* before the cutoff precedes the days of the response week by *k*+1 to *k*+7 days.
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
- **Model M1-H14:** M1 plus an unpenalised step term β · 1[`p_sep` ≥ *b*].
- **Breakpoint:**
    - *b* is profiled over 20, 30, …, 200 mm; b̂ is the value with the lowest deviance.
    - **Profile interval:** every *b* whose deviance is within 3.84 of the minimum. This is approximate, because breakpoints violate the regularity the χ² rule assumes.
- **Step effect:** β at b̂ with its 95% interval. It is optimistic, because it is conditional on b̂.
- **Prediction:** spatial-CV deviance of M1-H14 with *b* fixed in advance at **70 mm** (the literature midpoint, so nothing is tuned), compared with M1 refitted on the same rows.
- **Decision:**
    - **Supported:** β > 0 with its interval excluding 0 at b̂; the profile interval overlaps 60–80 mm; and the CV deviance at 70 mm is not worse than M1's.
    - **Not supported:** β's interval at b̂ includes 0. If β > 0 is clear but the profile interval excludes 60–80 mm, the result is "not supported as stated", and the location is reported.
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
| log | log(1 + `p_28d`) | ln P in occurrence [@taye2016funeco](../literature/notes/taye2016funeco.md), [@bonet2010cjfr](../literature/notes/bonet2010cjfr.md) `[PR-FT]` |
| hump | `p_28d` + √`p_28d` | −0.045·P + 1.006·√P for October rain [@karavani2018agrformet](../literature/notes/karavani2018agrformet.md) `[PR-SUPP]` |
| spline | `s(p_28d)` (M1 itself) | flexible reference |

- The literature forms concern seasonal sums (Aug–Sep, Aug–Oct, October). Applying them to the 28-day rolling sum is our analogue, not a replication `[INF]`.
- **Score:** per-fold deviance per observer-day (September–December) under spatial CV, 10 folds.
- **Comparison rule:** form A **beats** form B when A's fold deviance is lower in at least 8 of the 10 folds. A one-sided sign test gives p ≈ 0.055 for 8 of 10, so a single noisy fold cannot decide.
- **Decision:**
    - **Supported: *form*** — one parametric form beats both other parametric forms. The report also states whether it beats the spline.
    - **Inconclusive** — no parametric form beats both others; the forms are not distinguishable.
    - There is no "not supported": H3a asks *which* form, not *whether*.

#### H3b: the October hump (optimum ≈125 mm)

- **Rows:** training cell-weeks with effort, weeks starting November–December. October has closed, so `p_oct` is the full October total. 1,632 rows, 81 with a presence.
- **Model:** M1 plus unpenalised β₁·`p_oct` + β₂·√`p_oct`. The hump's optimum is P* = (β₂ / (2·|β₁|))², with a delta-method 95% interval.
- **Preconditions:**
    - at least 30 presence cell-weeks (81: met);
    - the 90th percentile of `p_oct` ≥ 175 mm, so there are data beyond the claimed optimum (220 mm: met).
- **Decision:**
    - **Supported:** β₁ < 0 and β₂ > 0, both intervals excluding 0; P* inside the 10th–90th percentile of `p_oct` (39–220 mm); and P*'s interval overlaps 75–175 mm and is at most 150 mm wide.
    - **Not supported as stated:** a clear hump (as above), but P*'s interval excludes 75–175 mm. The location is reported.
    - **Not supported:** the fitted effect still rises beyond 125 mm. That is, the contrast f(220 mm) − f(125 mm), with f = β₁·P + β₂·√P, has an interval whose lower bound is > 0.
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
    - Because the two inputs are correlated (r = −0.67), the joint move stays inside the data, which moving each alone would not (lesson from Tmax/Tmin).
- **Practical margin:** an odds ratio of 1.25 (0.223 logit), as for H14.
- **Decision:**
    - **Supported:** the interval's lower bound is > 0 and the estimate ≥ 0.223.
    - **Not supported:** the interval's upper bound is < 0.223, i.e. a practically relevant benefit of spread rain is excluded.
    - **Inconclusive:** any other outcome.
- **Also reported, not used in the decision:**
    - the single 5th → 95th contrasts of `wet_28d` and `p_28d_maxshare`;
    - spatial-CV deviance (September–December) of M1-H2 vs M1, with folds won.
- **Reruns:** if M1 changes, the test is rerun on the new M1 with the same rules, and the current result replaces the old one in the text.

## H14 confirmatory test on the frozen test seasons

### Specification (pre-registered 2026-11-05)

The training-season test of H14 is `inconclusive` (owner, 2026-11-05) and those data have now been seen. This test is the confirmatory one: it is run **once**, at the final evaluation, on the test seasons of ADR-0015 (weeks whose Monday falls 2023-08-01 … 2026-07-31). The rules below correct the defects found in the training run ([lessons](#lessons-for-later-pre-registrations-inf)). They were written before any test-season row was looked at; only the per-season presence totals were seen earlier (ADR-0015).

- **Rows:** test-season cell-weeks with fungal effort, weeks starting October–December. September has closed, so `p_sep` is the full September total.
- **Frozen reference model:** M1 as defined in ADR-0016 (its terms and the amended two-penalty tuning), fitted on the training seasons only. Its linear predictor for each test row enters as a fixed offset. Nothing is refitted on test data except β.
- **Primary quantity:** β in logit P = offset + β · 1[`p_sep` ≥ 70 mm], estimated by binomial maximum likelihood on the test rows, with a Wald 95% interval.
    - The breakpoint is fixed at **70 mm** (the literature midpoint of ≈60–80 mm, [@morera2024ecoinf](../literature/notes/morera2024ecoinf.md) `[PR-SUPP]`, visual reading Fig. S2). It is not estimated.
- **Practical margin:** an odds ratio of 1.25 (β = log 1.25 ≈ 0.223) is the smallest step that counts as a threshold `[INF]`.
- **Preconditions,** checked before β is looked at:
    - at least 10% of test rows on each side of 70 mm;
    - at least 20 presence cell-weeks among the test rows.
    - If either fails, the outcome is `inconclusive (not testable)` and β is not reported as evidence.
- **Decision:**
    - **Supported:** the interval's lower bound is > 0 **and** β̂ ≥ 0.223.
    - **Not supported:** the interval's upper bound is < 0.223, i.e. a step of practical size is excluded.
    - **Inconclusive:** any other outcome.
- **Secondary, descriptive only (no decision):**
    - A profile of β over *b* ∈ {40, 50, …, 120} mm, keeping only breakpoints with ≥ 10% of rows on each side.
    - b̂, and whether the set of breakpoints within 3.84 deviance units of the minimum is contiguous and at most 40 mm wide.
- **Data versions:** the GBIF downloads and ERA5-Land files named in the table manifest when the test is run (ADR-0015). Their DOIs are recorded with the result.
- **Implementation:** the code will be written and checked against this text **before** the test seasons are loaded. It will refuse to run without an explicit final-evaluation flag.
- **Expected precision `[INF]`:**
    - In training, β at 70 mm had a standard error of 0.19 with 188 presence cell-weeks.
    - The test seasons hold 65 presence cell-weeks in all months, and fewer in October–December.
    - That gives an expected interval half-width of about 0.6–0.9 logit. "Supported" would need β̂ ≳ 0.7, and "not supported" β̂ ≲ −0.5.
    - So **`inconclusive` is the most likely outcome** unless the true step is large. We state this now so that the result is not read as a surprise.

## Results

To reproduce: `rovellons evaluate m1` (tunes the penalties), then `rovellons evaluate hypotheses`. H3 was run 2026-11-05 with the two tuned penalties only. Full output goes to `data/processed/hypothesis_tests.json`.

!!! note "History"
    First run 2026-11-05 with one shared λ = 100. Rerun the same day with the two tuned penalties of the ADR-0016 amendment. The tables give the current run. Where the first run differs, that is said explicitly.

### H1 `[DATA]`

| Lag block (days before the cutoff) | Lags covered | Contrast, 5th → 95th percentile (≈0 → ≈62 mm) | First run (λ = 100) |
|---|---|---|---|
| 1–7 | 2–14 days | +0.10 [−0.34, +0.55] | +0.17 |
| 8–14 | 9–21 days | **+0.61 [+0.16, +1.07]** | +0.71 |
| 15–21 | 16–28 days | +0.53 [+0.11, +0.94] | +0.56 |
| 22–28 | 23–35 days | **+0.68 [+0.26, +1.10]** | +0.70 |
| 29–35 | 30–42 days | +0.18 [−0.19, +0.55] | +0.25 |

- **Pre-registered rule: not-supported** in the current run. The largest positive contrast with an interval excluding 0 is block 22–28 (+0.68), which beats block 8–14 (+0.61) by 0.07. In the first run, block 8–14 led by 0.01, and the same rule said **supported**.
- **Also reported:** spatial-CV deviance, September–December. M1-H1 scores 0.3651 and M1 scores 0.3658, so splitting the 28 days into blocks improves prediction by 0.2%.
- **Reading `[INF]`:**
    - Blocks 8–14, 15–21 and 22–28 are indistinguishable: their differences, 0.01 to 0.15, are far inside their intervals of about ±0.43.
    - The rule's verdict flips between runs on noise. What the data show is stable across both runs: a **broad lag**, where rain 1–4 weeks before the response week raises the share and rain in the last week does not detectably do so.
    - A sharp 15–20-day lag is neither shown nor excluded.
- **Owner's decision (2026-11-05): H1 is `inconclusive`**, overriding the flipping rule (same reasoning as H14). Evidence recorded: a broad 1–4-week lag.
- **A sharper test** needs daily dates at record level, as the [weekly table](../data/weekly-table.md#known-limitations-inf) already notes. Its rule must require the 15–20-day lags to beat their neighbours by a margin.

### H3a `[DATA]`

Spatial CV, 10 folds, deviance per observer-day for weeks starting September–December.

| Form of the 28-day rain effect | Pooled deviance | Folds won against linear | against log | against hump | against spline |
|---|---|---|---|---|---|
| linear | 0.3686 | — | 3 | 2 | 2 |
| log | 0.3673 | 7 | — | 1 | 3 |
| **hump** | **0.3656** | **8** | **9** | — | 5 |
| spline (M1) | 0.3658 | 8 | 7 | 5 | — |

- **Pre-registered rule: supported — hump.** The hump beats linear in 8 of 10 folds and log in 9 of 10. It does not beat the spline (5 of 10).
- **Fitted on all training rows,** the hump is β_P = −0.025 (s.e. 0.009) and β_√P = +0.58 (s.e. 0.18). Its optimum is ≈136 mm in 28 days.
- **Fitted effect relative to 14 mm** (logit): +1.04 at 50 mm, +1.50 at 100 mm, +1.52 at 172 mm (95th percentile), +1.15 at 250 mm (beyond the 99th percentile, 223 mm).

**Reading `[INF]`:**

- **The share rises steeply up to ≈100 mm of rain in 28 days, then levels off.** The decline past the optimum lies in the top 5% of rows, so the curve is mostly *saturating*. A real decline above ≈170 mm is weakly supported.
- **The hump ties with the spline:** both describe the same shape, and the parametric form costs nothing in prediction.
- **Linear in mm** (the analogue of Bonet's exponential yield model) **and log fit worse.** The linear form misses the saturation. The log form saturates too slowly at the low end and never declines.
- **The ≈136 mm optimum is not a replication of Karavani's ≈125 mm,** despite the similar number. Theirs is monthly October rain against yield; ours is 28-day rain against the share.

### H3b `[DATA]`

- **Data:** 1,632 cell-weeks starting November–December, 81 with a presence. `p_oct` 10th–90th percentile: 39–220 mm.

| Quantity | Estimate [95% interval] |
|---|---|
| β, `p_oct` | +0.039 [+0.011, +0.066] |
| β, √`p_oct` | −0.79 [−1.35, −0.24] |
| Optimum P* | none: the signs are those of a U, not a hump |
| f(220 mm) − f(125 mm) | **+0.76 [+0.03, +1.49]** |

- **Fitted effect relative to 125 mm** (logit): +0.60 at 39 mm, +0.22 at 60 mm, −0.01 at 90 mm, +0.18 at 160 mm, +0.76 at 220 mm. The minimum is at ≈106 mm.
- **Spatial-CV deviance, November–December** (not used in the decision): 0.3490 for the H3b model and 0.3532 for M1, a 1.2% improvement.
- **Pre-registered rule: not supported.** The share still rises beyond 125 mm: the interval of the 220 − 125 mm contrast excludes 0.

**Reading `[INF]`:**

- **In November–December, the share is lowest after an October of ≈100 mm, and higher after both dry and very wet Octobers.** That is the opposite of Karavani's hump for yield.
- **The verdict is borderline:** the contrast's lower bound is +0.03. The rule had no margin on this path (a lesson below).
- **One possible reading within the estimand (ADR-0015):** after a dry October few other fungi fruit, so the *share* of rovellons rises even if rovellons themselves are scarce. This cannot be checked with presence-only data.
- **The H3b terms improve prediction (−1.2% deviance),** so October rain carries information for the late season that M1's rolling windows miss.

### H14 `[DATA]`

- **Data:** 3,345 cell-weeks starting October–December, 188 of them with a presence.

| Breakpoint *b* | Rows above *b* | Step β (logit), current run |
|---|---|---|
| 20 mm (b̂ in the current run) | 97.5% (the 85 rows below have no presence) | 16.5 [−4,057, +4,090]: separation, meaningless |
| **70 mm** (literature midpoint) | 63.2% | **−0.21 [−0.58, +0.15]** |
| 190 mm (b̂ in the first run) | 1.6% (54 rows, 7 with a presence) | +0.89 in the first run [+0.12, +1.67] |

- **Profile:** the deviance profile is flat. Every breakpoint lies within 4.6 deviance units of the minimum. The set within 3.84 is not contiguous: 20, 40, 50, 70, 80, 90, 110, 120, 160–200 mm.
- **Spatial-CV deviance, October–December:** M1-H14 at 70 mm scores 0.351233, and M1 scores 0.351227.
- **Pre-registered rule, current run: not-supported.** b̂ = 20 mm, where the step's interval includes 0.
- **Pre-registered rule, first run: supported.** b̂ = 190 mm, the "interval" 20–200 mm, and a CV tie.
- **Why both verdicts are degenerate:**
    1. b̂ falls on a separation artefact (20 mm) or on 1.6% of rows (190 mm).
    2. The profile interval spans the whole grid, so its overlap with 60–80 mm says nothing.
    3. "Not worse" is decided by a tie in the sixth decimal.

**Owner's decision (2026-11-05): H14 is `inconclusive`** (option A), overriding the pre-registered rule. A confirmatory test of a corrected rule is possible only on data not yet seen. The frozen test seasons 2023–2025 qualify, if the corrected rule is pre-registered before they are opened.

**Reading `[INF]`:**

- **No evidence of a 60–80 mm September step in this estimand.** At 70 mm the step is −0.21 [−0.58, +0.15].
- **This does not contradict [@morera2024ecoinf](../literature/notes/morera2024ecoinf.md):** their step is in annual yield, while ours is the share of fungal records. A threshold in rain that is common to all fungi would cancel in the share (ADR-0015).

### Lessons for later pre-registrations `[INF]`

- **Breakpoints:** require a minimum share of rows on each side of *b* (e.g. ≥ 10%), and a contiguous profile interval narrower than a stated width.
- **"Not worse":** state a margin, not a bare inequality.
- **"The largest" between noisy estimates:** require the target to beat the others by a stated margin, or by non-overlapping intervals. Otherwise the verdict flips with small model changes, as H1 did between the two runs.
- **Lags:** require the target blocks to beat the neighbouring blocks, not only the first one.
- **Every decision path needs a margin, including "not supported".** H3b turned on a lower bound of +0.03.
- **Inspect the fitted shape before naming it.** A "hump" form P + √P can be monotone, a hump or a U depending on the signs. H3a's hump is mostly saturating within the data, and H3b's is a U.
