# ADR-0017: Station-based rain for H10

- **Status**: Accepted (owner, 2026-11-13)
- **Date**: 2026-11-06

## Context

- **H10:** station rain beats reanalysis rain ([hypotheses](../modeling/hypotheses.md)). [ADR-0013](0013-weather-base-source.md) keeps Meteocat (and AEMET) for this test only.
- **How station rain reaches the cells:** M1 uses ERA5-Land rain at ≈9 km. Testing H10 needs station rain carried to every H3 cell. The owner ruled out the nearest station (2026-11-06) and asked for the best method, preferring to build our own over adopting an existing product just because it exists.
- **Stations already ingested** ([sources](../data/sources.md)) `[DATA]`:
    - Meteocat XEMA daily rain: 90 stations in 1997, 143 in 2000, ≈188 since 2018.
    - AEMET daily climatology: 87 Catalan stations.
- **Methods considered:**

| Method | What it is | Evidence |
|---|---|---|
| Daymet / `meteoland` | A truncated Gaussian filter whose radius adapts to station density, with topographic effects. `meteoland` is the R implementation, validated on Catalan stations. Morera et al. used it with SMC + AEMET at 1 km | [@thornton1997jhydrol](../literature/notes/thornton1997jhydrol.md) `[PR-FT]`; [@decaceres2018envsoft](../literature/notes/decaceres2018envsoft.md) `[PR-ABS]`; [@morera2024ecoinf](../literature/notes/morera2024ecoinf.md) `[PR-FT]` |
| ROCIO_IBEB (AEMET) | Optimal interpolation from a zero first guess, with orographic anisotropy, on a ≈5 km grid. v1: about 2,300 selected non-automatic stations. v2: "all available observations" of AEMET's database (3,236 rain gauges). Files cover 1951–2022 | [@peral2017aemet](../literature/notes/peral2017aemet.md) `[THESIS]`; AEMET download page `[DATA]` |
| Inverse-distance weighting | No terrain term. It smooths storms, which is the very advantage H10 credits stations with | rejected `[INF]` |
| Nearest station | Ruled out by the owner | — |

- **Licences:**
    - `meteoland` is GPL; this repository is MIT. Porting its source would make our code a derivative work. Implementing the published method and using the R package only as a black box for checking avoids that `[INF]`.
    - ICGC's 15 × 15 m terrain model is CC BY 4.0 ([ICGC](https://www.icgc.cat/en/Data-and-products/Bessons-digitals-Elevacions/15x15-m-Terrain-elevation-model)) `[INST]`.

## Decision

1. **Four rain arms,** all at H3 res 7, compared on the same M1:

| Arm | Rain input |
|---|---|
| A | ERA5-Land (current M1) |
| B | **Own interpolation** of XEMA + AEMET daily rain: the Daymet method as documented by `meteoland` ([@decaceres2023meteolandbook](../literature/notes/decaceres2023meteolandbook.md)), implemented in Python. That means the radius per point and day, separate weights for occurrence and amount, and the elevation regression on the normalised difference. Parameters start at `meteoland`'s defaults and are then calibrated by leave-one-out on Catalan stations. Checked against `meteoland` in `reference/` (ADR-0010), with its `interpolator_calibration` and `interpolation_cross_validation` |
| C | ERA5-Land corrected by stations: station − ERA5 residuals interpolated with arm B's method and added to ERA5 |
| D | ROCIO_IBEB v2 (AEMET), external reference |

2. **Sources:** the Daymet method ([@thornton1997jhydrol](../literature/notes/thornton1997jhydrol.md) `[PR-FT]`) and `meteoland`'s documentation ([@decaceres2023meteolandbook](../literature/notes/decaceres2023meteolandbook.md) `[INST]`), both read 2026-11-06. Nothing comes from memory or from the GPL source.
    - Two documentation inconsistencies are checked against the package's behaviour before coding: the direction of the \(\text{POP}_\text{crit}\) test in the book, and \(f_\text{max}\) (0.95 in the book, 0.6 in the package).
    - **Check against `meteoland` 2.2.8, run 2026-11-06** (`reference/interp/meteoland_check.R [utm|wgs84]`, `rovellons evaluate interp-check`) `[DATA]`. Data: `meteoland`'s own example, 189 XEMA stations, April 2022.
        - **Source code read** (owner's decision, 2026-11-06), to explain differences from its documentation. Nothing is copied: the differences are re-implemented as options of `interp.Params`, and `Params.meteoland()` sets them all.

        | Point | Documentation | `meteoland` 2.2.8 code |
        |---|---|---|
        | \(\text{POP}_\text{crit}\) test | book: wet if \(\text{POP} < \text{POP}_\text{crit}\) | wet if \(\text{POP} \ge \text{POP}_\text{crit}\) (as Thornton); the book misprints it |
        | Weights in the amount mean | \(W_o\) (book §3.5) | \(W_r\) (the amount weights, \(N = 20\)) |
        | Pairs in the regression | not stated | every pair of the day's stations, dry ones included |
        | Temporal smoothing | 5-day window (Thornton: tapered) | ±5 days (11), equal weights on wet days |
        | Regression formula | weighted least squares | means from \(\sum(W\cdot x)/n\) with \(n\) the number of all pairs, variance from normalised weights: not standard least squares |
        | Distances | metres | planar in the coordinates' units, while the initial radius is in metres |

        - **Trap: data in degrees.** With station data in degrees (WGS 84), as in the package's own example, every station falls inside the radius with almost equal weight, and the interpolation becomes a regional mean. In this case, leave-one-out daily MAE is 1.76 mm and \(r = 0.59\). Projected to ETRS89 / UTM 31N: 0.70 mm and \(r = 0.93\).
        - **Replication:** `Params.meteoland()` with the package's planar distances reproduces it.
            - Without elevation correction: exactly, MAE 0.000 mm, \(r = 1.000\), in both coordinate systems.
            - With it: MAE 0.012 mm, \(r = 0.9997\) (UTM).
        - **Leave-one-out skill, UTM, defaults:**

        | Implementation | Daily MAE (mm) | Bias (mm) | \(r\) | Wet-day agreement (≥ 1 mm) |
        |---|---|---|---|---|
        | `meteoland` | 0.70 | +0.01 | 0.93 | 0.96 |
        | Ours, documented method, unique pairs | 0.79 | +0.13 | 0.90 | 0.96 |
        | Ours, documented method, ordered pairs | 0.67 | +0.01 | 0.92 | 0.96 |

        - A single month and no twin stations (the nearest are 1.8 km apart), so the ranking is indicative only `[INF]`.
    - **Arm B:** our implementation. Its options (the documented method, `meteoland`'s variants) and parameters are chosen by leave-one-out on XEMA before H10b, as pre-registered. It is run in metres (UTM 31N).
    - **Calibration rules (fixed 2026-11-06, before running):**
        - **Days:** a fixed sample of 600 days from 1996-08-01 to 2022-12-31, 50 per stratum of season (DJF, MAM, JJA, SON) × period (1996–2004, 2005–2013, 2014–2022), seed 0.
        - **Leave-one-out:** every XEMA station that reports that day is predicted from all the others. Its own distance is set to infinity, so it drops out of the radius, the weights and the regression pairs.
        - **Stage 1, occurrence:** \(N_\text{event} \in \{3, 5, 10, 20\} \times \alpha_\text{event} \in \{2, 5, 8\}\), \(\text{POP}_\text{crit}\) 0.5. Chosen by the share of station-days whose wet (> 0 mm) or dry state is right. Ties go to the smaller \(N\).
        - **Stage 2, amount**, with stage 1's choice:
            - variants: documented with unique pairs; documented with ordered pairs; `meteoland`'s code; `meteoland`'s code with weighted least squares and ordered pairs;
            - grid: \(N_\text{amount} \in \{10, 20, 30\} \times \alpha_\text{amount} \in \{2, 5, 8\} \times f_\text{max} \in \{0.6, 0.95\}\);
            - chosen by daily MAE (mm) over all station-days. Ties within 0.5% go to the variant listed first, then to the defaults.
        - **Fixed after this:** the choice is fixed for arms B, B′ and C and for H10b. Arm B′ (XEMA + AEMET) and arm C use the same parameters.
        - **Deviation, added 2026-11-06 after the first run, before any use:** the first run chose values at the edges of the grids (\(N_\text{event}\) 20, \(N_\text{amount}\) 30, \(\alpha_\text{amount}\) 2). Following the [lessons](../modeling/lessons.md), each grid is extended one step beyond every edge reached, and the stage is rerun. This repeats until no choice sits on an edge, for at most two extensions:
            - \(N_\text{event}\) {20, 30, 40};
            - \(N_\text{amount}\) {30, 40, 60};
            - \(\alpha_\text{amount}\) {0.5, 1, 2}.
            - A second extension, if needed: \(N_\text{event}\) {60, 80}, \(N_\text{amount}\) {90, 120}, \(\alpha_\text{amount}\) {0.25}; \(\alpha_\text{event}\) {1, 10} and then {0.5, 15} if it reaches an edge.
            - The other values and the tie rules are unchanged. The calibration uses station rain only, never the response.
        - **Result (2026-11-06, `rovellons evaluate armb-calibration`, 230 XEMA stations, 600 days)** `[DATA]`:

        | Round | Occurrence: \(N_\text{event}\), \(\alpha_\text{event}\) (share right) | Amount: \(N_\text{amount}\), \(\alpha_\text{amount}\), \(f_\text{max}\) | LOO daily MAE (mm) |
        |---|---|---|---|
        | 1 (grids as fixed) | 20, 5 (0.8993) | 30, 2, 0.6 | 0.834 |
        | 2 (first extension) | 30, 8 (0.8994) | 60, 5, 0.6 | 0.830 |
        | 3 (second extension) | 30, 8 (0.8994) | **90, 8, 0.6** | **0.830** |

            - **Fixed for arms B, B′, C and H10b:** documented method with ordered pairs; \(N_\text{event}\) 30, \(\alpha_\text{event}\) 8, \(\text{POP}_\text{crit}\) 0.5; \(N_\text{amount}\) 90, \(\alpha_\text{amount}\) 8, \(f_\text{max}\) 0.6; St 5 (tapered); initial radius 140 km, 3 iterations. Stored in `data/processed/h10_armb_calibration.json`.
            - **Still on an edge after the two allowed extensions:** \(\alpha_\text{amount}\) (8, top of its grid) and \(f_\text{max}\) (0.6, the lower of the two values tried). The rule stops here. From round 1 to round 3 the MAE fell by only 0.5%, so the optimum is flat and a further step is unlikely to matter `[INF]`.
            - The documented method with ordered pairs won in every round.
3. **Elevation:** the ICGC 15 × 15 m terrain model, read at 90 m through ICGC's WCS (nearest neighbour; 12 MB). It is aggregated to each H3 cell (mean, and centroid height) and sampled at the stations.
    - Done 2026-11-06 `[DATA]`: recorded station altitudes match it with a median |difference| of 1.5 m (XEMA) and 1.9 m (AEMET), and none differs by more than 100 m. No station relocation is needed, unlike in [@thornton1997jhydrol](../literature/notes/thornton1997jhydrol.md) (p. 226).
4. **Common period:** training seasons up to 31 December 2022 (ROCIO_IBEB ends then).
    - **Day boundaries differ** (`rovellons evaluate day-alignment`, 2026-11-06) `[DATA]`. Each series was correlated with ERA5-Land day \(D\) and with the mix \(17/24\cdot D + 7/24\cdot D+1\) (≈ a 07–07 UTC day):

    | Series | Behaves as | Median \(r\) with \(D\) / with the mix | Series where the mix beats \(D\) |
    |---|---|---|---|
    | ERA5-Land | 00–24 UTC (ADR-0013) | — | — |
    | XEMA (229 stations) | **00–24 UTC** | 0.688 / 0.666 | 2% |
    | AEMET (79 stations) | **07–07 UTC** (pluviometric day, also stated by AEMET `[INST]`) | 0.604 / 0.637 | 100% |
    | ROCIO_IBEB (405 points) | **07–07 UTC** | 0.683 / 0.721 | 100% |

    - Daily comparisons pair only series with the same day; the others are compared on weekly totals, which absorb a 7-hour shift `[INF]`.
    - **Owner's decision (2026-11-06): arms B and C use XEMA stations only** (00–24 UTC, the same days as ERA5-Land). A variant B′ interpolates XEMA + AEMET together, as a sensitivity analysis: it shows whether the extra stations, mostly in the early years, outweigh the mismatch of days. Mixing 00–24 and 07–07 UTC stations in one daily surface would smear a night-time storm across two days, and AEMET's daily data cannot be moved to UTC days without sub-daily data. Rows whose 35-day windows reach 2023 are left out of the H10 comparison. The test seasons are not touched.
5. **Evaluation,** pre-registered before running, as in the [hypothesis tests](../modeling/hypothesis-tests.md):
    1. **Rain accuracy:** leave-station-out daily rain error (RMSE, bias, wet-day hit rate) of arms B, C and D against held-out stations. Arm A is scored at the same stations.
    2. **Model skill:** M1 with each arm's rain features; spatial-CV deviance, September–December. A paired fold rule with margins, following the [lessons](../modeling/lessons.md).
6. **Data layout:** per-arm daily rain at cell level in `data/processed/rain_arm_<arm>.nc` (date × cell, mm, zlib). The weekly rain features are rebuilt per arm with the same definitions as the [weekly table](../data/weekly-table.md).
7. **Outcome and owner's decision (2026-11-06):** H10 is supported at the threshold. Arm B beats ERA5-Land in 8 of 10 folds with 1.14% lower deviance ([H10b](../modeling/hypothesis-tests.md#h10b-the-verdict-data)).
    - **ERA5-Land stays the rain source of M1** (ADR-0013 and ADR-0016 unchanged). Later models kept it too, until M2 ([ADR-0021](0021-m2-station-rain.md), below).
    - **Why `[INF]`:**
        - the gain is about 1% and rests on the minimum fold count;
        - arm B amplifies extremes through the elevation factor;
        - each build takes about 46 min;
        - operational use would need XEMA data up to the forecast week.
    - **Arm B is kept as the documented alternative**, with its code, calibration and built files. Revisit it if the model's rain terms gain weight or a later test needs local rain.
    - **2026-11-10:** [ADR-0021](0021-m2-station-rain.md) takes the arm-B method, on XEMA alone, as M2's rain, and keeps ERA5-Land rain in the frozen M1.

## Consequences

- **New inputs:** the ICGC terrain model (aggregated) and ROCIO_IBEB v2 (subset to Catalonia; ≈220 MB compressed before subsetting).
- **Weekly rain per cell:** arms B–D give cell-level rain, whereas ERA5 gives one value per ≈18 cells. The weekly rain features of those arms are computed per cell.
- **Stations close in on themselves:** arm B uses the same stations that score arm A. The leave-station-out design keeps each held-out station out of the interpolation that scores it.
- **Network changes:** the XEMA network doubles from 1997 to 2018. Arm B's quality changes over time, so errors are reported by period.
- **`meteoland` in `reference/`** brings `sf`/`stars`, which with Homebrew R need GDAL, GEOS and PROJ.
- **Other EMF-CREAF packages** are assessed in [EMF-CREAF packages](../data/emf-creaf-tools.md).
- **Arm D may not be independent of XEMA:** ROCIO v2 uses all of AEMET's observations, and whether those include Meteocat's is unknown. A data diagnostic was inconclusive ([H10a](../modeling/hypothesis-tests.md#h10a-all-arms-data)). The owner decided not to ask AEMET (2026-11-07): we work with what we have, and the caveat stays attached to D.
- **Arms built (2026-11-06, `rovellons build rain-arm --arm B|Bp|C`)** `[DATA]`: daily rain for 6,455 H3 cells, 1996-08-01 to 2022-12-31 (9,649 consecutive days, no missing values), in `data/processed/rain_arm_<arm>.nc`. Mean annual rain over the cells: 650 mm (B), 645 mm (B′), 666 mm (C). Build time: about 46 min (B), 49 min (B′), 6 min (C).
- **The elevation factor amplifies extremes** `[DATA]`: \((1 + f)/(1 - f)\) reaches ×4 at \(f_\text{max}\) 0.6. The highest daily value at any XEMA station in the period is 336 mm. Arm B's maximum is 647 mm, in one cell on 23 October 2000. Arm B has 78 cell-days above 300 mm, on 2 days. The XEMA stations have 2 station-days above 300 mm. These values follow from the calibrated method and are kept, as pre-registered. They enter only a few weekly windows `[INF]`.

## Alternatives considered

- **Running `meteoland` itself for arm B:** that would make the pipeline depend on `reference/`, against ADR-0010.
- **Using only ROCIO_IBEB:** cheaper. But it draws on AEMET's database only, so it very likely leaves out Meteocat's XEMA, the densest Catalan network `[INF]`. It ends in 2022. The owner prefers building our own when it can be better.
    - Corrected 2026-11-06: an earlier version of this ADR said ROCIO excludes automatic stations. That holds for v1; v2, the version we use, uses all AEMET observations.
- **Radar:** H10 names it. Access and period not checked; deferred.
