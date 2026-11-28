# ADR-0013: ERA5-Land daily as the base weather source

- **Status**: Accepted (owner, 2026-11-13)
- **Date**: 2026-10-24

## Context

- The model needs daily rain (and later temperature and soil moisture) for every H3 cell from 1997 to the current week ([predictors](../modeling/predictors.md), [ADR-0007](0007-target-and-resolution.md)).
- Station networks (Meteocat XEMA, AEMET) change composition over time and need interpolation; the benchmark used Meteocat + AEMET interpolated with `meteoland` [@morera2024ecoinf](../literature/notes/morera2024ecoinf.md) `[PR-FT]`. Whether station rain beats reanalysis rain is hypothesis **H10**, so the base source must not pre-empt it.
- A single gridded product over the whole period avoids artificial breaks when stations open or close `[INF]`.

### What ERA5-Land access requires (checked 2026-10-24)

| Fact | Evidence |
|---|---|
| Licence of *ERA5-Land hourly data from 1950 to present* is **CC-BY-4.0** | CDS catalogue API, `collections/reanalysis-era5-land` `[DATA]` |
| Hourly data available up to 2026-10-18 on 2026-10-24 (≈6 days latency) | Same record, temporal extent `[DATA]` |
| API access needs a free ECMWF account, acceptance of the dataset's terms, and a personal access token in `~/.cdsapirc` | [CDS how-to-api](https://cds.climate.copernicus.eu/how-to-api) `[INST]` |
| The CDS **daily statistics** product (`derived-era5-land-daily-statistics`, CC-BY-4.0) omits accumulated variables such as total precipitation; it offers daily mean, minimum and maximum of the others, in a chosen UTC offset | CDS catalogue API, description of the entry `[DATA]`; [ECMWF documentation](https://confluence.ecmwf.int/display/CKB/ERA5%2Bfamily%2Bpost-processed%2Bdaily%2Bstatistics%2Bdocumentation) `[INST]` |
| From the hourly product, the daily total of day \(D\) is the 00 UTC value of \(D+1\) (accumulation from 00 UTC) | [ECMWF forum](https://forum.ecmwf.int/t/daily-total-precipitation-from-era5-land-hourly-data/1800) `[INST]` |
| Per-request item limits apply; ECMWF advises one month per request | [ECMWF forum](https://forum.ecmwf.int/t/request-too-large-item-limit-for-era5-land-data/1488) `[INST]` (current limit not verified) |

### Alternatives to the CDS for the same data

| Route | Requires | Daily rain | Latency | Licence | Evidence |
|---|---|---|---|---|---|
| **Earth Data Hub** (DestinE, B-Open): Zarr `era5-land-daily-utc-v1.zarr`, 0.1° | Free account + API key (`.netrc`) | `tp`, total per **UTC** day; also `t2m` (daily mean only), `swvl1`, `swvl2` | Monthly updates; data to 2026-10-15, updated 2026-10-23 | CC-BY 4.0 | [dataset page](https://earthdatahub.destine.eu/collections/era5/datasets/era5-land-daily) `[INST]` |
| CDS hourly `reanalysis-era5-land` | ECMWF account + token | Request 00 UTC only and shift one day | ≈6 days | CC-BY 4.0 | above |
| Google Earth Engine `ECMWF/ERA5_LAND/DAILY_AGGR` | Earth Engine registration and a Cloud project; free for research, education and non-profit use | `total_precipitation_sum` | ≈3 months | Page cites the Copernicus C3S licence | [catalogue page](https://developers.google.com/earth-engine/datasets/catalog/ECMWF_ERA5_LAND_DAILY_AGGR) `[INST]` |
| Open-Meteo historical API | No key for non-commercial use | Per point | — | — | Not evaluated: a per-location API, not built for bulk grids `[INF]` |

## Decision

1. **ERA5-Land, daily, 0.1° native grid** is the base weather source for 1997–present. Meteocat (and AEMET) are used only to test **H10**.
2. **Access**:
    - **Precipitation**: Earth Data Hub daily Zarr for the historical record (one lazy subset of Catalonia, no request queue); the CDS hourly product for the tail not yet in the Zarr (needed only for live predictions, not for the first slice).
    - **Daily Tmax and Tmin** (amended 2026-10-29, see [Amendment](#amendment-2026-10-29-tmax-and-tmin-from-earth-data-hub-hourly)): daily maximum and minimum over UTC days of the hourly `t2m` in the Earth Data Hub Zarr `era5-land-v0.zarr`, for the historical record; the CDS for the recent tail (live predictions only). Originally: CDS *ERA5-Land post-processed daily statistics*, one request per month.
    - All routes serve the same ERA5-Land product under CC-BY 4.0.
    - Period: from **1996-08-01**, so that the 35-day windows and the season accumulators (season year August–July) of 1997-W01 have data.
3. **Day boundary**: UTC days, as published. No shift to local time.
4. **Grid point first, cell second**: weekly weather features are computed **per ERA5-Land grid point** (daily → weekly), then each H3 cell is assigned to one grid point and joined to the cell × week table. Assignment criterion: the grid point nearest (great-circle distance) to the cell centroid among points with complete land data (no missing days in the period). No interpolation. The assignment table (cell, grid point, distance) is saved with the processed data.
5. **Variables in the first slice**: `tp`, daily Tmax and Tmin. `swvl1`, `stl1` are added when a hypothesis needs them (H12).
6. **Attribution** in docs and web: cite the dataset (Muñoz Sabater 2019, doi:10.24381/cds.68d2bb30, per the Earth Engine page) and credit the Copernicus Climate Change Service, as CC-BY 4.0 requires. Exact wording to be checked against the CDS entry before the web goes public.

## Consequences

- Credentials: an Earth Data Hub API key in `~/.netrc` (host `api.earthdatahub.destine.eu`); a CDS token in `~/.cdsapirc` only once the live tail is ingested. Never in the repo or CI logs. CI uses fixtures, not downloads.
- The historical record needs one account (Earth Data Hub); the live tail adds ECMWF.
- UTC days for Tmax/Tmin: in Catalonia (UTC+1/+2) the daily minimum near dawn and the maximum in the early afternoon fall in the same UTC day `[INF]`.
- ≈9 km cells smooth convective storms; ERA5-Land rain biases in complex terrain are unquantified here. That is exactly what H10 tests `[INF]`.
- UTC days shift late-evening rain (21–24 h local in summer) to the next day; weekly aggregation absorbs most of it `[INF]`.
- Nearest-point mapping repeats one value over ≈18 res-7 cells ([ADR-0012](0012-h3-resolution.md)); coastal cells whose nearest point is sea fall back to the nearest land point. Computing features per grid point does the rolling windows ≈18× fewer times than per cell `[INF]`.
- Two access paths for one product: the ingestion module must record which path produced each day.

## Alternatives considered

- **Meteocat XEMA as base**: higher spatial detail but needs an API key, station-network breaks and our own interpolation; kept for H10.
- **CDS only**: one access path, but ≈360 monthly requests through a queue for the history `[INF: 30 years × 12]`; kept for the recent tail.
- **CDS daily statistics**: no precipitation for ERA5-Land (see above).
- **Earth Engine**: ≈3 months latency and a Google Cloud project; no advantage over Earth Data Hub here.
- **E-OBS**: non-commercial only ([sources](../data/sources.md)) and no soil moisture.

## Amendment 2026-10-29: Tmax and Tmin from Earth Data Hub hourly

The owner moved the historical Tmax/Tmin from the CDS daily statistics to Earth Data Hub after the measurements below. Status then stayed Proposed; accepted by the owner on 2026-11-13.

| Fact (checked 2026-10-28/29) | Evidence |
|---|---|
| Earth Data Hub moved to `api.earthdatahub.destine.eu` and Zarr v3; standard API keys get HTTP 426 on the old `data.` host | HTTP responses `[DATA]`; [Pangeo announcement](https://discourse.pangeo.io/t/data-announcement-revamped-chunking-for-era5-zarr-datasets-on-earth-data-hub/5776) `[INST]` |
| The CDS ran one request per user at a time; queue waits per request grew from ≈4 min to 1.5–3.5 h, so the 1996–2026 backfill would take 5–7 days | Request logs, 2026-10-28/29 `[DATA]` |
| `era5-land-v0.zarr` holds hourly ERA5-Land, `t2m` included, from 1950-01-01T00 to 2026-10-15T23; one year of hourly `t2m` over Catalonia loads in ≈5 s | Store metadata and timed load `[DATA]` |
| Earth Data Hub stores hourly `t2m` in **0.25 K steps** (10 mantissa bits kept; the store's codec metadata says `bitround` with `keepbits` 13); the CDS daily statistics keep full precision (≈0.0007 K steps) | Value spacing and bit patterns `[DATA]` |
| Daily max/min of the Earth Data Hub hourly `t2m` match the CDS daily statistics within 0.125 K, with no bias (mean difference ≤ 0.0003 K, s.d. 0.072 K), the same UTC day and the same land mask: Tmax 2000 (366 days) and 1996-08–12, Tmin 1996-08 to 1997-04, 28 × 36 points | Comparison `[DATA]` |
| Against XEMA stations (nearest land point, no altitude correction), ERA5-Land errs far more than the rounding: Tmax 2000, 141 stations, RMSE 3.37 K (bias −2.06 K); Tmin 1996-08–12, 72 stations, RMSE 2.20 K (bias +0.55 K). Weekly means: RMSE 3.07 K and 1.68 K. The two routes give the same errors to ±0.002 K; at the same points their weekly means differ by 0.022 K on average | Comparison with XEMA daily data `[DATA]` |

Consequences: one access path and one grid for rain and temperature; the CDS stays for the tail of live predictions (Earth Data Hub updates monthly). The XEMA comparison mixes reanalysis error with point-versus-cell scale and altitude differences, so it sizes the error but does not validate ERA5-Land `[INF: station vs ≈9 km cell, no lapse-rate correction]`.
