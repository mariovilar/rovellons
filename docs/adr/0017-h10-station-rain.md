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
| ROCIO_IBEB (AEMET) | Optimal interpolation from a zero first guess, with orographic anisotropy, on a ≈5 km grid. About 2,300 selected non-automatic stations in v1 (3,236 in v2). Files cover 1951–2022 | [@peral2017aemet](../literature/notes/peral2017aemet.md) `[THESIS]`; AEMET download page `[DATA]` |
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
3. **Elevation:** the ICGC 15 × 15 m terrain model, aggregated to each H3 cell (mean, and centroid height) and sampled at the stations. Station altitudes in the XEMA and AEMET metadata are checked against it. Only the aggregated values are kept (3 GB budget).
4. **Common period:** training seasons up to 31 December 2022 (ROCIO_IBEB ends then). Rows whose 35-day windows reach 2023 are left out of the H10 comparison. The test seasons are not touched.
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

## Alternatives considered

- **Running `meteoland` itself for arm B:** that would make the pipeline depend on `reference/`, against ADR-0010.
- **Using only ROCIO_IBEB:** cheaper. But it excludes automatic stations, and XEMA is by name an automatic network (*Xarxa d'Estacions Meteorològiques Automàtiques*), so ROCIO very likely leaves out XEMA `[INF]`. Its network also thins after the mid-1990s, which is our period. The owner prefers building our own when it can be better.
- **Radar:** H10 names it. Access and period not checked; deferred.
