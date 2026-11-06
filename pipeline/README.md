# pipeline/

Python package `rovellons` (src layout, uv; [ADR-0014](../docs/adr/0014-pipeline-project-layout.md)). It ingests public data, builds the H3 × ISO-week table and, later, trains and validates models.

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
| Meteocat XEMA daily rain, Tmax, Tmin (open-data portal) | `rovellons ingest xema` | `data/raw/xema/` | none |
| AEMET daily climatology, Catalan provinces (OpenData) | `rovellons ingest aemet --end YYYY-MM-DD` | `data/raw/aemet/` (daily windows as `daily/<start>_<end>.parquet`, all-string columns; `stations.json`) | `.env` `AEMET_API_KEY`, run with `uv run --env-file .env` |
| AEMET ROCIO_IBEB v2 daily precipitation grid, 1996-08 → 2022 (H10, ADR-0017) | `rovellons ingest rocio` | `data/raw/rocio/<archive>.nc` (subset to the ERA5-Land box) | none |
| ICGC MET-15 terrain model at 90 m (WCS, CC BY 4.0) | `rovellons ingest dem` | `data/raw/dem/icgc_met15_90m.nc` | none |
| Day-boundary check of station and gridded rain against ERA5-Land (H10) | `rovellons evaluate day-alignment` | printed | none |
| H10a rain accuracy of the arms at XEMA stations (daily and weekly) | `rovellons evaluate h10-accuracy` | `data/processed/h10_accuracy.json` | none |
| Arm-B interpolation vs meteoland on its example data (after `Rscript interp/meteoland_check.R utm` and `wgs84` in `reference/`) | `rovellons evaluate interp-check` | printed | none |
| Date-precision and data-quality diagnostics | `rovellons diagnose` | `data/processed/diagnostics.md` | none |
| H3 res 7 × ISO-week table | `rovellons build table` | `data/processed/h3r7_week.parquet` | none |
| Elevation of each H3 cell (mean of 90 m samples, centroid height) | `rovellons build elevation` | `data/processed/h3r7_elevation.parquet` | none |
| Validation folds (ADR-0015: test seasons, H3 res-5 spatial blocks, climate clusters) | `rovellons build folds` | `data/processed/h3r7_folds.parquet` | none |
| Baselines, cross-validated on the training seasons | `rovellons evaluate baselines` | `data/processed/baselines.{md,json}` | none |
| M1 (ADR-0016): binomial GAM and boosting reference, tuned and cross-validated on the training seasons | `rovellons evaluate m1` | `data/processed/m1.json` | none |
| M1 partial effects and the effort-covariate sensitivity model (ADR-0015) | `rovellons evaluate effects` | `data/processed/m1_effects.json` | none |
| Pre-registered hypothesis tests on M1 (H1 lag blocks, H2 spread rain, H3 rain form and October hump, H4 autumn temperature × climate, H14 September step) | `rovellons evaluate hypotheses` | `data/processed/hypothesis_tests.json` | none |

GBIF archives are converted once to `<key>.parquet` next to the zip (zstd, all columns as strings) and the extracted CSV is deleted.

Decisions: H3 resolution [ADR-0012](../docs/adr/0012-h3-resolution.md), weather [ADR-0013](../docs/adr/0013-weather-base-source.md), target taxa [ADR-0007](../docs/adr/0007-target-and-resolution.md). Table definitions: [docs/data/weekly-table.md](../docs/data/weekly-table.md).
