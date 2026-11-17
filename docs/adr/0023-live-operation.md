# ADR-0023: Live operation of M2: frozen model, incremental inputs, write-once live forecasts

- **Status**: Proposed
- **Date**: 2026-11-14

Who decided what is marked on every item: **owner** (with the date), **design** (a call of the [design](../superpowers/specs/2026-11-13-cloud-forecast-design.md), approved by the owner on 2026-11-13 ([plans](../superpowers/plans/README.md)); its calls were written "for the owner to check"), or **builder** (a choice made while building the engine on branch `feat/engine`, 2026-11-13/14). Design and builder choices are `[INF]`. Numbers marked `[DATA]` were measured on a clone of the project's data root; the source of each is given. Hosting is [ADR-0022](0022-cloud-hosting.md).

## Context

- **M2 is the live model,** as frozen for the final evaluation (owner, 2026-11-11, [ADR-0021](0021-m2-station-rain.md)). Refitting it or changing its terms needs a new ADR (design §2).
- **What M2 needs for week *w*** (the model as defined in [ADR-0021](0021-m2-station-rain.md) and [M2](../modeling/m2.md), coded in `models.py` and `m2.py`; design §3): per cell, XEMA rain over the 28 days before *w* and the October total for weeks starting November–December; ERA5-Land mean Tmax and Tmin over the 14 days before *w*; the static `clim_tmax`; the week's phase. Every input uses days up to the Sunday before *w* ([weekly table](../data/weekly-table.md)).
- **Latency of the inputs** (design §3) `[DATA]`: the XEMA open-data mirror held data to 2026-11-11 on 2026-11-13; Earth Data Hub (ERA5-Land, the training source for temperature) is updated about monthly; the CDS publishes ERA5-Land about 6 days late ([ADR-0013](0013-weather-base-source.md)).
- **The live check of [ADR-0008](0008-validation-protocol.md) must stay possible:** each live forecast is frozen when first published and never overwritten (design §2, G7). ADR-0008 also requires maps to carry an area-of-applicability mask.
- **What the build met on real data** `[DATA]`:
    - the XEMA mirror has holes after the M2 build: 1 station on 2026-10-25, none on 10-26 and 10-27, 5 on 10-28, 186 from 10-29 (API counts, 2026-11-13; [changelog](../research/changelog.md), 13 November);
    - no day of 1996–2026 has a rain value from 80% of the 236 frozen stations; 181 of them report in October 2026 (same changelog entry).

## Decision

Decisions 1 (the frozen model), 2–7 (inputs, extended incrementally), 8–14 (forecasts, their store and the runs).

1. **Frozen artifact and reference check** (builder; the design leaves the serialisation to the builder, §8).
    - `rovellons freeze m2` runs `frozen.fit_m2` once: the M2 fit of the final evaluation (training cell-weeks with fungal effort, seasons ≤ 2022; smooths of `tmax_14d` and `tmin_14d`; penalties (1000, 1); M2's linear rain terms; XEMA rain). Nothing else refits M2 (`frozen.py`), except `rovellons rebuild`, which calls the same `frozen.fit_m2` on rebuilt inputs and must pass the comparison of decision 12.
    - The pickle stays under the data root (`forecast/model/m2_model.pkl`) and is never committed. Five small JSON files are committed under `pipeline/frozen/m2/`:

    | File | Content |
    |---|---|
    | `manifest.json` | penalties, terms, training counts, GBIF DOIs and keys, SHA-256 of the input files, library versions, SHA-256 of the pickle |
    | `reference.json` | features and predicted probability of 100 training cell-weeks and 100 cell-weeks sampled from the weeks 2023-08-07 … 2026-07-27 (`frozen.LATER_WEEKS`; predictions only, never scored). The committed sample spans 1997-11-10 … 2023-06-05 and 2023-08-07 … 2026-07-20 |
    | `xema_stations.json`, `armb_calibration.json` | the frozen station codes and the arm-B parameters ([ADR-0017](0017-h10-station-rain.md)) |
    | `cells.json` | the 6,455 study cells with `clim_tmax` and forest share; column-oriented, 351,522 bytes, to stay under the repository's 500 KB hook |

    - A sixth file, `bands.json` (the four band thresholds, decision 13), is written by `rovellons freeze bands` after the first full hindcast, then committed. It is in the repository (commit 6e952f3, 2026-11-16), with thresholds 144, 293, 513 and 870 `[DATA]` (`rovellons freeze bands`, 2026-11-16).
    - **Load rule** (`frozen.load`, `frozen._read_sidecar`): the pickle's SHA-256 must equal the manifest's or, failing that, the SHA-256 named by a valid rebuild sidecar with equal XEMA stations and finite `reference_max_abs` and `clim_tmax_max_abs` (decision 12); otherwise `FrozenMismatch`. The reference predictions must then match within `REFERENCE_TOL = 1e-9`. Only for a sidecar pickle whose sidecar says `accepted_differences` is the tolerance widened to the sidecar's `reference_max_abs`, which may not exceed `ACCEPT_MAX = 0.001`. The returned manifest is always the committed one.
    - **Identity of the loaded pickle** (builder, final review 2026-11-16): `frozen.load` also returns the SHA-256 of the pickle it loaded, the sidecar's `accepted_differences` (false for the committed pickle) and the reference difference it measured. `store_provenance.json` and the bundle manifest name that pickle, not the committed hash (decisions 10 and 14), so a rebuilt pickle copied into a data root forces a full run instead of mixing two models in the hindcast.
    - **A refreeze needs the pinned table** (builder, final review 2026-11-16; `frozen.check_training`): when `manifest.json` is committed, `freeze m2`, `freeze aoa` and the AOA step of `rebuild` refuse unless the weekly table names the manifest's two GBIF download keys and has its training counts (8,143 rows, 287 presence cell-weeks). The error names `rovellons build table --gbif-deliciosi KEY --gbif-fungi KEY` (the manifest's keys) and `rovellons rebuild`; nothing is written. Why `[INF]`: `update` builds the table from the newest GBIF downloads, whose late records change the training rows, and `freeze` used to refit on them and rewrite the committed manifest's keys and DOIs. A first freeze, with no committed manifest, is unchanged; `frozen.fit_m2` itself still fits any rows it is given (`rebuild` compares afterwards).
    - On the local data root the table was rebuilt by `update` from the same two downloads, so the guard passes today (final review, 2026-11-16; not re-checked in that wave). After the first new GBIF download it refuses, as intended.
    - Measured on the freeze `[DATA]` (engine Task 1 report; `manifest.json`): 8,143 training rows, 287 presence cell-weeks, 236 XEMA stations, 6,455 cells, 3,387 forest cells; reference difference after `load()` 0.0.
    - Predictions reproduce the training rows exactly (max abs difference 0.0), and the term contributions sum to the logit within 5.3e-15 `[DATA]` (engine Task 5 report).
2. **XEMA rain forward with the frozen stations and calibration** (design §5.3; details builder).
    - `update` re-fetches the daily mirror from its last raw day minus 30 days (`xema.fetch_since`), replacing those days in the raw files.
    - `rain_arms.extend_xema` recomputes the last `REVISE_DAYS = 30` days of `rain_xema.nc` with the 236 frozen stations, the frozen calibration and the frozen cells, because the arm-B smoothing window looks at neighbouring days and late corrections arrive. The window is the last 30 days of the file as it stands. So the first extension, from the frozen build's end (2026-07-31, `FROZEN_END`), recomputed 2026-07-02 … 07-31 once, now with complete smoothing windows; days up to 2026-07-01 are kept as built. On the data root that extension went to 2026-10-24 (engine Task 2 report), so every later window starts after 2026-07-31 `[INF]`. Days up to 2026-07-31 are never filled from the sub-daily data (decision 4).
    - Checked `[DATA]` (engine Task 2 report): extending to 2026-10-24 leaves 1996-08-01 … 2026-07-01 equal to the frozen file (max abs difference 0.0 mm); 2026-07-31 differs by up to 2.07 mm, because its smoothing window was cut at the end of the frozen build.
    - **The file never gets shorter** `[INF]` (final review, 2026-11-16, from the code): when the last complete day moves back (a revision thins days), `extend_xema` recomputes the window up to the file's old last day and keeps the file's length. The bundle's `data_through.xema` is the file's last day, so it can be later than the last complete day until the last complete day reaches the file's end again. Forecasts use rain only up to `weather_end` (decision 7), and a newest computable week earlier than the newest live week blocks (decision 14).
3. **Complete XEMA day** (owner, 2026-11-13). A day after 2026-07-31 counts when the frozen stations with a rain value that day are at least `XEMA_COMPLETE_SHARE = 0.8` of the *active* frozen stations, those with a value in the 365 days before (`ACTIVE_DAYS`). Rain is used up to the last day of the unbroken run of complete days from 2026-08-01 (`rain_arms.last_complete_day`). Why: no day reaches 80% of all 236 stations (Context).
4. **Holes of the daily mirror filled from the sub-daily data** (owner, 2026-11-13; engine Task 13).
    - A hole is a day after 2026-07-31 that is not complete but has a later complete day; the thin days at the end of the mirror (its normal delay) are not holes.
    - Source: the network's sub-daily dataset (`nzvn-apee`, variable 35: rain of each 30-minute period, stamped at the start of the period, UTC). A station-day counts only with all its readings of the day (48 for period base `SH`, 24 for `HO`); readings flagged not valid are dropped first (`xema.subdaily_day_totals`).
    - Check first: on the last complete day before the first hole, at least `FILL_CHECK_SHARE = 0.95` of the stations with both values must agree within `FILL_CHECK_TOL_MM = 0.2` mm. A failed check removes the holes' days from the sub-daily file and blocks `update`.
    - The mirror's value always wins; days up to 2026-07-31 are never filled. The days that used sub-daily values are recorded in the file attribute `subdaily_days` and in the run log (`xema_filled_days`).
    - Measured `[DATA]`: sub-daily day totals equal the daily values within 0.1 mm at 187 stations on 2026-10-03, 10-04 and 10-19 (changelog, 13 November). On the clone, the fill of 2026-10-25 … 10-28 passed its check on 2026-10-24 (186 stations, 98.9% within 0.2 mm); afterwards 180 frozen stations had a value on each of the four days (daily/sub-daily 1/179, 0/180, 0/180, 4/176), and the last complete day moved from 2026-10-24 to 2026-11-11 (engine Task 13 report).
    - Inside the frozen period, 2026-03-26 has a rain value from 2 frozen stations, out of the 183 frozen stations with a value in the 365 days before it (2025-03-26 … 2026-03-25) `[DATA]`. Counted on 2026-11-14 with a scratch script (`t11_check_0326.py`, not committed) reading `stations.xema_daily()` on the data clone. It stays as built.
5. **Temperature tail from the CDS hourly product** (design §5.3; details builder).
    - For the days Earth Data Hub lacks, `cds.fetch_tail` requests `reanalysis-era5-land` month by month: `2m_temperature` at all 24 hours and `total_precipitation` at 00 UTC. A request reaching past the newest published hour fails, so the end steps back one day at a time, at most 10 times.
    - Reduction, the same as the Earth Data Hub series: Tmax and Tmin are the maximum and minimum of the 24 hourly `t2m` of a UTC day; the rain of day D is `tp` at 00 UTC of D + 1, because ERA5-Land accumulates from 00 UTC `[INF]` (`cds.py`). The CDS daily statistics product omits precipitation (ADR-0013) `[DATA]`.
    - Stored in `data/raw/era5land/cds_tail.nc`. `update` fetches from the later of the Earth Data Hub end + 1 day and the tail's end − 6 days, to today.
    - `era5land.load_daily` serves Earth Data Hub days up to its end and tail days after it; it raises on a gap, or when a land point lacks tail values, instead of dropping the point.
    - Grid `[DATA]` (engine Task 3 report): the local Earth Data Hub files hold 28 × 36 points while `era5land.bbox()` spans 29 × 37 (float noise in the Zarr coordinates made the original slice drop the north row and the east column). The tail is cropped to the local grid; 622 land points with and without the tail.
6. **Monthly Earth Data Hub replacement and the overlap gate** (design §7, call 13; gate placement builder).
    - When Earth Data Hub's remote end is after the local one, `update` re-fetches from the local end − 31 days (`era5land.refresh_edh`), replacing those days in the local Earth Data Hub files. From then on `load_daily` serves those days from Earth Data Hub, so the stored state converges on what a rebuild would give. Live files are not touched.
    - **Overlap gate:** every `update` run that finds a tail compares it with the Earth Data Hub files on their shared days (`era5land.tail_overlap`). It fails when Tmax or Tmin differ by more than `TEMP_OVERLAP_MAX_K = 0.25` K anywhere; rain does not decide. Earth Data Hub stores hourly `t2m` within 0.125 K of the CDS ([sources](../data/sources.md)) `[DATA]`.
    - A failure with at least one shared day blocks **every** run until a person checks and deletes `cds_tail.nc`; zero shared days block nothing. Why `[INF]`: checked only after a refresh, the block would last one run, and the next run would forecast from tail days of the same source that just disagreed.
    - Measured `[DATA]` (engine Task 3 report): the local Earth Data Hub end moved from 2026-10-11 to 2026-10-31 after a refresh, earlier days unchanged; the tail, requested to 2026-11-13, covered 2026-09-21 … 2026-11-07; over 41 shared days the largest differences were 0.0156 K (Tmax), 0.0159 K (Tmin) and 0.0075 mm (rain).
7. **Publication waits for ERA5-Land temperature** (owner, 2026-11-13). Week *w* is computed once both inputs reach the Sunday before it: `weather_end = min(XEMA last complete day, ERA5-Land end)`, and the newest week is the Monday after the latest Sunday on or before `weather_end` (`forecast.last_forecast_week`). With the CDS delay that is about Saturday of week *w* `[INF]` (design §3). M2's inputs stay as validated. When a week waits, the run log's `waiting` field names the week and the input it waits for.
8. **Hindcast, write-once live archive, labels and an honest clock** (design §5.3; details builder).
    - Under `data/forecast/`: `hindcast/season=YYYY.parquet` (every cell-week of a season, overwritten when inputs change), `live/week=YYYY-MM-DD.parquet` (one week as first computed), `runs/<run_id>.json` (one log per run).
    - A live file is written once, through a hard link that fails if the file exists; it is never opened for writing again. A season of 2026 or later reads its predictions from the live files and its finds from the hindcast (newest GBIF).
    - Forecasts, rain and bundle stay on the 6,455 frozen cells, even if the weekly table gains cells from late GBIF records (`forecast.rows`).
    - **The frozen path's own cell → point map** (decided 2026-11-17, open point 2; method builder, plan 4 Task 1b). `forecast.rows` maps each frozen cell to its nearest ERA5-Land land point with `grid.cell_point_map` on the points of the weather it loaded, the function `table.build` uses for its own cells; `extend_xema` places the frozen cells at their H3 centres (`grid.centroids`, the coordinates that function writes). Neither reads `h3r7_cell_point.parquet` any more, so a newer GBIF download that drops a frozen buffer cell from the table's cells no longer stops the daily run `[INF]`. `table.build` and `build_xema` are unchanged, so the training gates are not touched.
    - Checked `[DATA]` (data clone, 2026-11-17, read only): the computed map equals `h3r7_cell_point.parquet` on all 6,455 frozen cells, with 622 points in every window tried and in the whole table; the centres equal its `cell_lat` and `cell_lon` bit for bit; the map costs 0.07–0.09 s per call.
    - Labels (seasons run August–July; a week is identified by its Monday): `training` (season ≤ 2022), `test` (2023–2025), `live` (season ≥ 2026, computed on or before the week's Sunday, UTC date), `retro` (season ≥ 2026, computed later: a launch backfill or an outage). `retro` weeks are written once like `live` ones and are left out of live scoring (design §7, call 10). Each week also says whether it starts September–December, the evaluated window.
    - `computed_at` always comes from the real clock; `rovellons update --today` only moves the date-driven logic (builder).
9. **Forest mask** (owner, 2026-11-13). A cell's forest share is its CORINE 312/313 pixels of the 20 m basal-area grid × 400 m², divided by the cell's own area (`h3.cell_area`), capped at 1 (`frozen.build_cells`). Cells with a share of at least `FOREST_MIN_SHARE = 0.10` are shown and ranked: 3,387 of 6,455 `[DATA]` (`rovellons freeze m2`). Dividing by the global mean hexagon area gave 3,362 (changelog, 13 November).
10. **Web data bundle and the change rule** (builder; format left to the builder, design §8).
    - `manifest.json` and `cells.json` are plain JSON; each season is `seasons/{season}.json.gz` (weeks, `p_e4`, cells outside the area of applicability, finds) plus `seasons/{season}.detail.json.gz` (interval, pushes, 28-day rain), compact JSON gzip-compressed at level 9 with `mtime=0`, so equal content gives equal bytes. Only forest cells, in H3 string order.
    - Why gzip `[DATA]`: one season takes 2.67 MB as plain JSON and 0.65 MB gzipped, so 30 seasons take ≈ 80 MB against a 50 MB budget, or ≈ 19 MB gzipped (changelog, 13 November).
    - Probabilities are integers in 1/10,000: `p_e4 = round(p·1e4)`, `lo_e4 = floor(p_lo·1e4)`, `hi_e4 = ceil(p_hi·1e4)`, clipped to 0–10,000, so `lo_e4 ≤ p_e4 ≤ hi_e4` and no small probability is lost `[INF]`.
    - `bundle.write` builds in a temporary directory, validates (schemas, shapes, contiguous weeks, live-file hashes, `BUNDLE_MAX_BYTES = 50_000_000`, `SEASON_MAX_GZIP_BYTES = 1_000_000`), checks that every `live_sha256` entry of the previous bundle is kept with the same hash (it may add weeks; final review, 2026-11-16), and only then swaps it in. The JSON Schemas live in `contracts/bundle/` (`rovellons contract export`); every field carries a description, enough to decode the bundle, and `contracts/README.md` states the decode rules (final review M2).
    - The manifest's `model` names the pickle that produced the forecasts (`pickle_sha256`), the committed one (`frozen_sha256`) and `accepted_differences` (decision 1). `update` passes the loaded model; a standalone `rovellons bundle` reads the digest from `store_provenance.json` and refuses without it. Adding these fields left `schema_version` at 1: the website is not built yet (builder, final review 2026-11-16).
    - **Content hash:** SHA-256 over every file, season files decompressed, with the manifest's `generated_at`, `run_id` and `data_through` blanked. A run is `published` when the hash differs from the last `published` or `no-change` run, else `no-change`. So a day on which only input dates moved publishes nothing (design §5.5: no new week and no new finds is no change) `[INF]`.
    - The attribution in the manifest states no XEMA licence, because its terms are not yet checked ([sources](../data/sources.md)).
11. **Area of applicability** (method choices builder `[INF]`; mask required by ADR-0008).
    - Approach: a dissimilarity index to the training data in predictor space, as named in [validation](../modeling/validation.md) (Meyer & Pebesma 2021). That paper has no note in `docs/literature/`; nothing is claimed about it beyond that page.
    - Choices `[INF]` (`aoa.py`): predictors `tmax_14d`, `tmin_14d`, `p_28d`, `oct_p`, `week_sin`, `week_cos`, `clim_tmax`; standardised with the training means and population SDs, equal weights; training points are the 8,143 rows `fit_m2` fits on. DI = distance to the nearest training point ÷ the mean distance over all pairs of training points (`d_mean`). Threshold = Q75 + 1.5·IQR of the training DI, each training point's DI taken to the nearest training point in another spatial fold (10 folds). Inside when DI ≤ threshold. A missing predictor raises; a row is never marked by default.
    - Measured `[DATA]` (`rovellons freeze aoa`; engine Task 6 report): `d_mean` 3.49198, threshold 0.17677. Training DI: median 0.0791, Q75 0.1056, Q95 0.1633, maximum 1.2162; 3.49% of training points above the threshold.

    | Forest cell-weeks | Share outside |
    |---|---|
    | Seasons 2023–2025, weeks starting September–December | 15.19% of 179,511 |
    | Seasons 2023–2025, all weeks | 11.28% of 528,372 |
    | Training seasons 1996–2022, weeks starting September–December | 14.24% of 1,595,277 (8.9% in 2017 to 25.9% in 2003) |
    | 2026-08-03 … 2026-11-02 | 12.44% of 30,483 |
    | Extremes by month, 2023–2025 | November 2024 44.2%; December 2024 36.4%; December 2025 35.2%; September 2025 0.2% |

    - For the points outside in 2023–2025, the largest mean standardised offsets to the nearest training point are October rain `oct_p` (0.407), then `clim_tmax` (0.357), then `p_28d` (0.323) `[DATA]`.
    - **Caveat `[INF]`:** training cell-weeks fall outside at about the same rate as test-season ones (14.24% vs 15.19%). The training points are only the cell-weeks where observers recorded fungi, so "outside" partly measures distance from where people looked, not only new weather.
12. **Rebuild from public sources** (design §5.3, §5.5; details builder; engine Task 10).
    - `rovellons rebuild --root PATH` runs only in a fresh, empty data root. Steps: with `--live-from`, the live archive (below); boundary and DEM; the two frozen GBIF downloads by key; Earth Data Hub rain and temperature; the full XEMA mirror; the weekly table with the frozen GBIF keys; elevation; folds; `rain_xema.nc` to 2026-07-31 with the frozen stations; the M2 refit; the comparison; the pickle, its sidecar and the area of applicability; new GBIF downloads; `update --full`.
    - **Gate:** the refit's predictions on the reference rows, the cells' `clim_tmax` and the XEMA station list must equal the frozen ones within `REFERENCE_TOL`. A mismatch stops the run (exit code 3).
    - A refit on another machine pickles to other bytes `[INF]`, so `rebuild` writes a sidecar `m2_model.rebuilt.json` with the new pickle's SHA-256 and the comparison. `frozen.load()` then accepts that pickle under the load rule of decision 1, including the widened tolerance for accepted differences.
    - `--accept-differences` goes on after a mismatch only with equal stations, the same cells with `clim_tmax` within `REFERENCE_TOL` (final review, 2026-11-16; before, the cell set was not bounded), and a reference difference of at most `ACCEPT_MAX = 0.001` in probability; beyond that the model must be frozen anew. An acceptance is recorded in the sidecar and the log, and must be logged by hand in the [changelog](../research/changelog.md).
    - Before the pickle and the area of applicability are written, the table's GBIF keys and training counts must be the committed manifest's (decision 1, `frozen.check_training`).
    - **`--live-from ARCHIVE` keeps the published live archive** (decided 2026-11-17, open point 10; details builder, plan 4 Task 1b). `ARCHIVE` holds `live/week=YYYY-MM-DD.parquet` (the store's names) and the `manifest.json` of the bundle published with them.
        - It runs as the first step (`live_archive`), so a wrong archive costs seconds, not a whole rebuild `[INF]`. Every file is checked against the manifest's `live_sha256` first: a listed week without its file, a file with another SHA-256 and a file the manifest does not list each stop the run, naming the week, before anything is copied.
        - Files are copied write-once through the store's hard-link helper and hashed again. The log's `live_copied` lists the weeks in the store so far, also when a copy fails part-way (`[]` when the check refuses; `null` without the option).
        - The final `update --full` writes live files only for the weeks the archive lacks (it skips weeks that have a file), so the copied files stay byte-identical.
        - Synthetic tests only; no real run yet (open point 11).
    - **A guard's refusal** (the freeze guard's `TrainingMismatch`, an archive that does not match its manifest) is logged as a failed step and raised as `RebuildFailed`; the command prints the rebuild summary and exits with code 1. Exit codes of `rebuild`: 3 refit mismatch, 2 final update blocked, 1 refused step.
    - **Memory of the rain step** `[DATA]` (engine Task 10 report; comments in `rebuild.py`): days per chunk do not bound it (5.85 GB at 1,500 days, 6.40 GB at 1,000, with 1,500 cells per call); cells per interpolation call do (2,191-day build: 6.42 GB at 1,500 cells, 2.74 GB at 500, outputs bit-identical). The peak builds up inside the day loop, not in loading (0.6 GB) or writing. With `CELL_CHUNK = 500` the full build took 2,707 s at 3.19 GB, under the design's 5 GB per step, and equalled the frozen `rain_xema.nc` (max abs difference 0.0 over 10,957 days × 6,455 cells). The same 500 cells per call now apply to `extend_xema` and to the whole frozen-station path: `rebuild.CELL_CHUNK` is `rain_arms.FROZEN_CELL_CHUNK = 500`, and `rain_arms.build_xema` and `extend_xema` default to it when given a station list `[DATA]` (code at commit 82e01cf). Measured on 2026-11-16, `extend_xema` alone in its own process: 5.41 GB at 1,500 cells and 2.73 GB at 500, output file byte-identical `[DATA]` (engine Task 12b; comment on `FROZEN_CELL_CHUNK`). An earlier version of this text said `update` kept 1,500 cells per call; that was wrong after Task 12b and is corrected here.
    - The rebuild log's per-step memory is the process high-water mark so far (`peak_rss_bytes_so_far`), not each step's own use. The full rebuild has not been run: only the rain step was measured.
13. **Pushes and bands** `[INF]` (design §5.4 and §7 call 11; thresholds builder).
    - Each prediction carries the logit contribution of each term group. The push baseline is the mean contribution per cell × ISO week over the training seasons (≤ 2022), saved in a full run (`forecast/model/push_baseline.parquet`). A term (rain, October rain, Tmax, Tmin) pushes up when its contribution exceeds the baseline by more than `PUSH_LOGIT = 0.2`, down when it is more than 0.2 below; the four pushes are coded in base 3 (0–80). ISO week 53 falls back to the mean of the cell's weeks 52 and 1.
    - Five bands on one fixed scale: thresholds are the 20th, 40th, 60th and 80th percentiles (`method="higher"`) of `p_e4` over forest cells, weeks starting September–December, seasons 1996–2025, from the hindcast. A cell-week's band is the number of thresholds ≤ its `p_e4` (0–4). They are frozen once in `bands.json`; `update` blocks without it.
    - **A re-freeze leaves the bands stale** `[INF]` (final review, 2026-11-16): `bands.json` comes from the hindcast of the model frozen at the time, and nothing recomputes it. After a new freeze the owner must run `freeze bands` again, after the first full `update`, and commit it; that changes the map's bands.
14. **The `update` run** (design §5.3, §5.5; details builder; `update.py`).
    - Order: fetches; the overlap gate; XEMA extension; the weekly table with the newest GBIF downloads; the newest computable week; the live archive check; predictions season by season; new live files; the bundle; the change rule. GBIF downloads are requested by the weekly job, not here.
    - **Fetch failures** (XEMA, sub-daily, CDS, Earth Data Hub) are recorded in the run log (`fetch_errors`) and the run goes on with the data on disk; the gates of decisions 3 and 7 decide what can be computed, so a week is never computed from partial data. Error texts are scrubbed of credentials. `--no-fetch` makes no network call.
    - **Blocks** (run log `status: "blocked"`, exit code 2; nothing new is published): a failed sub-daily fill check; a failed temperature overlap; a newest computable week earlier than the newest live week; a live file listed in the previous bundle's `live_sha256` that is missing or has another SHA-256 ("live archive changed: …"; checked before the store is written, so the week is not written again with new values under a `retro` label; final review 2026-11-16; without a previous bundle there is nothing to compare, so the check rests on the bundle being kept `[INF]`); a missing frozen file ("frozen model missing: …") or a frozen model that fails `load()`; a missing or unreadable `aoa.npz`; a missing `bands.json`; an invalid bundle, including one that drops or changes a previous `live_sha256` entry (the previous bundle stays).
    - **Full or incremental:** a run re-predicts every season with `--full`, with no hindcast or push baseline, or when `forecast/model/store_provenance.json` (SHA-256 of the pickle actually loaded, committed or rebuilt, of `aoa.npz` and of `cells.json`) is missing or differs, i.e. after a re-freeze or when a rebuilt pickle replaces the committed one. The provenance file is written only after every season, so a crashed full run is followed by another full run. Otherwise the run re-predicts the newest season, the one before and any missing one, and refreshes the finds of the others.
    - **Checks in the run log** (final review, 2026-11-16): `checks` records what passed, `null` when not reached or not run: `reference_max_abs` (from `load()`), `xema_fill` (day, stations and share of the sub-daily fill check; `null` also when there was no hole), `tail_overlap` (`null` also without a CDS tail) and `live_archive` (`"ok"`, or `"no previous bundle"`). The top-level `tail_overlap` of the earlier logs stays.
    - A second run on the same day leaves live files byte-identical and reports no change (`test_update_twice_is_a_no_op`); with the temperature tail missing, nothing new is published and the log says why (`test_update_waits_for_temperature`).
    - **Days read per prediction call** (decided 2026-11-17, open point 8; windows builder, plan 4 Task 1b). Each `forecast.rows` call (one season, in the baseline pass and in the predictions) reads only the days its weeks need:
        - ERA5-Land from 14 days before its first week to the last cutoff: the 14-day temperature means end on the cutoff (`era5land.load_daily(first, last)`);
        - XEMA rain from the earlier of 28 days before its first week and 1 August of the first cutoff's season (the season and October totals count from it) to the last cutoff (`m2.xema_daily(first, last)`).
        - Without a window both functions are unchanged, so `table.build` and the training code's `m2.with_xema_rain` keep their outputs. The windowed `load_daily` keeps the same points (those complete over the whole period, found on the gridded arrays) and still checks the CDS tail.
    - **The output did not change:** over the whole hindcast (31 seasons) the largest absolute difference in `p` against the store of 2026-11-16 is 0.0; all 31 seasons are bit-identical `[DATA]` (run A of 2026-11-17, Consequences). Why:
        - the temperature means do not depend on where the series starts: equal bit for bit for starts 14, 15 and 21 days before the first week of seasons 1996, 2010 and 2026 `[DATA]` (data clone, 2026-11-17);
        - the rain totals are differences of float64 running sums, which are exact on `rain_xema.nc` of 2026-11-16: every value is a multiple of 2^-29 mm and the largest cell total, 48,938 mm, needs 45 of the 53 bits `[DATA]`. Days appended later by `extend_xema` need not keep that property; the windowed sums can then differ from whole-file sums in the last bits (order 10^-11 mm), far below the 1e-9 gate on `p`, and the same in every run, because a season's window start is fixed by its first week `[INF]`.

## Consequences

- **The ADR-0008 live check stays possible:** live files are never rewritten, and `retro` weeks are kept apart.
- **Weeks appear around their Saturday,** later when an input is late; the run log's `waiting` says which input holds the week.
- **A day that can never be completed stops the forecast.** If a day after 2026-07-31 is neither complete in the mirror nor fillable from the sub-daily data, `last_complete_day` stays before it until the data arrive (builder, `[INF]`).
- **Some blocks need a person:** a failed temperature overlap (check and delete `cds_tail.nc`), a failed sub-daily check, a model that fails `load()`, a live archive that changed (restore the listed live files, for example from the bucket copy).
- **Late GBIF records** update the finds of past weeks in the hindcast and the bundle; predictions do not change.
- **The map greys large areas late in some seasons:** two measured cases, neither a bound: 44.2% of the forest cell-weeks of November 2024 (decision 11 table, engine Task 6 report) and 53.0% of the forest cells in the week of 2026-11-02 (bundle, 2026-11-16; open point 9) `[DATA]`.
- **Cost:** predicting one season (335,660 rows) takes 1.4 s and about 1.8 GiB of extra memory per chunk (`PRED_CHUNK_ROWS = 400_000`) `[DATA]` (engine Task 5 report).
- **First local runs** (2026-11-16, macOS Darwin 25.6.0 arm64, a clone of the data root; the runner is Linux, so memory is an indication `[INF]`): the commands were `/usr/bin/time -l … rovellons update [--full]`, `freeze bands`, `bundle` and `bundle --validate-only`. Wall time is `real` and peak memory `maximum resident set size` of `/usr/bin/time -l`; statuses and counts are from the run logs under `forecast/runs/`. All `[DATA]` (engine Task 12 run numbers).

| Run | Command | Code at | Status (exit) | Wall | Peak RSS |
|---|---|---|---|---|---|
| 1 | `update --full` | cdcfce9 | `blocked`, "bands missing" (2); expected, the bands need the hindcast | 922 s | 7.24 GB |
| 2 | `update` | 6e952f3 | `published` (0); 2 seasons recomputed | 156 s | 6.17 GB |
| 3 | `update` | 6e952f3 | `no-change` (0) | 83 s | 6.65 GB |
| 4 | `update` | 82e01cf | `no-change` (0), same bundle hash | 105 s | 4.78 GB |
| 5 | `update --full` | 82e01cf | `no-change` (0), same bundle hash, 31 seasons predicted again | 733 s | 7.44 GB |

| Item | Result (command, 2026-11-16) |
|---|---|
| Inputs at run 1 | XEMA rain complete to 2026-11-14; ERA5-Land to 2026-11-10 (Earth Data Hub to 2026-10-31, CDS tail to 2026-11-10); GBIF downloads created 2026-10-28; no fetch errors (`update --full`, run log) |
| Weeks | 1,559 added (1996-12-30 to 2026-11-09), 31 seasons; each hindcast file holds 6,455 cells × its weeks; last computable week 2026-11-09 (`update --full`, run log and store) |
| Live files | 15 written, weeks 2026-08-03 to 2026-11-09, all `retro` (computed after each Sunday); none `live` yet; byte-identical after runs 2 to 5 (SHA-256 comparison) |
| Waiting | "the week of 2026-11-16 needs weather to 2026-11-15; temperature (ERA5-Land) ends 2026-11-10, rain (XEMA) is complete to 2026-11-14" (runs 3 to 5) |
| Band thresholds | 144, 293, 513, 870 (`freeze bands`; commit 6e952f3) |
| Bundle (after run 2; run 5 rewrote `manifest.json` by 14 bytes, 20,840,582 bytes on disk, same content hash) | 64 files, 20,840,568 bytes of 50,000,000; largest season file `2019.json.gz` 194,253 bytes, largest detail file `2019.detail.json.gz` 534,157 bytes, of 1,000,000 each (`bundle`, `bundle --validate-only`: no errors) |
| Latest week (2026-11-09, `retro`) | forest cells per band 0 to 4: 41, 264, 871, 954, 1,257; 1,466 of 3,387 (43.3%) outside the area of applicability (bundle) |
| Season 2026, weeks starting September to November | `p_e4` over forest cells: minimum 11, median 486, maximum 2,258 (bundle; 10 weeks) |

| Local check (design §5.9) | Result |
|---|---|
| Reference predictions of the frozen model | `frozen.load()` passes, maximum reference difference 0.0 (tolerance 1e-9); python, pygam, numpy, scipy, scikit-learn and polars equal the manifest's versions |
| CDS vs Earth Data Hub | 41 shared days; maximum difference 0.0156 K (Tmax) and 0.0159 K (Tmin), limit 0.25 K; rain 0.0075 mm; `ok` (`tail_overlap` of run 1) |
| XEMA extension vs the frozen build | `rain_xema.nc` equals the frozen copy on 1996-08-01 to 2026-07-01: maximum absolute difference 0.0 mm over 10,927 days × 6,455 cells (gate 1e-6) |
| Sub-daily fill | `subdaily_days` = 2026-10-25 to 10-28; the check of 2026-11-13 gave 186 stations, 98.9% within 0.2 mm; run 1 filled no day |
| Bundle budgets | 20.8 MB of 50 MB; largest file 0.53 MB of 1 MB |
| Forest cells | 3,387 in the bundle's `cells.json` (gate 3,387) |
| `processed/final.json` | SHA-256 76363e7f…a74ef before and after; the final evaluation was not run |

- **Memory on 2026-11-16:** the daily `update` peaked at 4.78 GB `[DATA]` (run 4, one run; runs 2 and 3 on the same code differed by 0.5 GB); before the change to 500 cells per call it peaked at 6.17 to 6.65 GB (runs 2 and 3). `update --full` peaked at 7.44 GB (run 5, one run); the 500-cell change did not lower it (7.24 GB in run 1). Run 5 ran with code at 82e01cf; ad1dc93, made while it ran, changes only a comment and a test. Superseded by the runs of 2026-11-17 below.
- **Runs after the engine fixes** (2026-11-17, plan 4 Task 1b; same machine, same clone, same method: `/usr/bin/time -l`, peak = `maximum resident set size`; code at `ce1d359`, the run logs' `git_commit`). Runs A and B used `--no-fetch`, so they had the inputs of the store of 2026-11-16 and isolate the code change. All `[DATA]` (Task 1b run numbers).

| Run | Command | Status (exit) | Wall | CPU (user + sys) | Peak RSS |
|---|---|---|---|---|---|
| A | `update --full --no-fetch` | `no-change` (0), 31 seasons recomputed | 1,011 s (run log) | not timed | not measured |
| B | `update --full --no-fetch` | `no-change` (0) | 1,393 s | 266 s + 38 s | 4.43 GB |
| C | `update` (with fetch) | `no-change` (0) | 1,231 s | 81 s + 18 s | 4.44 GB |

| Item | Result |
|---|---|
| Bundle hash | runs A, B, C and the last run of 2026-11-16: `e9dcf118…722aa1`, unchanged; hence `no-change`, not the `published` the plan expected |
| Hindcast gate | after run A, all 31 seasons against a copy made before it: same keys, largest difference in `p` 0.0, 31 of 31 bit-identical (gate ≤ 1e-9) |
| Live files | 15 before, 15 after runs A, B and C; none changed, none new |
| Checks of run A | `reference_max_abs` 0.0; `tail_overlap` 41 days, 0.015625 K (Tmax), 0.015869 K (Tmin), ok; `live_archive` "ok" |
| `processed/final.json` | SHA-256 `76363e7f…a74ef`, unchanged |
| Waiting | the week of 2026-11-16 needs weather to 2026-11-15; rain complete to 2026-11-14; temperature to 2026-11-10 (A, B) and 2026-11-11 after the fetch of C |

| Against 2026-11-16 | Then | 2026-11-17 |
|---|---|---|
| `update --full`, peak RSS | 7.44 GB (run 5) | 4.43 GB (run B) |
| `update --full`, CPU user + sys | 1,261 s + 417 s (run 5) | 266 s + 38 s (run B) |
| Daily `update`, peak RSS | 4.70–4.88 GB (runs 4, final-1, final-2) | 4.44 GB (run C) |
| Daily `update`, CPU user + sys | about 119 s + 31 s | 81 s + 18 s |
| One `forecast.rows` call, whole season (fresh process, `ru_maxrss`), seasons 1996 / 2010 / 2026 | 4.53 / 3.99 / 3.81 GB; 9.0 / 16.2 / 13.9 s | 0.78 / 0.89 / 0.64 GB; 1.3 / 1.3 / 1.1 s |

- **Wall times of 2026-11-17 are not comparable** with those of 2026-11-16 (733 s and 922 s for the full run, 83–156 s for the daily one): the machine's power log has sleep and wake entries during the runs `[DATA]`, and run C also waited on the network. That the longer wall comes from that and not from the code is `[INF]`; CPU time is the comparable measure, and it fell.
- **Memory now:** the full and the daily run peak at the same level, 4.43 and 4.44 GB `[DATA]`, under the design's about 5 GB. `[INF]` from measurements of the parts, not of the full run: the peak is no longer set by `forecast.rows` but by a step both runs share; the weather part of `table.build` alone (whole history, unchanged) peaks at 3.61 GB, and `era5land.load_daily()` of the whole table alone at 3.90 GB `[DATA]` (data clone, 2026-11-17). These are macOS figures, indications for the Linux runner `[INF]`.
- **Memory is not the owner's constraint on this machine; disk is** (owner, 2026-11-17); the runner's 7–8 GB is the memory constraint ([ADR-0022](0022-cloud-hosting.md)). The forecast store takes 393 MB: hindcast 365 MB, bundle 20 MB, the 15 live weeks 3.8 MB, model 3.6 MB `[DATA]` (`du`, 2026-11-17). Only the live archive grows, by about 0.25 MB a week `[INF]` (3.8 MB / 15 weeks).

## Alternatives considered

- **Refit M2 on newer seasons:** a non-goal of this round (design §2); it would need a new ADR.
- **Publish around Tuesday** by filling the last days with XEMA temperature: rejected for now by the owner (2026-11-13); a possible later hypothesis with its own ADR (design §3).
- **CDS daily statistics for the tail:** they omit precipitation (ADR-0013) `[DATA]`.
- **80% of all 236 frozen stations for a complete day:** no day of 1996–2026 reaches it `[DATA]`; rejected by the owner (2026-11-13).
- **Leave mirror holes unfilled:** forecasts would stop at 2026-10-24 until the mirror is repaired `[DATA]` (engine Task 13 report); the owner chose the fill (2026-11-13).
- **Overlap check only after a refresh:** the block would last one run (decision 6).
- **Overwrite live weeks when inputs are revised:** it would lose the ADR-0008 live check (design §2, G7).
- **Plain JSON season files:** ≈ 80 MB for 30 seasons, over the 50 MB budget `[DATA]`.
- **Input dates inside the content hash:** every new day of data would publish a new bundle with the same forecast `[INF]`.

## Open points for the owner

Points 2, 5, 8, 9 and 10 were decided on 2026-11-17: the owner left them to the controller of the engine session and accepted the result the same day. Each remains this project's choice `[INF]`. Points 2, 8 and 10 were built the same day ([plan 4, Task 1b](../superpowers/plans/2026-11-13-4-cloud.md), branch `feat/engine-fixes`) and now live in the decisions; their numbers stay so that other texts can cite them. The other points stay open.

1. **`ACCEPT_MAX = 0.001`:** the largest reference difference `--accept-differences` may let through.
2. **A frozen buffer cell could vanish from the cell → point map.** Done on 2026-11-17, see decision 8 (the frozen path's own map). This item had replaced "`--accept-differences` does not bound the cell set", fixed in the review of 2026-11-16 (decision 12).
3. **The persistent overlap block** of decision 6: it holds every run until a person acts.
4. **Input dates outside the content hash** (decision 10): the website's "data through" dates can lag until the next content change ([ADR-0022](0022-cloud-hosting.md)).
5. **The continuity rule's consequence:** one day that can never be completed stops the forecast (Consequences). A rule for such days is not written.
    - **Decided (2026-11-17):** the stop stays, and no automatic rule is written now. A day that can never be completed is handled by a person; the rule is written from the first real case. Cost if wrong: the forecast stops until someone acts (the failed-run email of [ADR-0022](0022-cloud-hosting.md) decision 6 is the alarm).
6. **`PUSH_LOGIT = 0.2` and the band percentiles** (decision 13) are this project's choices `[INF]`.
7. **The area-of-applicability choices** (decision 11) and a literature note for Meyer & Pebesma 2021, which `docs/literature/` lacks.
8. **Memory of `update --full`.** Done on 2026-11-17, see decision 14 (days read per prediction call) and the runs of 2026-11-17 in Consequences: 4.43 GB instead of 7.44 GB `[DATA]`.
9. **Forest cells outside the area of applicability in November 2026:** 53.0% in the week of 2026-11-02 and 43.3% in the week of 2026-11-09 `[DATA]` (bundle, 2026-11-16). Whether the map shows such a share greyed is a product decision (decision 11; compare the 44% of November 2024 in Consequences).
    - **Decided (2026-11-17):** the map follows the design as written: cells outside the area are greyed with a note and left out of "a prop meu", whatever their share. The threshold of decision 11 is not changed, and no rule is added for November. ADR-0008 requires the mask, and a tuned threshold would hide where the model has no training conditions `[INF]`. Cost if wrong: in late November about half of the forest cells show no value.
10. **A rebuild could not keep the live archive as built.** Done on 2026-11-17, see decision 12 (`--live-from`); what is still open about it is point 11.
11. **`rebuild --live-from` has not run on real data, and the bundle cannot say which pickle predicted an archived week** (plan 4 Task 1b, 2026-11-17).
    - The option is exercised only by synthetic tests `[DATA]`; its first real use is the cloud rebuild ([plan 4, Task 5](../superpowers/plans/2026-11-13-4-cloud.md)).
    - `[INF]` from reading the code: nothing in the final `update` or in `bundle.write` refuses archived live files written under another pickle. Live files carry no model hash; in the fresh root there is no previous bundle, so `update`'s live archive check reports "no previous bundle" and `bundle.write` has no previous `live_sha256` to keep; `store_provenance.json` covers the hindcast, not the live files; the bundle's validator checks only that each listed live file exists with its hash and belongs to a week of the bundle. The one refusal that can hit is decision 14's block when the archive's newest week is after the rebuilt data's newest computable week.
    - `[INF]` The gap that follows: the new bundle's `model.pickle_sha256` names the rebuilt pickle, while the archived weeks were predicted by the previous one (named in the archive's own `manifest.json`). With a refit that passes the gate the two agree within `REFERENCE_TOL` on the reference rows; with `--accept-differences` (up to `ACCEPT_MAX`) the archived weeks keep the old model's values and the new bundle does not record it. Options: record the archive manifest's `model` block in the rebuild log, or refuse `--live-from` together with accepted differences.
