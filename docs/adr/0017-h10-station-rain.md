# ADR-0017: Station-based rain for H10

- **Status**: Proposed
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

## Decision (proposed)

1. **Four rain arms,** all at H3 res 7, compared on the same M1:

| Arm | Rain input |
|---|---|
| A | ERA5-Land (current M1) |
| B | **Own interpolation** of XEMA + AEMET daily rain: the Daymet method as documented by `meteoland` ([@decaceres2023meteolandbook](../literature/notes/decaceres2023meteolandbook.md)), implemented in Python. That means the radius per point and day, separate weights for occurrence and amount, and the elevation regression on the normalised difference. Parameters start at `meteoland`'s defaults and are then calibrated by leave-one-out on Catalan stations. Checked against `meteoland` in `reference/` (ADR-0010), with its `interpolator_calibration` and `interpolation_cross_validation` |
| C | ERA5-Land corrected by stations: station − ERA5 residuals interpolated with arm B's method and added to ERA5 |
| D | ROCIO_IBEB v2 (AEMET), external reference |

2. **Sources:** the Daymet method ([@thornton1997jhydrol](../literature/notes/thornton1997jhydrol.md) `[PR-FT]`) and `meteoland`'s documentation ([@decaceres2023meteolandbook](../literature/notes/decaceres2023meteolandbook.md) `[INST]`), both read 2026-11-06. Nothing comes from memory or from the GPL source.
    - Two documentation inconsistencies are checked against the package's behaviour before coding: the direction of the POPcrit test in the book, and f_max (0.95 in the book, 0.6 in the package).
    - **Check against `meteoland` 2.2.8, run 2026-11-06** (`reference/interp/meteoland_check.R`, `rovellons evaluate interp-check`) `[DATA]`. Data: `meteoland`'s own example, 189 XEMA stations, April 2022. The interpolator replaces the initial radius of 140 km by the stations' mean distance, 104.9 km, and the comparison uses the same.
        - **POPcrit direction:** the occurrence rule "wet if POP ≥ POPcrit" agrees with `meteoland` on 88.8% of point-days, the reverse rule on 11.2%. The book's "<" is a misprint, and Thornton's direction is the package's.
        - **Not a replica:** with the elevation correction switched off, our weighted mean correlates only 0.61 with `meteoland`'s. Ours concentrates the occurrence weights on ≈4 stations (N = 5), while `meteoland` behaves as if its radius were much wider: a fixed 140 km radius in ours matches it better (r = 0.82). The cause is not documented, and the source code is not read (licence).
        - **Leave-one-out skill**, same data and defaults:

        | Implementation | Daily MAE (mm) | Bias (mm) | r | Wet-day agreement (≥ 1 mm) |
        |---|---|---|---|---|
        | `meteoland` (`interpolation_cross_validation`) | 1.76 | +0.11 | 0.59 | 0.90 |
        | Ours, unique pairs (as Thornton) | 0.79 | +0.13 | 0.90 | 0.96 |
        | Ours, ordered pairs (β₀ = 0) | 0.67 | +0.01 | 0.92 | 0.96 |

        - No leak: the nearest stations are 1.8 km apart, and no station has a twin.
        - The sample is a single month, so the ranking is indicative only `[INF]`.
    - **Consequence (owner to confirm):** arm B is *our* Daymet-method interpolation, not a replica of `meteoland`. It uses ordered pairs, which give the lower error and remove the arbitrary intercept of unique pairs, and parameters calibrated by leave-one-out on XEMA. `meteoland` stays the external reference it was checked against.
3. **Elevation:** the ICGC 15 × 15 m terrain model, read at 90 m through ICGC's WCS (nearest neighbour; 12 MB). It is aggregated to each H3 cell (mean, and centroid height) and sampled at the stations.
    - Done 2026-11-06 `[DATA]`: recorded station altitudes match it with a median |difference| of 1.5 m (XEMA) and 1.9 m (AEMET), and none differs by more than 100 m. No station relocation is needed, unlike in [@thornton1997jhydrol](../literature/notes/thornton1997jhydrol.md) (p. 226).
4. **Common period:** training seasons up to 31 December 2022 (ROCIO_IBEB ends then).
    - **Day boundaries differ** (`rovellons evaluate day-alignment`, 2026-11-06) `[DATA]`. Each series was correlated with ERA5-Land day D and with the mix 17/24·D + 7/24·D+1 (≈ a 07–07 UTC day):

    | Series | Behaves as | Median r with D / with the mix | Series where the mix beats D |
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
6. **Data layout:** per-arm daily rain at cell level in `data/processed/rain_<arm>.parquet`. The weekly rain features are rebuilt per arm with the same definitions as the [weekly table](../data/weekly-table.md).

## Consequences

- **New inputs:** the ICGC terrain model (aggregated) and ROCIO_IBEB v2 (subset to Catalonia; ≈220 MB compressed before subsetting).
- **Weekly rain per cell:** arms B–D give cell-level rain, whereas ERA5 gives one value per ≈18 cells. The weekly rain features of those arms are computed per cell.
- **Stations close in on themselves:** arm B uses the same stations that score arm A. The leave-station-out design keeps each held-out station out of the interpolation that scores it.
- **Network changes:** the XEMA network doubles from 1997 to 2018. Arm B's quality changes over time, so errors are reported by period.
- **`meteoland` in `reference/`** brings `sf`/`stars`, which with Homebrew R need GDAL, GEOS and PROJ.
- **Other EMF-CREAF packages** are assessed in [EMF-CREAF packages](../data/emf-creaf-tools.md).
- **Arm D may not be independent of XEMA:** ROCIO v2 uses all of AEMET's observations, and whether those include Meteocat's is unknown. A data diagnostic was inconclusive ([H10a](../modeling/hypothesis-tests.md#h10a-arms-a-and-d-data)). AEMET should be asked.

## Alternatives considered

- **Running `meteoland` itself for arm B:** that would make the pipeline depend on `reference/`, against ADR-0010.
- **Using only ROCIO_IBEB:** cheaper. But it draws on AEMET's database only, so it very likely leaves out Meteocat's XEMA, the densest Catalan network `[INF]`. It ends in 2022. The owner prefers building our own when it can be better.
    - Corrected 2026-11-06: an earlier version of this ADR said ROCIO excludes automatic stations. That holds for v1; v2, the version we use, uses all AEMET observations.
- **Radar:** H10 names it. Access and period not checked; deferred.
