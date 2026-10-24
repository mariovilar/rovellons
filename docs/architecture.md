# Architecture

!!! warning "Status"
    Target architecture agreed on 2026-10-19. As of 2026-10-24 only the first slice of `pipeline/` exists (ingestion of the boundary, GBIF and ERA5-Land; the H3 × week table; offline tests), on a branch. The rest of this page is the intended design.

## Overview

```
public APIs ──► pipeline (Python) ──► H3 grid features ──► model ──► static exports ──► web (Next.js static)
                     │                                              │
                     └── literature/ + docs/ (evidence) ────────────┘── contracts/ (schema shared by both)
```

The whole system is **static at runtime**: predictions are precomputed by the pipeline and published as files. There is no server to run or pay for.

## Components

### Pipeline (`pipeline/`, Python)

- **Ingest**: Meteocat XEMA, AEMET, ERA5-Land, GBIF, MFE forest map, ICGC LiDAR / DTM / geology, SoilGrids. Each source has its own module and writes raw files to `data/raw/` (never committed).
- **Grid**: all features are aggregated to an **H3** hexagonal grid, resolution 7 (5.2 km² cells; [ADR-0012](adr/0012-h3-resolution.md), proposed). Weather comes from ERA5-Land at 0.1° ([ADR-0013](adr/0013-weather-base-source.md), proposed); the table is defined in [weekly table](data/weekly-table.md).
- **Features**: daily weather → weekly features (rolling sums, rain days, lags; see [predictors](modeling/predictors.md)); static site features.
- **Models**: two-part model (occurrence × conditional yield); baselines from [validation](modeling/validation.md).
- **Evaluation**: blocked CV, held-out seasons, calibration; results linked to hypothesis IDs.
- **Export**: per-week predictions with uncertainty, area-of-applicability mask, and per-cell explanations → GeoParquet / JSON / **PMTiles**.
- Tooling: `uv` only, no global Python; scripts are PEP 723 ([ADR-0011](adr/0011-python-tooling.md)). `pipeline/` is a standalone uv project with src layout ([ADR-0014](adr/0014-pipeline-project-layout.md), proposed): polars, xarray/zarr, h3, shapely/pyproj so far; rasterio, scikit-learn/LightGBM and pydantic when needed.

### Contracts (`contracts/`)

A single, versioned schema for everything the pipeline exports (pydantic models → JSON Schema → generated TypeScript types). If the pipeline changes the output format, the web build fails instead of breaking silently.

### Web (`web/`, Next.js static export)

- **Next.js** with `output: 'export'` (no server features: no Server Actions, no request-dependent Route Handlers, no ISR).
- **shadcn/ui** with a custom theme (not the default look).
- **MapLibre GL JS** for the base map; **deck.gl** (`H3HexagonLayer`) for prediction layers; **PMTiles** for static vector/raster layers (forest, hillshade) served from static hosting.
- Map components load client-side only (`next/dynamic` with `ssr: false` inside a `'use client'` wrapper).
- Pages: home (what it is, key results), map (weekly slider, uncertainty, per-cell "why" panel), backtest (predicted vs observed, baselines), methodology (MDX, generated from `docs/`).
- deck.gl layers are not draped on MapLibre 3D terrain: use 2D hillshade.

### Documentation (`docs/`, MkDocs Material) and literature (`literature/`)

- Evidence and decisions live in the repo: research synthesis, hypotheses, validation protocol, ADRs.
- Literature PDFs and extracted texts are **local only** ([ADR-0002](adr/0002-literature-local-only.md)); notes, bibliography and manifest are committed.

### Automation (intended)

- CI: lint, tests, type checks, docs build, pre-commit hooks that block PDFs and data from commits.
- Scheduled job (e.g. weekly during the season): refresh weather, recompute predictions, publish static exports.

## Repository layout

```
rovellons/
├── README.md · AGENTS.md · CLAUDE.md · CITATION.cff · LICENSE
├── literature/   # notes, bib, manifest (committed); pdf/, text/, supplements/ (local only)
├── docs/         # this site
├── data/         # local only; data/restricted/ for data under agreement
├── pipeline/     # Python package `rovellons` (first slice)
├── contracts/    # shared output schema (to be written)
├── web/          # Next.js app (to be written)
└── scripts/      # helper scripts (scripts/lit/import.py exists)
```

See [ADR-0001](adr/0001-monorepo.md) for why this is a single repository.
