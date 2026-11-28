# ADR-0012: H3 grid resolution 7

- **Status**: Accepted (owner, 2026-11-13)
- **Date**: 2026-10-24

"H3" in this ADR is the hexagonal grid, not hypothesis H3 of the [register](../modeling/hypotheses.md).

## Context

- [ADR-0007](0007-target-and-resolution.md) fixes the H3 grid as the spatial unit and leaves the resolution open (candidates 7 and 8).
- Plot data from the CTFC–UdL network are not expected. The response is GBIF presences against a target-group background ([validation](../modeling/validation.md)), so the cell size must match the **location error of GBIF records**, not the 10 × 10 m plots.
- Typical coordinate uncertainty of Catalan *Deliciosi* records is 700–707 m, the half-diagonal of a 1 km UTM square whose centroid is published [`docs/data/sources.md`](../data/sources.md) `[DATA]`.
- The base weather grid is ERA5-Land at 0.1° ([ADR-0013](0013-weather-base-source.md)). At 41.7° N that is ≈11.1 × 8.3 km ≈ 92 km² `[INF: 111.3 km × cos 41.7°]`.

Cell geometry (H3 v4 library, `average_hexagon_area`, `cell_area` at 41.7° N 1.8° E) `[INF]`. Cell counts: cells whose centroid lies inside the ICGC Catalonia polygon (1:50,000, v2r2 2026-01-20; area 32,104.6 km²) `[DATA]`:

| Res | Mean area (km²) | Mean edge (km) | Inradius (km) | Cells in Catalonia | Cells per ERA5-Land cell |
|---|---|---|---|---|---|
| 6 | 36.1 | 3.73 | 3.23 | 922 | ≈2.6 |
| **7** | **5.16** | **1.41** | **1.22** | **6,453** | **≈18** |
| 8 | 0.74 | 0.53 | 0.46 | 45,221 | ≈125 |

Misassignment of a 1 km-square centroid (true point uniform in the square, Monte Carlo \(n = 200{,}000\)): it falls in a different cell from the true point in **≈8% (res 6), ≈20% (res 7), ≈50% (res 8)** of cases `[INF]`.

## Decision

- All features and responses are aggregated to **H3 resolution 7**.
- Records whose coordinate uncertainty is clearly larger than a res-7 cell are excluded from presence counts; the threshold is a separate, documented filter (not fixed here).
- Res 6 and res 8 may be run as **sensitivity analyses**, never as the reported model.

## Consequences

- At res 8 half of the 1 km-grid records would be in the wrong cell, so res 7 is the finest resolution the presence data support `[INF]`.
- Weather is constant over ≈18 neighbouring cells; within-cell variation comes from static layers (forest map, LiDAR, terrain, soil), which must be aggregated to res 7 (mean, share or dominant class per variable).
- 6,453 cells × ≈1,550 ISO weeks (1997–2026) ≈ 10 M rows for the cell × week table: fits in memory as Parquet with a columnar engine `[INF]`.
- Station or radar rain (H10) would not change this choice: interpolated fields are still smoother than 1.4 km edges.
- If plot data ever arrive, plots are mapped to their res-7 cell; publication at res 7 also satisfies [ADR-0006](0006-restricted-data.md) (no plot-level locations).

## Alternatives considered

- **Res 8**: closer to the forest-stand scale, but half the presences would be misassigned and the table is 7× larger.
- **Res 6**: robust to location error, but a 36 km² cell mixes pine stands, crops and towns, which blurs the habitat covariates.
- **Square 1 km grid** aligned with UTM: matches the publishing grid of many records, but ADR-0007 already chose H3, and the web plans deck.gl `H3HexagonLayer` ([architecture](../architecture.md)).
