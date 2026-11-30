# ADR-0025: ICGC land-cover map 2024 as the forest mask

- **Status**: Accepted (owner, 2026-11-29)
- **Date**: 2026-11-28; checks run and implemented 2026-11-29

## Context

- **What the mask does.** [ADR-0023](0023-live-operation.md), decision 9, computes each cell's forest share from CORINE 2018 classes 312 and 313 on the 20 m basal-area grid.
    - Cells with a share of at least 0.10 are shown and ranked: 3,387 of 6,455 `[DATA]`.
    - The band thresholds are percentiles over those forest cells (decision 13).
    - The mask enters neither the M2 fit nor the area of applicability. Forecasts are computed for all 6,455 frozen cells, and the forest cells are selected only for the bundle and the bands (`frozen.forest_cells`, `bundle.py`) `[DATA]`.
- **CORINE's limits** ([sources](../data/sources.md)) `[INST]`:
    - minimum mapping unit 25 ha;
    - status 2018, so later fires and felling are missing.
- **The ICGC land-cover map of Catalonia** ([sources](../data/sources.md)) `[INST]`:

| Fact | Value |
|---|---|
| Resolution | 1 m raster; vector with a 500 m² minimum polygon (1:5,000) |
| Editions | 2009, 2018, 2019–2022, 2023 and 2024 |
| Coniferous forest | 221 dense (> 20% cover, > 50% conifers) and 225 open (5–20%) |
| Pines | **Not separated from fir.** CORINE 312 does not separate them either |
| Burns | Class 231 holds fires of ≤ 4 years; they are later reclassified |
| Method | Orthophoto interpretation with Sentinel-2 change detection and fire databases. Accuracy (81%) stated for 2009–2018 only |
| Licence and access | CC BY 4.0. No login. The 2024 GeoTIFF is 1,786,008,665 bytes (2026-11-28) `[DATA]`; there is also a WMS |
| The 2024 GeoTIFF | 267,243 × 259,209 px of 1 m, EPSG:25831, LZW, 256 px tiles, 0 = no data `[DATA]`. **A palette image: pixel values are 1–41, not the legend codes.** By colour (specification, Annex A), 221 is value 7, 225 is 11 and 231 is 17 `[DATA]` |
| Coverage | **Catalonia only.** 212 of the 6,455 study cells reach outside it, 20 of them by more than half `[DATA]` |

- **Why now:** the owner reviewed another public mushroom map on 2026-11-28. It uses the 2024 ICGC map for its forest fraction and leaves non-forest land blank at 100 m.
- **Pine species** would need another product:
    - the Mapa Forestal de España, listed in [sources](../data/sources.md) and not ingested;
    - or CREAF's MCSC-4 (2009), whose level 5 may separate pines (not confirmed).

## Decision

1. **Forest share from the ICGC 2024 edition.** Open conifer forest (225) counts (owner, 2026-11-28).
    - A cell's forest share is the area of classes 221 and 225 inside the cell, divided by the cell's own area (`h3.cell_area`).
    - **Border cells:** the part of a cell outside the ICGC map's coverage takes CORINE's share (hybrid share = ICGC forest area / cell area + uncovered fraction × CORINE share). Without it, a cell 91% outside Catalonia with 2 presence cell-weeks dropped out `[DATA]`.
    - The threshold `FOREST_MIN_SHARE = 0.10` is kept.
    - Burns (231) do not count as forest. A recently burnt cell therefore drops out until the ICGC reclassifies it.
    - Classes are found by their colour in the file's colour map, never by pixel value; the ingest stops if a colour is missing.
2. **Ingest and disk.**
    - Download the GeoTIFF (1.79 GB) and read it in windows.
    - Count classes on a 20 m subsample aligned with the basal-area grid (EPSG:25831), and write one row per cell.
    - Delete the download after the per-cell file is written and its SHA-256 recorded. The per-cell file and the 20 m sample of all classes stay (17 MB together); the sample also serves [ADR-0026](0026-forest-inside-the-hexagon.md).
3. **Re-freeze the cells and the bands.**
    - `cells.json` gets the new `forest_share`.
    - `freeze bands` runs again after a full `update`, as decision 13 requires after any change of forest cells, so the map's bands change.
    - The live files hold all 6,455 cells and are not touched.
4. **New editions:** a new ICGC edition is adopted only by the owner's decision, with the same steps.
5. **Pine species are not separated.** The Mapa Forestal de España would be added only if the checks showed a difference that species could explain, for example forest cells gained mostly in fir areas (owner left it to the agent, 2026-11-28). They do not (checks, below).
6. **Not part of this ADR:** drawing only the forest inside a hexagon. That is [ADR-0026](0026-forest-inside-the-hexagon.md).

### Checks (2026-11-29) `[DATA]`

**Setup:** the 2024 GeoTIFF (SHA-256 `6eb0eeb8…16598`) sampled at the 20 m basal-area grid's centres, the grid CORINE's share is counted on (`scripts/landcover/icgc_forest.py`); masks compared with the frozen cells and the weekly table (`scripts/landcover/icgc_compare.py`). The download was deleted afterwards; its provenance is in the data root (`processed/icgc_2024/provenance.json`).

**Forest cells (share ≥ 0.10) against CORINE's 3,387:**

| Mask | Forest cells | Kept | Gained | Lost |
|---|---|---|---|---|
| ICGC 221 + 225 | 3,860 | 3,304 | 556 | 83 |
| ICGC 221 only | 3,676 | 3,257 | 419 | 130 |
| **ICGC 221 + 225, hybrid at the border** (decision 1) | **3,872** | **3,313** | **559** | **74** |

- **Shares agree:** correlation 0.94 between the CORINE and ICGC shares over all cells; median share in CORINE's forest cells 0.40 (CORINE) and 0.38 (ICGC).
- **Burns:** 85 of CORINE's forest cells hold some class 231; in 4 it covers at least 10% of the cell (at most 18%).
- **Altitude, a proxy for fir:** gained cells lie lower than kept ones (median 402 against 600 m; above 1,500 m: 7.9% against 12.3%). Nothing suggests the gain is fir.

**Rovellon presences** (cell-weeks with `n_pres_obsdays > 0`):

| | All | In CORINE forest | In hybrid ICGC forest | Dropped | Added |
|---|---|---|---|---|---|
| Training seasons (≤ 2022) | 287 | 230 | 235 | 14 | 19 (11 cells) |
| Later seasons | 65 | 53 | 57 | 1 | 5 (4 cells) |

- **All dropped presences are in one cell,** `873944b95ffffff` in Osona (42.05 N, 2.07 E), 15 cell-weeks from 2014 to 2024. CORINE gives it 0.156 forest; the ICGC map, 0.079 of conifers, with mostly herbaceous crops and broadleaf forest. That is the two maps disagreeing about the cell, not a coverage gap.
- **Other thresholds** (hybrid share): 0.05 gives 4,426 forest cells and 261 training presence cell-weeks inside; 0.075 gives 4,128 and 251; 0.15 gives 3,382 and 209. The threshold stays 0.10: moving it to keep one cell would tune the display to the presences `[INF]`.

## Consequences

- **A more current, finer mask** that drops recent burns.
- **The bands change.** Forest cells go from 3,387 to 3,872, so `freeze bands` gives new thresholds.
- **One cell with repeated finds leaves the map** (Osona, above); 11 cells with training finds, and 4 with later finds, join it.
- **ICGC attribution** is added to the site and the manifest.
- **Transient disk use:** about 1.8 GB during the ingest.
- **No species gain:** like CORINE, the mask still mixes fir with pines.

## Alternatives considered

- **Keep CORINE 2018:** no work, but 25 ha units and no fires after 2018.
- **CORINE plus ICGC burns only:** fixes the fires, keeps the coarse units.
- **Mapa Forestal de España:** dominant pine species at 1:25,000. Catalan revision dates are not confirmed, and it is not ingested.
- **CREAF MCSC-4 (2009):** possibly pine species, but the 2009 status misses later fires and felling.
- **The ICGC WMS instead of the download:** it serves images, not class values.

## Owner's choices (2026-11-28)

1. **Open conifer forest (225) counts** as forest, with dense forest (221).
2. **Pine species:** left to the agent. No separate step now; decision 5 says when it would be needed.

The owner accepted the ADR on 2026-11-29, including the border rule of decision 1, which the checks added.

## Implementation (2026-11-29) `[DATA]`

| Step | Command and result |
|---|---|
| Ingest | `rovellons ingest icgc` downloads the GeoTIFF; `rovellons build icgc-forest` (`landcover.py`) samples it at 20 m, finds the classes by colour, writes `processed/h3r7_icgc_forest.parquet`, the 20 m sample `processed/icgc_classes_20m.npz` and `processed/icgc_forest.provenance.json`, and deletes the download. With the sample present it reads neither the network nor the map. The per-cell file equals the checks' file |
| Cells | `rovellons freeze cells` rewrites only the forest share of `cells.json` and refuses other cells or `clim_tmax`: forest cells 3,387 → 3,872 (3,313 kept, 559 gained, 74 lost) |
| Bands | `rovellons freeze bands`: 135, 274, 482 and 839 (were 144, 293, 513 and 870) |
| Attribution | The bundle manifest and the site credit the ICGC land-cover map, and CORINE outside Catalonia |

- **Next cloud `update` is a full run** `[INF]`: the hindcast store's provenance includes the SHA-256 of `cells.json` (`update._provenance`), so the changed file triggers a full rebuild of the hindcast and the push baseline ([ADR-0023](0023-live-operation.md) decision 14). The predictions do not change, since they cover every cell; the bundle changes because its cells and bands do.
