# pipeline/

Python package `rovellons` (src layout, uv; [ADR-0014](../docs/adr/0014-pipeline-project-layout.md)). It ingests public data, builds the H3 × ISO-week table, trains and validates the models, and runs the live M2 forecast ([ADR-0023](../docs/adr/0023-live-operation.md)). The data root is `data/` unless `ROVELLONS_DATA` points elsewhere.

Run everything from the repository root:

```sh
env -u VIRTUAL_ENV uv run --project pipeline rovellons --help
env -u VIRTUAL_ENV uv run --project pipeline pytest pipeline/tests
```

| Step | Command | Output (gitignored) | Credentials |
|---|---|---|---|
| Catalonia boundary (ICGC, CC BY 4.0) | `rovellons ingest boundary` | `data/raw/boundary/` | none |
| GBIF *Deliciosi* (DOI download) | `rovellons ingest gbif deliciosi` | `data/raw/gbif/deliciosi/<key>/` | `.env` (see `.env.example`), run with `uv run --env-file .env` |
| GBIF all Fungi (target-group background) | `rovellons ingest gbif fungi` | `data/raw/gbif/fungi/<key>/` | same |
| ERA5-Land daily precipitation (Earth Data Hub) | `rovellons ingest era5-precip` | `data/raw/era5land/` | `~/.netrc` entry for `api.earthdatahub.destine.eu` (standard API key) |
| ERA5-Land daily Tmax/Tmin (Earth Data Hub hourly) | `rovellons ingest era5-temp` | `data/raw/era5land/edh_t2m_daily.nc` | same `~/.netrc` entry as precipitation |
| ERA5-Land live tail: CDS hourly product for the days Earth Data Hub lacks (ADR-0023) | `rovellons ingest era5-tail --start YYYY-MM-DD --end YYYY-MM-DD` | `data/raw/era5land/cds_tail.nc` | `CDSAPI_URL` and `CDSAPI_KEY` in the environment, or `~/.cdsapirc` |
| Meteocat XEMA daily rain, Tmax, Tmin (open-data portal) | `rovellons ingest xema` | `data/raw/xema/` | none |
| Holes of the daily XEMA mirror after 2026-07-31, filled from the sub-daily data after a check (ADR-0023) | `rovellons ingest xema-fill` | `data/raw/xema/subdaily_1300.parquet` | none |
| AEMET daily climatology, Catalan provinces (OpenData) | `rovellons ingest aemet --end YYYY-MM-DD` | `data/raw/aemet/` (daily windows as `daily/<start>_<end>.parquet`, all-string columns; `stations.json`) | `.env` `AEMET_API_KEY`, run with `uv run --env-file .env` |
| AEMET ROCIO_IBEB v2 daily precipitation grid, 1996-08 → 2022 (H10, ADR-0017) | `rovellons ingest rocio` | `data/raw/rocio/<archive>.nc` (subset to the ERA5-Land box) | none |
| ICGC MET-15 terrain model at 90 m (WCS, CC BY 4.0) | `rovellons ingest dem` | `data/raw/dem/icgc_met15_90m.nc` | none |
| Day-boundary check of station and gridded rain against ERA5-Land (H10) | `rovellons evaluate day-alignment` | printed | none |
| H10a rain accuracy of the arms at XEMA stations (daily and weekly) | `rovellons evaluate h10-accuracy` | `data/processed/h10_accuracy.json` | none |
| Arm-B interpolation vs meteoland on its example data (after `Rscript interp/meteoland_check.R utm` and `wgs84` in `reference/`) | `rovellons evaluate interp-check` | printed | none |
| Date-precision and data-quality diagnostics | `rovellons diagnose` | `data/processed/diagnostics.md` | none |
| H3 res 7 × ISO-week table, from the newest GBIF downloads unless pinned by key | `rovellons build table [--today YYYY-MM-DD] [--gbif-deliciosi KEY] [--gbif-fungi KEY]` | `data/processed/h3r7_week.parquet` | none |
| Elevation of each H3 cell (mean of 90 m samples, centroid height) | `rovellons build elevation` | `data/processed/h3r7_elevation.parquet` | none |
| Validation folds (ADR-0015: test seasons, H3 res-5 spatial blocks, climate clusters) | `rovellons build folds` | `data/processed/h3r7_folds.parquet` | none |
| Baselines, cross-validated on the training seasons | `rovellons evaluate baselines` | `data/processed/baselines.{md,json}` | none |
| M1 (ADR-0016): binomial GAM and boosting reference, tuned and cross-validated on the training seasons | `rovellons evaluate m1` | `data/processed/m1.json` | none |
| M1 partial effects and the effort-covariate sensitivity model (ADR-0015) | `rovellons evaluate effects` | `data/processed/m1_effects.json` | none |
| Pre-registered hypothesis tests on M1 (H1 lag blocks, H2 spread rain, H3 rain form and October hump, H4 autumn temperature × climate, H14 September step) | `rovellons evaluate hypotheses` | `data/processed/hypothesis_tests.json` | none |
| M2's XEMA rain per cell (ADR-0021), 1996-08-01 to `--end` (default 2026-07-31) | `rovellons build rain-xema [--end YYYY-MM-DD]` | `data/processed/rain_xema.nc` | none |
| M2's XEMA rain extended to `--end` with the frozen stations and calibration (ADR-0023) | `rovellons build rain-xema --extend --end YYYY-MM-DD` | same file | none |
| Freeze M2 for live use: the fit of the final evaluation, checked on reference predictions (ADR-0023) | `rovellons freeze m2` | `data/forecast/model/m2_model.pkl`; committed `pipeline/frozen/m2/{manifest,reference,xema_stations,armb_calibration,cells}.json` | none |
| Area of applicability of the frozen M2 | `rovellons freeze aoa` | `data/forecast/model/aoa.npz` | none |
| The website's four band thresholds, once, from the hindcast seasons 1996–2025 | `rovellons freeze bands` | `pipeline/frozen/m2/bands.json`, written after the first full hindcast, then committed (commit 6e952f3, 2026-11-16; thresholds 144, 293, 513, 870) | none |
| Daily, date-driven forecast run: fetch, extend the inputs, predict new weeks, write live files and the bundle. Exit code 2 when blocked | `rovellons update [--today YYYY-MM-DD] [--full] [--no-fetch]` | `data/forecast/{hindcast,live,runs,model,bundle}/` | CDS as for `era5-tail`; Earth Data Hub `~/.netrc` entry or `EDH_API_KEY` (none with `--no-fetch`) |
| Web data bundle, written and validated | `rovellons bundle [--validate-only]` | `data/forecast/bundle/` | none |
| JSON Schemas of the bundle | `rovellons contract export` | committed `contracts/bundle/*.schema.json` | none |
| Rebuild the whole state from public sources into a new, empty data root. `--live-from ARCHIVE` keeps a live archive: `ARCHIVE/live/` plus the `manifest.json` of the bundle it was published with, checked against its `live_sha256` and copied in first. Exit code 3 when the refit misses the frozen reference, 2 when the final update is blocked, 1 when a guard refuses a step (`RebuildFailed`: the training-table guard, or an archive that does not match its manifest; the summary is printed). Any other error, including a non-empty root, also exits 1, with a traceback | `rovellons rebuild --root PATH [--accept-differences] [--chunk-days N] [--live-from ARCHIVE]` | everything under `PATH` | GBIF (`.env`), Earth Data Hub and CDS as above |

`update --today` moves only the date logic; `computed_at` keeps the real clock.

The frozen files are committed, so `freeze m2` and `freeze aoa` refuse unless the weekly table names the committed manifest's two GBIF download keys and has its training counts (8,143 rows, 287 presence cell-weeks); `update` builds the table from the newest downloads, so build it pinned first: `rovellons build table --gbif-deliciosi 0011478-261023074918325 --gbif-fungi 0011477-261023074918325` (ADR-0023, decision 1). On the local data root the table was built by `update` from those same two downloads, so the guard passes today (final review, 2026-11-16); after the first new GBIF download it refuses, as intended. A new data root is made with `rovellons rebuild --root PATH`, which builds the table pinned. After a re-freeze, `update` makes a full run, and `freeze bands` must run again after it (the bands come from the hindcast). `--accept-differences` accepts a reference difference of at most 0.001, only with equal stations and cells, and must be logged in [the changelog](../docs/research/changelog.md).

`update` blocks (exit 2) when a live file listed in the previous bundle is missing or changed: restore the file. The check compares with the previous bundle's `live_sha256`, so deleting the bundle would get past it without restoring anything. A standalone `rovellons bundle` needs `forecast/model/store_provenance.json`, written by the first full `update`.

GBIF archives are converted once to `<key>.parquet` next to the zip (zstd, all columns as strings) and the extracted CSV is deleted.

Decisions: H3 resolution [ADR-0012](../docs/adr/0012-h3-resolution.md), weather [ADR-0013](../docs/adr/0013-weather-base-source.md), target taxa [ADR-0007](../docs/adr/0007-target-and-resolution.md). Table definitions: [docs/data/weekly-table.md](../docs/data/weekly-table.md).
