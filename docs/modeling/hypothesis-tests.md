# Hypothesis tests on M1

Tests of register entries ([hypotheses](hypotheses.md)) built as models nested on M1 ([ADR-0016](../adr/0016-first-model.md), [M1](m1.md)).

- **Pre-registration:** each test's specification and decision rules were committed **before** the test was run. The results sections were added afterwards. The specification is our own design `[INF]`: ADR-0005 asks for a test plan, not for these thresholds.
- **Data:** training seasons only (≤ 2022), cell-weeks with fungal effort, the binomial share of ADR-0015.
- **Settings:** λ = 100 (M1's tuned value) for every smooth.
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
