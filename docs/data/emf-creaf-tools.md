# EMF-CREAF packages: what they offer this project

The Ecosystem Modelling Facility of CREAF maintains four R packages built around Catalan data. The owner pointed to them on 2026-11-06. This page records what each does, according to its documentation (read 2026-11-06), and where it could fit our stack.

**Licence constraint:** our repository is MIT. A GPL package can be *used* (in `reference/`, ADR-0010) and its *documented method* reimplemented. Its source code must not be translated into ours `[INF]`.

| Package | What it does (documentation) | Licence | Where it could fit |
|---|---|---|---|
| [`meteoland`](https://emf-creaf.github.io/meteoland/) 2.2.8 | Interpolates daily weather (Tmin, Tmax, dew point, precipitation, humidity, radiation, wind, PET) from stations, with elevation (mandatory), slope and aspect. Leave-one-out calibration and cross-validation tools. Example data: 189 Catalan stations ([@decaceres2023meteolandbook](../literature/notes/decaceres2023meteolandbook.md) `[INST]`) | GPL ≥ 2 | **H10 arm B:** our Python version of its documented method, checked against the package in `reference/` ([ADR-0017](../adr/0017-h10-station-rain.md)). Later, possibly station-based temperature too |
| [`meteospain`](https://emf-creaf.github.io/meteospain/) 0.3.1 | Downloads station data from AEMET, Meteocat (automatic network: instant, hourly, daily, monthly, yearly), MeteoGalicia, RIA and Meteoclimatic. Returns `sf` points with altitude. AEMET and Meteocat need personal keys | **MIT** | **Ingestion cross-check:** compare its XEMA/AEMET daily values with ours. **Meteoclimatic** (an amateur network) is a candidate extra rain source we do not ingest; it needs a quality assessment first `[INF]` |
| [`medfate`](https://emf-creaf.github.io/medfate/) 5.2.0 | Forest water balance per soil layer, plant hydraulics, drought stress and growth, for forest inventory plots. Inputs: trees (species, DBH, height, density, roots), a soil profile, and daily weather (it recommends `meteoland`). Outputs: daily soil moisture and water potential by layer; drought indices | GPL ≥ 2 / LGPL ≥ 3 | **H12** (summer soil stress): a process-based soil moisture to compare with ERA5-Land layer 1. It needs stand and soil descriptions per cell, which we do not have yet |
| [`medfateland`](https://emf-creaf.github.io/medfateland/) 3.0.1 | Runs `medfate` over landscapes and watersheds (points and cells), with seed dispersal and lateral water transfer | GPL ≥ 2 | Only if H12 needs spatial soil-water simulation; heavy inputs. Not now |

## Reading `[INF]`

- **`meteoland` is the most useful now.** Its documentation gives the method and defaults for arm B, and the package itself is the verification reference.
- **`meteospain`'s MIT licence** would even allow reusing its code, but our ingestion already exists and is tested. Its value is as an independent check, and as an access route to Meteoclimatic.
- **`medfate` answers a different question from ERA5-Land:** soil water under a real stand rather than a grid-cell average. For H12 that may matter more than rain does for H10, but it needs forest and soil inputs first (static features are not built yet).
