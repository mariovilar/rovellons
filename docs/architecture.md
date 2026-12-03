# Architecture

!!! note "Status (2026-12-03)"
    Everything below is built and in production since 2026-11-27 `[DATA]`: the engine (ingestion, the H3 × week table, the models, the frozen live model M2, weekly forecasts, the write-once live archive, the web data bundle, `update` and `rebuild`), the website at <https://rovellons.vercel.app> with these docs under `/docs`, and the cloud jobs. Hosting and live operation are [ADR-0022](adr/0022-cloud-hosting.md) and [ADR-0023](adr/0023-live-operation.md), accepted by the owner on 2026-12-03.

## Overview

The whole system is **static at runtime**: the pipeline precomputes the forecasts and publishes them as files. There is no server or database to keep alive.

**Engine** (runs the same on a local data root and in the cloud):

```
public sources ──► rovellons ingest / build ──► data/raw, data/processed (H3 res 7 × ISO week)
                                                     │
             rovellons freeze m2 | aoa | bands ──► frozen M2: pickle under the data root,
                                                     │           small JSON in pipeline/frozen/m2/
                                                     │           (bands.json: from the first hindcast)
                                                     ▼
             rovellons update (date-driven) ──► data/forecast/: hindcast, live archive, run logs,
                                                     │           web data bundle
                                                     └──► bundle checked against contracts/bundle/
             rovellons rebuild ──► the same state from public sources, in a fresh data root
```

**Cloud** ([ADR-0022](adr/0022-cloud-hosting.md)):

```
GitHub Actions (cron) ──► rovellons update ──► web data bundle ──► next build ──► Vercel (static)
        │                      ▲   │
        │                      │   └──► R2 private bucket: state, predictions, live archive, run logs
        │                      └──────── R2 (sync down at start)
        └── rovellons rebuild (manual) ── public sources only ──► same state from scratch

Owner's statistics: DuckDB ── read-only key ──► R2 Parquet
```

## Components

### Pipeline (`pipeline/`, Python) — built

- **Ingest** (`rovellons ingest …`): ICGC boundary, GBIF DOI downloads (*Deliciosi* and all Fungi), ERA5-Land from Earth Data Hub plus the CDS live tail, Meteocat XEMA (daily mirror, and the sub-daily data for its holes), AEMET, ROCIO_IBEB, the ICGC terrain model, CORINE 2018, ICGC lithology, ICGC–CREAF basal area and MODIS NDVI. Raw files go to `data/raw/`, never committed. Details and licences: [sources](data/sources.md).
- **Grid:** every feature is aggregated to the **H3** grid at resolution 7 (mean cell area 5.16 km², [ADR-0012](adr/0012-h3-resolution.md) `[INF]`): 6,455 study cells, Catalonia plus a buffer ([weekly table](data/weekly-table.md) `[DATA]`). Temperature comes from ERA5-Land at 0.1° ([ADR-0013](adr/0013-weather-base-source.md)); M2's rain from XEMA stations ([ADR-0021](adr/0021-m2-station-rain.md)). The table is defined in [weekly table](data/weekly-table.md).
- **Features:** daily weather → weekly features read on the Sunday before each week ([predictors](modeling/predictors.md)), and static cell features.
- **Models:** binomial GAMs of the weekly share of rovellon records among fungal records, per cell ([ADR-0015](adr/0015-presence-only-validation.md), [ADR-0016](adr/0016-first-model.md)): [M1](modeling/m1.md), and [M2](modeling/m2.md), the live model since 2026-11-11 ([ADR-0021](adr/0021-m2-station-rain.md)). Baselines: [validation](modeling/validation.md).
- **Evaluation:** spatial, environmental and leave-one-season-out CV on the training seasons (≤ 2022); the test seasons (2023–2025) were scored once ([final evaluation](modeling/final-evaluation.md)). Results are linked to [hypotheses](modeling/hypotheses.md).
- **Live operation** ([ADR-0023](adr/0023-live-operation.md)):

| Module | Role |
|---|---|
| `frozen` | fits M2 once and loads it only after the hash and reference-prediction checks; `bands.json` is written by `rovellons freeze bands` after the first full hindcast, then committed (commit 6e952f3, 2026-11-16; thresholds 144, 293, 513, 870 `[DATA]`) |
| `rain_arms`, `ingest/xema`, `ingest/cds`, `ingest/era5land` | extend XEMA rain and ERA5-Land temperature day by day; fill holes of the XEMA mirror; check the CDS tail against Earth Data Hub |
| `forecast` | rows per frozen cell × week, M2's probability with its 95% interval, term contributions and pushes |
| `aoa` | area of applicability (dissimilarity index to the training rows), required by [ADR-0008](adr/0008-validation-protocol.md) |
| `forecast_store` | hindcast per season, write-once live files per week, week labels, run logs |
| `bundle`, `contract` | the web data bundle, its validator and content hash; pydantic models exported as JSON Schema |
| `update`, `rebuild` | the daily date-driven run; the rebuild from public sources into a fresh data root |

- **Tooling:** `uv` only, no global Python; scripts are PEP 723 ([ADR-0011](adr/0011-python-tooling.md)). `pipeline/` is a standalone uv project with src layout ([ADR-0014](adr/0014-pipeline-project-layout.md)): polars, xarray with zarr and h5netcdf, h3, shapely and pyproj, pygam, scikit-learn, pydantic, cdsapi. R lives only in `reference/`, for verification ([ADR-0010](adr/0010-r-verification.md)).

### Contracts (`contracts/`) — built for the bundle

One versioned schema for what the pipeline exports: pydantic models in `pipeline/src/rovellons/contract.py`, exported as JSON Schema to `contracts/bundle/` by `rovellons contract export`. A test fails when the committed schemas differ from the models. The website's TypeScript types are generated from the schemas (`web/src/contract/types.ts`, `npm run gen:types`; `check:types` fails when they differ), so a format change breaks the web build instead of failing silently.

### Web (`web/`, Next.js static export) — built

Live at <https://rovellons.vercel.app> since 2026-11-27 `[DATA]`. Details: [`web/README.md`](https://github.com/mariovilar/rovellons/blob/main/web/README.md).

- **Next.js** with `output: 'export'`: no server features.
- **MapLibre GL JS** for the basemap (ICGC grey context map, OpenFreeMap Positron as fallback) and **deck.gl** `H3HexagonLayer` for the cells; the map loads on the client only.
- Pages: the map (five fixed bands, weekly slider back to 1997, finds per cell for past weeks, a cell panel with the share and its interval), "a prop meu" (top cells around a point, template sentences, no AI), the findings page (statuses read from the hypothesis register), and an about page. In Catalan only.
- From zoom 9 the map colours only the conifer forest inside each cell ([ADR-0026](adr/0026-forest-inside-the-hexagon.md)), over the ICGC land-cover forest mask ([ADR-0025](adr/0025-icgc-land-cover-mask.md)).
- It reads only the data bundle of `rovellons bundle`. The MkDocs site is published under `/docs` in the same deployment (owner, 2026-11-13).

### Documentation (`docs/`, MkDocs Material) and literature (`literature/`) — built

- Evidence and decisions live in the repository: research synthesis, hypotheses, validation protocol, ADRs.
- Literature PDFs and extracted texts are **local only** ([ADR-0002](adr/0002-literature-local-only.md)); notes, bibliography and manifest are committed.

### Automation

GitHub Actions workflows (`.github/workflows/`), all built:

| Workflow | When | What |
|---|---|---|
| `update` | daily, 07:00 UTC | syncs the state down from R2, runs `rovellons update`, syncs it back and deploys the site to Vercel when the bundle changed ([ADR-0022](adr/0022-cloud-hosting.md), [ADR-0023](adr/0023-live-operation.md)) |
| `gbif` | weekly, Monday 03:00 UTC | requests the two GBIF downloads (with DOIs) into the state |
| `rebuild`, `promote` | manual | rebuild the whole state from public sources in the bucket; promote a checked rebuild to the state |
| `pipeline`, `web`, `literature` | on push and pull request | ruff and the offline tests; the web tests and build with the docs; pre-commit hooks that block PDFs, texts and data, and the catalogue checks |

The state lives in a private Cloudflare R2 bucket (EU); the owner reads it with DuckDB through a read-only key ([cloud store](data/cloud-store.md)).

## Repository layout

```
rovellons/
├── README.md · AGENTS.md · CLAUDE.md · CITATION.cff · LICENSE
├── literature/   # notes, bib, manifest (committed); pdf/, text/, supplements/ (local only)
├── docs/         # this site
├── data/         # local only (or ROVELLONS_DATA); data/restricted/ for data under agreement
├── pipeline/     # Python package `rovellons`; frozen/m2/ holds the committed frozen JSON
├── contracts/    # JSON Schemas of the web data bundle
├── web/          # Next.js static site (map, findings, about)
├── reference/    # R verification bench (ADR-0010)
├── study/        # learning notebooks (ADR-0009)
├── scripts/      # PEP 723 helper scripts (literature, cloud state, weather, web checks, stats)
└── tests/        # tests of the literature scripts
```

See [ADR-0001](adr/0001-monorepo.md) for why this is a single repository.
