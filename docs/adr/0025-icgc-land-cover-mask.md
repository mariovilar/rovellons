# ADR-0025: ICGC land-cover map 2024 as the forest mask

- **Status**: Proposed
- **Date**: 2026-11-28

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

- **Why now:** the owner reviewed another public mushroom map on 2026-11-28. It uses the 2024 ICGC map for its forest fraction and leaves non-forest land blank at 100 m.
- **Pine species** would need another product:
    - the Mapa Forestal de España, listed in [sources](../data/sources.md) and not ingested;
    - or CREAF's MCSC-4 (2009), whose level 5 may separate pines (not confirmed).

## Decision (proposed)

1. **Forest share from the ICGC 2024 edition.** Open conifer forest (225) counts (owner, 2026-11-28).
    - A cell's forest share is the area of classes 221 and 225 inside the cell, divided by the cell's own area (`h3.cell_area`).
    - The threshold `FOREST_MIN_SHARE = 0.10` is kept.
    - Burns (231) do not count as forest. A recently burnt cell therefore drops out until the ICGC reclassifies it.
2. **Ingest and disk.**
    - Download the GeoTIFF (1.79 GB) and read it in windows.
    - Count classes on a 20 m subsample aligned with the basal-area grid (EPSG:25831), and write one row per cell.
    - Delete the download after the per-cell file is written and its SHA-256 recorded. Only the per-cell file, which is small, stays.
3. **Re-freeze the cells and the bands.**
    - `cells.json` gets the new `forest_share`.
    - `freeze bands` runs again after a full `update`, as decision 13 requires after any change of forest cells, so the map's bands change.
    - The live files hold all 6,455 cells and are not touched.
4. **New editions:** a new ICGC edition is adopted only by the owner's decision, with the same steps.
5. **Pine species are not separated.** The Mapa Forestal de España is added only if the checks below show a difference that species could explain, for example forest cells gained mostly in fir areas (owner left it to the agent, 2026-11-28) `[INF]`.
6. **Not part of this ADR:** drawing non-forest land blank inside a hexagon at a finer scale. That is a web decision, and the WMS could serve it.

### Before acceptance

- **Compare the two masks:** report the forest cells kept, gained and lost.
- **Training presences:** check the training presence cell-weeks that fall outside the new mask. A mask that hides cells with finds would be a warning.

## Consequences

- **A more current, finer mask** that drops recent burns.
- **The bands change.** The forest-cell count changes too; it is unknown until the run.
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

The ADR stays Proposed until the checks under "Before acceptance" are done.
