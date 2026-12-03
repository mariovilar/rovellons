# ADR-0024: Open-Meteo temperature for the days ERA5-Land has not published yet

- **Status**: Accepted (owner, 2026-12-01)
- **Date**: 2026-11-28; implemented 2026-12-01

## Context

- **The newest week waits for temperature.** Week \(w\) is computed once XEMA rain and ERA5-Land temperature both reach the Sunday before \(w\) ([ADR-0023](0023-live-operation.md), decision 7).
    - XEMA arrives about 2 days late: the mirror held data to 2026-11-11 on 2026-11-13 `[DATA]`.
    - ERA5-Land arrives about 6 days late through the CDS ([ADR-0013](0013-weather-base-source.md)). Open-Meteo's own copy of ERA5-Land reached 2026-11-21 on 2026-11-28 `[DATA]`.
    - So a week appears about Saturday of that same week, roughly 4 days after its rain is ready `[INF]`.
- **M2 uses temperature only as 14-day means,** `tmax_14d` and `tmin_14d` ([M2](../modeling/m2.md)). Filling the last few days of the fortnight from another source changes only part of each mean.
- **Why now:** the owner reviewed another public mushroom map on 2026-11-28. It lists Open-Meteo among its sources and refreshes "today's rain" on demand.
- **Open-Meteo** ([sources](../data/sources.md)) `[INST]`:
    - its forecast models reach the current day;
    - CC BY 4.0, with a link next to any place the data are shown;
    - the free API is non-commercial only, with fewer than 10,000 calls a day.
    - ADR-0013 rejected it as a base source for 30 years of history. This ADR covers only the last few days.

### Check against our ERA5-Land (2026-11-28) `[DATA]`

**Setup** (`scripts/weather/openmeteo_tail.py`):

- **Points:** 30 ERA5-Land land points that serve the study cells, drawn with seed 0. ERA5-Land heights −6 to 1,898 m.
- **Period:** September–November of 2024 and 2025.
- **Daily values:** Tmax and Tmin are the maximum and minimum of the 24 hourly 2 m temperatures of a UTC day, as for ERA5-Land. Every source is read at the ERA5-Land grid-cell height.
- **Corrected (corr) rows:** subtract a per-point offset fitted on 2024 from the 2025 values.

**Daily values against Earth Data Hub ERA5-Land:**

| Source (Open-Meteo model) | Mean bias Tmax / Tmin (K) | Per-point bias range (K) | Daily MAE 2025, corrected, Tmax / Tmin (K) |
|---|---|---|---|
| ERA5-Land copy (`era5_land`) | +0.02 / +0.02 | +0.01 to +0.03 | 0.03 / 0.03 |
| IFS HRES 9 km (`ecmwf_ifs`, archive API) | +0.46 / −0.59 | −2.77 to +1.89 | 0.92 / 1.15 |
| IFS 0.25° (`ecmwf_ifs025`) | +0.20 / −0.44 | −2.27 to +1.71 | 0.95 / 1.17 |
| ICON (`icon_seamless`) | +0.26 / +0.54 | −1.52 to +2.29 | 0.84 / 1.29 |
| AROME France HD (`meteofrance_arome_france_hd`) | +0.19 / +0.04 | −2.69 to +1.78 | 1.10 / 1.33 |
| `best_match` | +0.32 / +0.32 | −2.35 to +2.29 | 0.89 / 1.33 |

The ERA5-Land copy matches our data but has the same delay. The forecast models reach today, at the cost of about 1 K of daily error.

**Error of M2's 14-day inputs when their last \(k\) days come from the source (2025, corrected):**

| Source | \(k\) | Diurnal range \(\overline{T}_\max - \overline{T}_\min\): MAE / p95 (K) | Mean of the two: MAE / p95 (K) |
|---|---|---|---|
| IFS HRES 9 km | 4 | 0.31 / 0.74 | 0.14 / 0.38 |
| IFS HRES 9 km | 6 | 0.44 / 1.04 | 0.19 / 0.51 |
| ICON | 4 | 0.31 / 0.74 | 0.15 / 0.40 |
| ICON | 6 | 0.43 / 1.01 | 0.21 / 0.54 |
| IFS 0.25°, AROME HD, `best_match` | 4 | 0.31–0.34 / 0.77–0.85 | 0.14–0.19 / 0.35–0.53 |

- **Without the per-point offset,** the range error at \(k = 4\) is 0.45–0.50 K MAE, about 50% larger.
- **The full table**, with Tmax and Tmin separately and \(k = 2\), is the script's output.

### What these errors do to M2 (2026-11-28) `[DATA]`

**Setup** (`scripts/weather/m2_temp_sensitivity.py`, read only on the data clone):

- The frozen M2 is evaluated on real inputs, then with `tmax_14d` and `tmin_14d` shifted by the errors IFS 9 km actually made in 2025 when it filled the last \(k\) days. The errors are joint (Tmax, Tmin) pairs after per-point offsets fitted on 2024; 20 random pairs per row.
- **Autumn rows:** all forest cells, weeks starting 1 September–30 November of seasons 2023–2025: 132,093 cell-weeks, after training.
- **Reference rows:** the 200 rows of `reference.json` (all months) give the same logit changes; their band changes are about half as frequent (5.3% at \(k = 4\)).

| \(k\) filled days | \(\lvert\Delta \operatorname{logit} p\rvert\) mean / p95 / max | Band changed | Tmax or Tmin push changed |
|---|---|---|---|
| 1 | 0.03 / 0.07 / 0.12 | 3.7% | 5.7% |
| 2 | 0.05 / 0.11 / 0.21 | 6.1% | 9.5% |
| 3 | 0.06 / 0.15 / 0.29 | 8.3% | 12.8% |
| 4 | 0.08 / 0.19 / 0.34 | 10.4% | 15.9% |

**For scale, same autumn rows:**

- The model's own 95% interval has a median half-width of 0.42 logit (p95 0.72).
- From one week to the next, logit \(p\) changes by a median 0.31, and 46% of forest cells change band.
- M2's 28-day rain contrast is +1.99 logit.

**Reading** `[INF]`:

- With the usual gap of 4 days, one forest cell in ten would show a band next to the one ERA5-Land would give. A change of at most 0.34 logit can only move a cell to an adjacent band.
- The error is about half the model's own uncertainty, and smaller than a normal week's change.
- Because live files are write-once, those bands stay as published. The live check can separate them through the recorded number of filled days (decision 4).
- The estimate from M1's slopes (0.17 logit at p95, range only) was close to the measured 0.19.

## Decision

1. **Fill the temperature tail.** Fill only the days after the last ERA5-Land day (Earth Data Hub or the CDS tail) and up to the last complete XEMA day, at most `K_MAX = 4` days (owner, 2026-11-28). Their Tmax and Tmin come from Open-Meteo.
    - The reduction is ERA5-Land's: UTC-day maximum and minimum of hourly 2 m temperature.
    - Values are taken at each ERA5-Land land point, at its grid-cell height.
2. **Source: IFS HRES 9 km** (`models=ecmwf_ifs`, archive API). In the check it ties for the lowest error on both inputs: the range with ICON, the mean with IFS 0.25°. Its grid is about 9 km, like ERA5-Land's.
    - It is a named model, not `best_match`, whose mix of models Open-Meteo can change `[INF]`.
3. **Per-point offsets** (owner, 2026-11-28), one per variable, fitted once against Earth Data Hub ERA5-Land over September–November of 2024 and 2025 (owner, 2026-12-01). They are frozen in a committed file under `pipeline/frozen/m2/`.
    - Whole seasons (August–July), as first proposed, would cost about 33,000 weighted calls: Open-Meteo counts a request of more than 2 weeks as several calls, and the free tier allows 10,000 a day `[INST]`. Two autumns cost about 8,500.
    - The autumn months are the ones the map is judged on (ADR-0008), and the check above fitted on one autumn and tested on the next `[INF]`.
4. **ERA5-Land replaces the filled days** as it arrives, as it already replaces the CDS tail.
    - Live files stay write-once ([ADR-0023](0023-live-operation.md), decision 8). A week published with filled days keeps its values.
    - Each live file records how many days were filled and from which source (`temp_filled_days`, `temp_fill_source`), so the live check of [ADR-0008](0008-validation-protocol.md) can tell the two apart.
5. **Failure falls back to today's behaviour.** If Open-Meteo fails, or a point lacks a day, the run waits for ERA5-Land as it does now. Open-Meteo never blocks a run.
6. **Nothing else changes:** training, the hindcast, M2, the area of applicability and the bands stay as frozen.
7. **Attribution:** the site and the bundle manifest name Open-Meteo with a link and its CC BY 4.0 licence, next to the existing ERA5-Land and Meteocat credits.

### Checks before acceptance (both done)

- **M2's sensitivity:** done 2026-11-28, see "What these errors do to M2". The owner weighs the 10% of band changes at \(k = 4\) against publishing about 4 days earlier.
- **Live against archive:** done 2026-12-01. The check above used the archive, which need not equal what the live API served `[INF]`.
    - `scripts/weather/openmeteo_live_snapshot.py` stored what the live API (`models=ecmwf_ifs`, 7 past days) served at the 30 check points, on 2026-11-28 and 2026-12-01 (data root, `raw/openmeteo_live/`).
    - `scripts/weather/openmeteo_live_vs_archive.py` asked the archive on 2026-12-01 for the same points, heights and days. The comparison used UTC-day Tmax and Tmin of complete past days, 2026-11-21 to 2026-11-30.

    | Snapshot | Point-days | Day's age at fetch | Live − archive, Tmax / Tmin |
    |---|---|---|---|
    | 2026-11-28 | 210 | 1–7 days | 0.00 / 0.00 K, all equal |
    | 2026-12-01 | 210 | 1–7 days | 0.00 / 0.00 K, all equal |

    - So the live API served the same values the archive held 3 days later, and the archive did not revise them `[DATA]`. The archive errors above apply to the tail as it would be read.
    - Limit: two snapshots, 10 days of one season. A change in Open-Meteo's storage would not show here `[INF]`.

## Implementation (2026-12-01) `[DATA]`

**Code:**

| Part | What it does |
|---|---|
| `ingest/openmeteo.py` | Daily UTC extremes from hourly IFS; offsets fit; live tail fetch (`past_days=7`, batches of 50 points) into `raw/openmeteo/ifs_tail.parquet`, corrected, keeping complete past days only; `fill()` returns consecutive days after ERA5-Land, at most `K_MAX`, stopping at the first day that lacks a point |
| `rovellons freeze openmeteo-offsets` | Fits and writes `pipeline/frozen/m2/openmeteo_offsets.json` (once; network, about 8,500 weighted calls) |
| `rovellons ingest openmeteo` | Fetches the live tail by hand; `update` fetches it in its fetch step |
| `forecast.rows(..., fill=)` | Appends the filled days after ERA5-Land, with `p_mm = 0` (M2 takes rain from XEMA), after checking they continue the weather and cover every point |
| `update` | Fills from the last ERA5-Land day to the last complete XEMA day; the newest week follows `min(XEMA, filled temperature)`. Errors go to `fetch_errors` (`openmeteo`, `openmeteo_fill`) and the run goes on with ERA5-Land alone; `inputs.temp_fill` in the run log |
| Live files | Two new columns, `temp_filled_days` (UInt8) and `temp_fill_source`; older files lack them, so `forecast_store.read_season` selects columns per week and `scripts/stats/query.py` reads them by name (fixed 2026-12-02 after the first cloud run failed on a mixed season) |
| Bundle | `data_through.temperature_fill` (optional, contract regenerated); Open-Meteo in the attribution; the status bar shows "Open-Meteo *date*" when a fill was used, and *Sobre* credits it |
| Cloud state | `scripts/cloud/paths.txt` keeps `raw/openmeteo/` between runs |

**Frozen offsets** (fitted 2026-12-01 on the data clone, all 622 ERA5-Land land points that serve the study cells, 182 days each):

| | Mean | Median | Range |
|---|---|---|---|
| Tmax offset (IFS − ERA5-Land, K) | +0.37 | +0.37 | −2.01 to +2.20 |
| Tmin offset (K) | −0.53 | −0.42 | −2.78 to +1.30 |
| ERA5-Land grid-cell height (m) | 747 | 583 | −6 to 2,251 |

The means match the 30-point check (+0.46 / −0.59 K) `[DATA]`.

**Replay on 2025** (scratch script, read only on the data clone): ERA5-Land cut at a Thursday, Friday–Sunday filled from the IFS archive with the frozen offsets, and the next Monday's bands compared with those from full ERA5-Land, over all 3,872 forest cells:

| Week | \(\lvert\Delta \operatorname{logit} p\rvert\) mean / p95 / max | Band changed | By more than one band |
|---|---|---|---|
| 2025-10-20 | 0.04 / 0.10 / 0.18 | 4.5% | 0 |
| 2025-11-03 | 0.06 / 0.12 / 0.20 | 10.8% | 0 |
| 2025-11-17 | 0.05 / 0.12 / 0.17 | 6.3% | 0 |

- Within the sensitivity table's range for \(k = 3\) (0.15 p95, 8.3%) `[DATA]`.
- In-sample for the offsets, which include September–November 2025; the out-of-sample figures are the 28 November check `[INF]`.

**First cloud run** (2026-12-02): the fill worked (2026-11-27 to 11-29 after ERA5-Land's 11-26, week 2026-11-30 computed), but the run failed afterwards on the mixed live files above, so nothing was published `[DATA]`. A successful run with a real fill is still to be seen.

**Tests:** `tests/test_openmeteo.py` (reduction, offsets, tail merge, fill, fetch with a mocked API); `test_forecast.py` (a fill equal to ERA5-Land gives the same rows; gaps and missing points raise); `test_forecast_store.py` (the two columns); `test_update.py` (a fill publishes the week early, ERA5-Land replaces it later, an Open-Meteo error leaves the run on ERA5-Land); web unit tests for the status line and *Sobre*.

## Consequences

- **Weeks would appear up to 4 days earlier,** around Tuesday instead of Saturday, limited by XEMA `[INF]`.
- **A new external dependency.** It is free only for non-commercial use, so commercial use would need a paid plan.
- **Call budget:** 622 points × at most 14 days × one variable. That is about 622 calls a day if a location counts as one call `[INF]`, well below 10,000.
- **Live forecasts mix two temperature sources** in their newest days. Recording the number of filled days lets live scoring separate them.
- **Code:** a new ingest (Open-Meteo tail), an offset freeze, a check of the tail's coverage in `update`, and two fields in the live-file schema.

## Alternatives considered

- **Keep waiting for ERA5-Land** (status quo). It keeps one source, at about 4 days of delay.
- **Open-Meteo's ERA5-Land copy:** the same data, with the same delay `[DATA]`.
- **XEMA temperature, interpolated:** stations are about 2 days late, like the rain. It would need a temperature interpolation (lapse rate, inversions), and it was not checked.
- **`best_match` or ICON:** errors similar to IFS 9 km. `best_match` can change its mix of models.
- **Forecast days for next week's map:** out of scope. M2 was validated on observed weather only.

## Owner's choices

1. **`K_MAX = 4`,** not 6 (2026-11-28). The 95th-percentile range error is 0.74 K instead of 1.04 K `[DATA]`. Four days cover the usual gap between XEMA (about 2 days late) and ERA5-Land (about 6) `[INF]`; a longer gap waits.
2. **Offsets per point only,** not per point and month (2026-11-28).
3. **The model is left to the agent:** IFS 9 km, for the reasons in decision 2 (2026-11-28).
4. **Accepted and implemented** after both checks (2026-12-01).
5. **Offsets fitted on September–November of 2024 and 2025** (2026-12-01), decision 3.
