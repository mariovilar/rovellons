# Cloud store and statistics with DuckDB

The weekly forecast runs in the cloud ([ADR-0022](../adr/0022-cloud-hosting.md)) and keeps its state in a private Cloudflare R2 bucket in the **EU jurisdiction**. The owner has a **read-only** key for local statistics; `scripts/stats/query.py` runs one SQL query with DuckDB over the bucket. Nothing here is restricted data: it is our own model output and public GBIF/weather inputs.

## What the bucket holds

| Prefix | Content |
|---|---|
| `state/raw/…` | Mirror of `data/raw/…` for the synced sources |
| `state/processed/…` | Mirror of the synced `data/processed/` files |
| `state/forecast/{hindcast,model,bundle,runs}/…` | Mirror of `data/forecast/…` |
| `state/forecast/live/…` | **Write-once.** A bucket lock retention rule protects it, and uploads never overwrite an existing key |
| `state/deployed.json` | `{"bundle_hash", "vercel_url", "deployed_at", "run_id"}` of the last successful production deploy |
| `rebuild/<run_id>/…` | Rebuild outputs, same layout as `state/` |
| `static/icgc/…` | The two ICGC inputs the cloud rebuild takes instead of downloading them (ADR-0022) |

Layout seen on 2026-11-28 `[DATA]`: `hindcast/` holds one file per season (`season=1996.parquet` to `season=2026.parquet`, 31 files); `live/` holds one file per week (`week=2026-08-03.parquet` to `week=2026-11-23.parquet`, 17 files, named by the Monday); `bundle/` holds `cells.json`, `manifest.json` and `seasons/{season}.json.gz` plus `.detail.json.gz`.

## How to run

```sh
R2_ACCOUNT_ID=… R2_BUCKET=… R2_JURISDICTION=eu R2_RO_ACCESS_KEY_ID=… R2_RO_SECRET_ACCESS_KEY=… ./scripts/stats/query.py "<SQL>"
```

Keep the values in the git-ignored `.env` and never in a shell history you share. A missing variable stops the script with exit 2 and its name; DuckDB errors are scrubbed of the key strings before they are printed. `--csv` prints CSV instead of a table.

**Endpoint** `[INF]`. The script creates a temporary (in-memory) `TYPE s3` secret with `ENDPOINT '<account>.eu.r2.cloudflarestorage.com'`, `REGION 'auto'` and `URL_STYLE 'path'`, scoped to `s3://<bucket>`, and reads `s3://` paths. DuckDB's `TYPE r2` secret builds the non-EU host from `ACCOUNT_ID` only; with `R2_JURISDICTION` empty the script goes to that host and the bucket-scoped key gets `HTTP 403 Forbidden` (tested 2026-11-28 `[DATA]`). `R2_JURISDICTION` follows `scripts/cloud/state.sh`: empty or `eu`, nothing else.

## Views

| View | Source | Note |
|---|---|---|
| `hindcast` | `state/forecast/hindcast/*.parquet` | `hive_partitioning = true`; the files are named `season=YYYY.parquet`, not directories, and `season` is also a column, so the flag changes nothing |
| `live` | `state/forecast/live/*.parquet` | `week_start` is a column, so no week is derived from the file name |
| `weekly` | `state/processed/h3r7_week.parquet` | The H3 × ISO-week table ([weekly table](weekly-table.md)) |
| `forest_cells` | `state/forecast/bundle/cells.json` | The bundle's column arrays as rows; `cell` is the H3 string read as `UBIGINT`, to join with the other views. Only forest cells (share ≥ 10%): 3,387 rows `[DATA]` |
| `band_thresholds` | `state/forecast/bundle/manifest.json` | `threshold_e4`: 144, 293, 513, 870 `[DATA]` |

The five fixed bands (`bands.json` is committed in `pipeline/frozen/m2/`, not in the bucket) come from the bundle's `manifest.json`, the same four numbers. A cell-week's band is the number of thresholds that are ≤ `round(p * 10000)` (0 to 4; `contract.py`, `band_thresholds_e4`).

### Columns

Read with `DESCRIBE` on 2026-11-28 `[DATA]`.

| View | Columns |
|---|---|
| `hindcast` | `cell` UBIGINT, `week_start` DATE, `season` INTEGER, `p`, `p_lo`, `p_hi` DOUBLE, `c_tmax`, `c_tmin`, `c_season`, `c_rain`, `c_october`, `c_intercept` DOUBLE, `push` UTINYINT, `p_28d` DOUBLE, `aoa_inside` BOOLEAN, `n_pres_obsdays`, `n_bg_obsdays` UINTEGER; 10,076,255 rows, weeks 1996-12-30 to 2026-11-23 |
| `live` | the same 17 columns, plus `computed_at` TIMESTAMPTZ and `label` VARCHAR (`training`, `test`, `live`, `retro`; [ADR-0023](../adr/0023-live-operation.md)); 109,735 rows = 17 weeks × 6,455 cells |
| `weekly` | the 40 columns of the [weekly table](weekly-table.md); 10,066,680 rows, weeks 1996-12-30 to 2026-11-16 |
| `forest_cells` | `cell` UBIGINT, `h3` VARCHAR, `forest_share_pct`, `finds_total`, `effort_total` BIGINT |
| `band_thresholds` | `threshold_e4` BIGINT |

## Warning: the finds are zero in the store (2026-11-28)

!!! warning "Finds and effort counts are all zero"
    `n_pres_obsdays`, `n_bg_obsdays`, `pres` and every record count are 0 in `weekly` and `hindcast`, and `finds_total` / `effort_total` are 0 in `forest_cells` `[DATA]`. The weekly table's manifest says why: the filter log of both GBIF downloads (1,393 *Deliciosi* and 208,667 Fungi records downloaded) drops every record at the first step, `status PRESENT` `[DATA]`. The latest *Deliciosi* download in the store (key 0019394, 2026-11-18) has `occurrenceStatus = DETECTED` for all 1,393 records; the earlier one (0011478) has `PRESENT` for 1,367 `[DATA]`. So GBIF now writes `DETECTED`, and the filter in `occurrences.filter_records` only accepts `PRESENT` `[INF]`. Example 1 cannot show finds until this is fixed; whether the counts feed the model inputs was not checked. The first table build had 352 presence cell-weeks (weekly-table status) `[DATA]`.

    Check: `SELECT occurrenceStatus, count(*) FROM read_parquet('s3://<bucket>/state/raw/gbif/deliciosi/*/*.parquet') GROUP BY ALL`.

## Examples

Each ran against the real bucket on 2026-11-28 `[DATA]`; samples are cut to a few rows.

### 1. Finds against the forecast band, by season, September–December, forest cells

Finds are the GBIF presences of the weekly table, carried into `hindcast` as `n_pres_obsdays` (observer-days with a presence in the cell-week); the band comes from `band_thresholds`; the forest mask is `forest_cells`.

```sql
SELECT h.season,
       (SELECT count(*) FROM band_thresholds t WHERE t.threshold_e4 <= round(h.p * 10000)) AS band,
       count(*) AS cell_weeks,
       sum((h.n_pres_obsdays > 0)::INT) AS with_find
FROM hindcast h JOIN forest_cells f USING (cell)
WHERE month(h.week_start) BETWEEN 9 AND 12
GROUP BY ALL ORDER BY 1, 2
```

```
season  band  cell_weeks  with_find
  1996     0         714          0
  1996     1        1168          0
  1996     2         492          0
  1996     3         513          0
  1996     4         500          0
```

All `with_find` values are 0 because of the warning above, not because the model has no skill. After the fix, divide `with_find` by `cell_weeks` for the share of cell-weeks with a find per band. This is a descriptive count, not the ADR-0008 validation `[INF]`.

### 2. Weekly mean `p` of one cell over all seasons

Cell `873944008ffffff` (forest share 100%, the first of the 100% cells in H3 order).

```sql
SELECT week(h.week_start) AS iso_week, count(*) AS seasons,
       round(avg(h.p), 4) AS mean_p, round(min(h.p), 4) AS min_p, round(max(h.p), 4) AS max_p
FROM hindcast h JOIN forest_cells f USING (cell)
WHERE f.h3 = '873944008ffffff' AND week(h.week_start) BETWEEN 36 AND 53
GROUP BY 1 ORDER BY 1
```

```
iso_week  seasons  mean_p  min_p   max_p
      36       30   0.014  0.003  0.0327
      37       30  0.0215  0.0034 0.0494
      38       30   0.035  0.0036 0.0786
```

The full run peaks at ISO week 45, mean `p` 0.0725 over 30 seasons (visual reading of the output) `[DATA]`.

### 3. Live weeks and when each was computed

The field is `computed_at` (one value per week and file); `label` says whether it was computed on time (`live`) or later (`retro`).

```sql
SELECT week_start, label, count(*) AS cells,
       min(computed_at) AS computed_at_min, max(computed_at) AS computed_at_max
FROM live GROUP BY ALL ORDER BY week_start
```

```
week_start  label  cells  computed_at_min
2026-08-03  retro   6455  2026-11-16 11:35:32+01
   …
2026-11-16  retro   6455  2026-11-27 13:59:53+01
2026-11-23  live    6455  2026-11-28 01:28:51+01
```

Weeks 2026-08-03 to 2026-11-09 were all written on 2026-11-16 (launch backfill, `retro`); 2026-11-16 was written on 2026-11-27, after its Sunday, so it is `retro` too; 2026-11-23 is the first `live` week `[DATA]`.
