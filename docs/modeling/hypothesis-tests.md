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

## Results (run 2026-11-05)

To reproduce: `rovellons build folds`, then `rovellons evaluate hypotheses`. Full output goes to `data/processed/hypothesis_tests.json`.

### H1 `[DATA]`

| Lag block (days before the cutoff) | Lags covered | Contrast, 5th → 95th percentile (≈0 → ≈62 mm) |
|---|---|---|
| 1–7 | 2–14 days | +0.17 [−0.27, +0.62] |
| 8–14 | 9–21 days | **+0.71 [+0.25, +1.16]** |
| 15–21 | 16–28 days | +0.56 [+0.14, +0.97] |
| 22–28 | 23–35 days | +0.70 [+0.28, +1.12] |
| 29–35 | 30–42 days | +0.25 [−0.12, +0.62] |

- **Pre-registered rule: supported.** The largest positive contrast is block 8–14, its interval excludes 0, and block 1–7 is smaller.
- **Also reported:** spatial-CV deviance, September–December. M1-H1 scores 0.3674 and M1 scores 0.3684, so splitting the 28 days into blocks improves prediction by 0.3%.
- **Caveat `[INF]`:** blocks 8–14, 15–21 and 22–28 are indistinguishable (+0.71, +0.56, +0.70, with overlapping intervals).
    - The data support a **broad lag**: rain 1–4 weeks before the response week matters, and rain in the last week does not detectably matter.
    - They do not support a sharp 15–20-day lag.
    - The rule was too weak: it did not require the 15–20-day blocks to beat the later blocks. A sharper test needs daily dates at record level, as the [weekly table](../data/weekly-table.md#known-limitations-inf) already notes.

### H14 `[DATA]`

- **Data:** 3,345 cell-weeks starting October–December, 188 of them with a presence.

| Breakpoint *b* | Rows above *b* | Step β (logit) |
|---|---|---|
| 20 mm | 97.5% (the 85 rows below have no presence) | 16.6 [−4,121, +4,154]: separation, meaningless |
| **70 mm** (literature midpoint) | 63.2% | **−0.21 [−0.58, +0.15]** |
| 190 mm (b̂, lowest deviance) | 1.6% (54 rows, 7 with a presence) | +0.89 [+0.12, +1.67] |

- **Profile:** the deviance profile is flat. Every breakpoint lies within 5 deviance units of the minimum. The set within 3.84 is not contiguous: 20, 40, 50, 70, 80, 90, 110, 120, 160–200 mm.
- **Spatial-CV deviance, October–December:** M1-H14 at 70 mm scores 0.351290, and M1 scores 0.351293.
- **Pre-registered rule: supported.** β > 0 is clear at b̂; the "interval" 20–200 mm overlaps 60–80 mm; the CV deviance at 70 mm is not worse than M1's.

**Deviation from the pre-registration: we report H14 as `inconclusive`, not `supported`.** Each condition of the rule holds only in a degenerate way:

1. b̂ = 190 mm rests on 54 cell-weeks (1.6% of rows) in the tail.
2. The profile interval spans the whole grid, so its overlap with 60–80 mm says nothing.
3. "Not worse" holds through a tie in the sixth decimal.

At the literature threshold itself (70 mm), the step is null: −0.21 [−0.58, +0.15]. This is a defect of our rule, found after seeing the result, and we state it as such. The owner decides the final status.

**Reading `[INF]`:**

- **No evidence of a 60–80 mm September step in this estimand.** It does not contradict [@morera2024ecoinf](../literature/notes/morera2024ecoinf.md): their step is in annual yield, while ours is the share of fungal records. A threshold in rain that is common to all fungi would cancel in the share (ADR-0015).

### Smoothing caveat (added after the `mgcv` cross-check) `[INF]`

Both tests use `pygam` with one shared λ = 100. The [`mgcv` cross-check of M1](m1.md#cross-check-with-mgcv-adr-0010) shows that this λ over-smooths the week × climate term, and that the M1 rain effect weakens with per-term REML smoothing. The H1 block contrasts may shrink in the same way. A rerun is due once the smoothing of M1 is settled.

### Lessons for later pre-registrations `[INF]`

- **Breakpoints:** require a minimum share of rows on each side of *b* (e.g. ≥ 10%), and a contiguous profile interval narrower than a stated width.
- **"Not worse":** state a margin, not a bare inequality.
- **Lags:** require the target blocks to beat the neighbouring blocks, not only the first one.
