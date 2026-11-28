# ADR-0024: Open-Meteo temperature for the days ERA5-Land has not published yet

- **Status**: Proposed
- **Date**: 2026-11-28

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

### What these errors do to M2 `[INF]`

M2's own sensitivity has not been measured yet. The estimate below uses M1's contrasts ([M1](../modeling/m1.md)):

- **Diurnal range:** +1.45 logit over 5.5 → 11.8 K, about 0.23 logit per K. With 4 corrected days, the p95 range error of 0.74 K gives about 0.17 logit.
- **Warmer fortnight:** −0.71 logit over 16 K (−1.92 in `mgcv`), 0.04–0.12 logit per K. The p95 mean error of 0.38 K gives at most 0.05 logit.
- **For scale:** M2's 28-day rain contrast is +1.99 logit `[DATA]`.

## Decision (proposed)

1. **Fill the temperature tail.** Fill only the days after the last ERA5-Land day (Earth Data Hub or the CDS tail) and up to the last complete XEMA day, at most `K_MAX = 4` days (owner, 2026-11-28). Their Tmax and Tmin come from Open-Meteo.
    - The reduction is ERA5-Land's: UTC-day maximum and minimum of hourly 2 m temperature.
    - Values are taken at each ERA5-Land land point, at its grid-cell height.
2. **Source: IFS HRES 9 km** (`models=ecmwf_ifs`, archive API). In the check it ties for the lowest error on both inputs: the range with ICON, the mean with IFS 0.25°. Its grid is about 9 km, like ERA5-Land's.
    - It is a named model, not `best_match`, whose mix of models Open-Meteo can change `[INF]`.
3. **Per-point offsets** (owner, 2026-11-28), one per variable, fitted once against Earth Data Hub ERA5-Land over seasons 2024 and 2025 (August–July), all days. They are frozen in a committed file under `pipeline/frozen/m2/`.
4. **ERA5-Land replaces the filled days** as it arrives, as it already replaces the CDS tail.
    - Live files stay write-once ([ADR-0023](0023-live-operation.md), decision 8). A week published with filled days keeps its values.
    - Each live file records how many days were filled and from which source, so the live check of [ADR-0008](0008-validation-protocol.md) can tell the two apart.
5. **Failure falls back to today's behaviour.** If Open-Meteo fails, or a point lacks a day, the run waits for ERA5-Land as it does now. Open-Meteo never blocks a run.
6. **Nothing else changes:** training, the hindcast, M2, the area of applicability and the bands stay as frozen.
7. **Attribution:** the site and the bundle manifest name Open-Meteo with a link and its CC BY 4.0 licence, next to the existing ERA5-Land and Meteocat credits.

### Before acceptance

- **M2's sensitivity:** perturb `tmax_14d` and `tmin_14d` by the observed errors on the frozen model's reference rows (`reference.json`) and report the change in logit and in band.
- **Live against archive:** record Open-Meteo values on publication days and compare them later with the archive. The check above used the archive, which need not equal what the live API served `[INF]`.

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

## Owner's choices (2026-11-28)

1. **`K_MAX = 4`,** not 6. The 95th-percentile range error is 0.74 K instead of 1.04 K `[DATA]`. Four days cover the usual gap between XEMA (about 2 days late) and ERA5-Land (about 6) `[INF]`; a longer gap waits.
2. **Offsets per point only,** not per point and month.
3. **The model is left to the agent:** IFS 9 km, for the reasons in decision 2.

The ADR stays Proposed until the checks under "Before acceptance" are done.
