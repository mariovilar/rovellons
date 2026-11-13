# Cloud forecast service: design

- **Status:** draft for the owner's approval, 2026-11-13. Implementation plans follow approval; they are built in a separate session.
- **Scope:** the weekly M2 forecast as a public, fully automated website (map, "a prop meu", findings page), with a statistics store, running with no dependency on any local machine.

## 1. Intent

The project has a live model: M2, chosen by the owner on 2026-11-11 ([ADR-0021](../../adr/0021-m2-station-rain.md#decision-owner-2026-11-11-m2-is-the-live-model)). Today it runs only on the owner's laptop, from files under `data/`.

The owner wants three things:

1. **The forecast in public.** It should be useful to foragers and honest about what it can and cannot say.
2. **The results in public.** That means verified hypotheses, the project's own findings, and its conjectures, each clearly labelled.
3. **A system that runs on its own.** In the owner's words: "el dia de demà jo esborro aquest repo en local i tot segueix funcionant online i està 100% automatitzat".

The order is to get it working locally, then move it to the cloud. Updates are driven by the date.

## 2. Goals, non-goals, anti-goals

**Goals**

| # | Goal |
|---|---|
| G1 | An automatic weekly M2 forecast for each of the 6,455 H3 res-7 cells of the study grid (Catalonia plus a buffer, [weekly table](../../data/weekly-table.md)), from 1997 to the latest week the data allow. The website shows only the forest cells (§5.3, masks) |
| G2 | **Map:** a zoomable map of Catalonia with the forecast per cell. A weekly time slider goes back to 1997. For past weeks, the finds recorded in each cell are shown next to the forecast |
| G3 | **"A prop meu":** a location and a radius give the top 3–5 cells for the chosen week, each with a plain explanation built from a template. No AI and no per-query cost |
| G4 | **Findings page:** contrasted hypotheses, the project's own findings and its conjectures (`[INF]`), each with what it means for a forager |
| G5 | **Fully automated:** scheduled jobs in the cloud update, validate and publish. A cloud rebuild from public sources restores everything if the stored state is lost |
| G6 | **Statistics:** the owner can query the full history (inputs, predictions, finds) with SQL, using DuckDB over Parquet |
| G7 | **The ADR-0008 live check stays possible:** each week's live forecast is frozen when it is first published and never overwritten |

**Non-goals (this round)**

- Refitting M2 on the test seasons, or changing its terms. Live M2 is the model as frozen for the final evaluation ([ADR-0021](../../adr/0021-m2-station-rain.md)). Changing it needs a new ADR.
- Scoring the live forecasts automatically. The data for it are kept (G7), but the scoring is a later piece of work.
- User accounts, user-submitted finds, a field log, or anything else the website writes. These are the trigger for Neon later (§5).
- A forecast of future weather. The forecast is for the current week, from the weather already observed.

**Anti-goals (a failure even if it works)**

- **Point-level "secret spots".** The unit is the ≈5 km² cell. Records are never shown as points, only counted per cell.
- **Publishing more precision than the model has.** Training seasons are in-sample, and weeks outside September–December were never evaluated. The website says so.
- **Any AI call at runtime.**
- **Any running server or database to keep alive.** The site is static ([architecture](../../architecture.md)).
- **Anything that leaks credentials,** or data under agreement (`data/restricted/` is never used here).

## 3. Constraints

- **Rules of the repository** (`AGENTS.md` at the repository root):
    - evidence labels on factual claims;
    - nothing from `data/` or `literature/` committed;
    - credentials never committed or printed;
    - uv only;
    - Python in `pipeline/`;
    - Conventional Commits;
    - new or amended ADRs stay Proposed until the owner accepts them.
- **No local dependency:**
    - every scheduled step runs in the cloud;
    - the state lives in the cloud;
    - the cloud rebuild needs only public sources plus secrets.
    - The local machine is a development copy, not a source.
- **Free tiers** `[INST]` (vendor pages, read 2026-11-13):

| Service | What matters here |
|---|---|
| GitHub Actions, private repository (current visibility `[DATA]`) | Standard Linux runner: 2 vCPU, 7–8 GB RAM (pages disagree), 14 GB SSD. 2,000 free minutes a month. 6 h per job. Public repositories get 4 vCPU and 16 GB with no minute limit |
| Cloudflare R2 | 10 GB-month of storage, 1 M writes and 10 M reads a month, no egress fees. The `r2.dev` public URL is rate-limited and "not intended for production"; public serving needs a custom domain |
| Vercel Hobby | Non-commercial personal use only. Uploads of up to 100 MB per CLI deployment, 100 deployments a day, 100 GB of fast data transfer a month. Vercel Blob is limited to 10,000 reads a month and is blocked for 30 days when a limit is exceeded |

- **Data latency** (it decides when a week can be published):

| Input | Latency |
|---|---|
| XEMA open-data mirror (`7bvh-jvq2`) | Data to 2026-11-11 on 2026-11-13: about 2 days `[DATA]` |
| ERA5-Land on Earth Data Hub (the training source for temperature) | Updated monthly: data to 2026-10-15 on 2026-10-28 ([sources](../../data/sources.md)) `[DATA]` |
| ERA5-Land on the CDS | Data to 2026-10-18 on 2026-10-24, about 6 days `[DATA]`. [ADR-0013](../../adr/0013-weather-base-source.md) lists ≈6 days for the hourly product |
| GBIF | Records reach it days to months after the find `[INF]` |

- **What M2 needs each week** ([M2](../../modeling/m2.md), `pipeline/src/rovellons/models.py`, `m2.py`) `[DATA]`:
    - per cell: XEMA rain over the 28 days before the week, and the October total for weeks starting November–December;
    - per cell: mean ERA5-Land Tmax and Tmin over the 14 days before the week;
    - per cell: `clim_tmax` (static);
    - the week's phase in the year.
    - Every feature of week *w* uses days up to the Sunday before *w* ([weekly table](../../data/weekly-table.md)).
- **When a week can be published** `[INF]`: week *w* can be computed only once ERA5-Land covers that Sunday. With the CDS that is about Saturday of week *w*. The owner chose to wait for ERA5-Land, keeping M2's inputs as validated (2026-11-13). Filling the last days with XEMA temperature, to publish around Tuesday, is a possible later hypothesis with its own ADR.

## 4. Approaches considered

| | Approach | Trade-off |
|---|---|---|
| **A (chosen)** | Static files plus object storage. Scheduled GitHub Actions jobs compute the forecast, store the state as Parquet and NetCDF in object storage, and publish a static website. DuckDB is the statistics tool, run on demand over the stored Parquet | Nothing runs between updates, so nothing can go down. It costs nothing at this size, and history is just files. SQL needs DuckDB on whatever machine asks the question. Writes from the website are not possible |
| B | A Postgres database (Neon) plus a Vercel app. Jobs write to Neon; the site queries it at request time | Live SQL and a path to user writes. But it means a database to keep within limits, credentials at runtime, a server path to keep fast, and a schema to migrate, all for data that change once a week |
| C | A hybrid: static site plus Neon for statistics only | Two stores to keep consistent for one benefit (SQL in a browser). DuckDB already gives SQL over the same files |

**The owner picked A with DuckDB** ("okay amb duckdb, m'has convençut", 2026-11-12). Neon comes in only if the website must accept writes.

## 5. Design

### 5.1 Overview

```
GitHub Actions (cron) ──► rovellons update ──► validate ──► web data bundle ──► next build ──► Vercel (static, production)
        │                      ▲   │
        │                      │   └──► R2 private bucket: state, predictions, live archive, run logs
        │                      └──────── R2 (sync down at start)
        └── rovellons rebuild (manual) ── public sources only ──► same state from scratch

Owner's statistics: DuckDB ── read-only key ──► R2 Parquet
```

### 5.2 Where state lives (my call)

- **The pipeline keeps working on a local directory** (`ROVELLONS_DATA`, `paths.py`).
    - A cloud job syncs the R2 state down to the runner, runs, validates, and syncs the changes back up.
    - The state M2 needs is a few hundred MB at most: ERA5-Land 95 MB, GBIF 36 MB, XEMA 18 MB, boundary 30 MB, DEM 12 MB, `rain_xema.nc` 65 MB, `h3r7_week.parquet` 45 MB `[DATA]`.
    - No rewrite of the pipeline for remote file systems is needed.
- **R2 (private bucket) holds:**
    - the inputs;
    - the derived files;
    - the frozen model;
    - the predictions (hindcast and live);
    - the run logs;
    - a copy of each published web bundle.
- **The web data travel inside the Vercel deployment,** not in a public bucket.
    - A deployment is atomic and immutable, and a bad release is undone by promoting the previous one.
    - No custom domain is needed, and Vercel Blob's read limit is avoided.
    - Budget: the whole bundle stays ≤ 50 MB, within the 100 MB upload limit. Season files are stored gzip-compressed and decompressed in the browser: as plain JSON the 30 seasons take about 80 MB, gzipped about 19 MB (season 2021 measured, 2026-11-13) `[DATA]`.
- **R2 is chosen over Vercel Blob** because of Blob's 10,000 reads a month and its 30-day block.

### 5.3 Pipeline additions (`pipeline/`)

| Piece | What it does |
|---|---|
| **Frozen M2 artifact** | Fit M2 once on all training cell-weeks (seasons ≤ 2022), exactly as in the final evaluation, and write it with a manifest. The manifest holds penalties, terms, the GBIF DOIs, input file hashes, library versions, and reference predictions on fixed rows. Loading checks the reference predictions and fails on any mismatch. Live and hindcast predictions only load this artifact; nothing refits it |
| **Live weather tail** | Daily Tmax/Tmin (max/min of hourly `t2m` over UTC days) and daily precipitation from the CDS hourly ERA5-Land product, for the days Earth Data Hub does not yet cover. This is the same reduction as the Earth Data Hub series, as [ADR-0013](../../adr/0013-weather-base-source.md) planned for the live tail; the CDS daily statistics omit precipitation, which the weekly table needs `[DATA]`. When Earth Data Hub catches up (monthly), `update` replaces those CDS days with Earth Data Hub days, so the stored state converges on what a rebuild would produce. Each replacement runs the overlap check of §5.9; a failure blocks the release and alerts the owner. Live files are not touched by the replacement. `update` therefore needs the Earth Data Hub key as well as the CDS key |
| **XEMA rain, extended forward** | Extend `rain_xema.nc` past 2026-07-31, day by day, with the arm-B method. The station list and calibration are frozen from the M2 build. The smoothing window looks at neighbouring days, so the last days are recomputed on each run until their window is complete. A day counts once 80% of the active frozen stations report (active: a rain value in the 365 days before). Holes of the daily mirror are filled with day totals from the network's sub-daily open dataset (`nzvn-apee`), after a check against the mirror on a complete day (owner, 2026-11-13) |
| **GBIF refresh** | A weekly new download of *Deliciosi* and all Fungi for Catalonia, so that late records reach past weeks. The training DOIs stay fixed for the model |
| **Weekly predictions** | For each cell and week: M2's probability, plus each term's push up or down compared with the same cell's average for that week of the year, for the explanations. Joined to the finds: rovellon observer-days and fungal observer-days in that cell-week |
| **Hindcast and live** | Two series. **Hindcast:** every week from 1997, recomputed when inputs change. **Live:** each week from the 2026 season on, written once when first computed and never overwritten (G7). The map shows live values where they exist, and hindcast values elsewhere |
| **Labels per week** | `training` (≤ 2022: in-sample), `test` (2023–2025: held out, scored once), `live` (2026 on, computed during its own week), `retro` (2026 on, first computed after its week ended: the launch backfill or an outage). `retro` weeks are written once like `live` ones, carry their `computed_at`, and are left out of any live scoring. Also whether the week starts September–December (the evaluated window) |
| **Masks** | Two, both computed by the pipeline and carried in the bundle. **Forest:** the share of each cell under CORINE 2018 classes 312/313, as already computed for H6/H7 ([ADR-0019](../../adr/0019-h7-basal-area.md)). Cells with less than 10% of their area in these classes are not shown and never ranked: 3,387 of the 6,455 cells pass `[DATA]` (owner, 2026-11-13). **Area of applicability:** the dissimilarity index of [validation](../../modeling/validation.md), required on maps by [ADR-0008](../../adr/0008-validation-protocol.md) (Accepted). Computed per cell-week on M2's predictors against the training rows. Cells outside it are greyed out with a note, and "a prop meu" leaves them out |
| **Uncertainty** | The 95% interval of the predicted share from the GAM, shown in the cell panel only. It is not used for colouring |
| **Validation before publishing** | One row per cell per week, probabilities in (0, 1), no gaps in weeks, live files unchanged, bundle schema valid, bundle size under budget. Any failure stops the release |
| **Run log** | One JSON per run: inputs and their end dates, weeks added, checks passed, time, commit. It is stored in R2 and shown on the website as "last updated" |
| **CLI** | `rovellons update` (date-driven, idempotent: it does nothing if no new week can be computed), `rovellons rebuild` (from public sources), `rovellons bundle` (writes the web data bundle and validates it) |

**What survives losing R2** (my call):

- **Committed to git, under `pipeline/frozen/m2/`:** the model manifest, the reference predictions, the frozen XEMA station codes, and the arm-B calibration parameters. These are small numbers this project produced, not source records. The pickled model and all data stay out of git.
- **The live archive:**
    - kept under an R2 bucket lock (retention rule) on its prefix;
    - also carried in every published bundle, and Vercel keeps past deployments.
- **A rebuild that cannot match the reference predictions** (e.g. the XEMA mirror revised old values):
    - it stops and reports which inputs differ and by how much;
    - the owner may accept it with an explicit flag, which is recorded in the run log and in the [changelog](../../research/changelog.md).

The output schema lives in `contracts/`, as the [architecture](../../architecture.md) already says: pydantic models give JSON Schema, and JSON Schema gives TypeScript types. The web build fails if the bundle does not match.

### 5.4 Web (`web/`): what the owner asked for

- **Stack (agreed):** a Next.js static export, MapLibre GL JS, and deck.gl `H3HexagonLayer`. The map loads on the client only.
- **Basemap:** the ICGC context-map styles answer as MapLibre style JSON (`geoserveis.icgc.cat/contextmaps/icgc_mapa_base_gris.json`, HTTP 200 on 2026-11-13) `[DATA]`. OpenFreeMap Positron is the fallback. This is my call; the owner does not require ICGC.

**What the value means.** M2 predicts the share of rovellon records among all fungal records in a cell-week ([ADR-0015](../../adr/0015-presence-only-validation.md)), not the chance of finding rovellons. Over the training cell-weeks the observed share averages about 3.5% (287 of 8,143 cell-weeks with a presence) `[DATA]`.

- **On the map:** five bands, from "molt baix" to "molt alt". Their thresholds are fixed quantiles of the September–December hindcast over the forest cells, so a band means the same thing in every week (my call).
- **In the cell panel:** the share itself, worded as a share (e.g. "de cada 100 registres de bolets en aquesta zona i setmana, se n'esperen X de rovellons"), with its interval.

**Map page**

- Hexagons coloured by band on one fixed scale for all weeks, so the season's rise and fall shows (my call).
- A weekly slider from 1997 to the latest week, with the date and the week's label (`training` / `test` / `live`) always visible.
- For past weeks, each cell shows its finds as numbers (rovellon records, out of all fungal records), never as points.
- Tapping a cell opens a panel with the probability, the explanation, and that cell's history.

**"A prop meu"**

- The browser's location, or a point tapped on the map, plus a radius (my call: 5–50 km).
- Out come the top 5 cells for the selected week, ranked by probability.
- Each cell gets a template sentence built from:
    - the probability band;
    - the two strongest pushes (e.g. "28 dies de pluja per sobre del normal en aquesta zona");
    - the cell's past finds, with a note that finds follow where people look.
- The location never leaves the browser, and the page says so.

**Findings page**

- Three groups: contrasted hypotheses, own findings, conjectures `[INF]`.
- Each item has a one-line "what it means for you" and a link to its source in `docs/`.
- Hypothesis statuses are read automatically from [hypotheses](../../modeling/hypotheses.md), so the site cannot contradict the register. The prose is curated.
- **Who writes the content:** project 3 drafts it from `docs/`, with evidence labels. The text lives in `web/content/`. The owner reviews it in the pull request before it goes live (my call).
- **Links** point to the MkDocs site, built from `docs/` and published under `/docs` in the same Vercel deployment. The repository stays private (owner, 2026-11-13).

**About page:** method in brief, the model card's limits, attribution (GBIF DOIs, Meteocat, ERA5-Land CC BY 4.0, ICGC CC BY 4.0, map data), and the disclaimers:

- Private land is the user's responsibility (one line, owner's decision).
- Nothing here is edibility advice.
- The unit is a cell, not a spot.
- Finds follow where people look.

### 5.5 Automation

| Workflow | Trigger | What it does |
|---|---|---|
| `update` | Daily cron (my call: cheap, and it catches each new week as soon as the data allow) and manual | Sync down → `rovellons update` → validate → `rovellons bundle` → `next build` plus `mkdocs build` into `/docs` → `vercel deploy --prebuilt --prod` → sync up and write the run log. It exits early when there is no new week and no new finds |
| `gbif` | Weekly | Request the new GBIF downloads. They are asynchronous; `update` picks them up when ready |
| `rebuild` | Manual only | Everything from public sources into a fresh prefix. It must reproduce the frozen model's reference predictions before it can replace the live state |
| `web` | Push and PR on `web/`, `contracts/` | Lint, type check, tests, build against a small committed fixture bundle |

- **One writer at a time:** a shared GitHub concurrency group serialises every workflow that writes.
- **Idempotent:** every run can be repeated.
- **Failure:**
    - nothing is deployed, and the run log records why;
    - GitHub's failed-workflow email reaches the owner;
    - the site keeps the last good release.
- **Secrets** go in GitHub Actions secrets and never into the repository:
    - GBIF user, password and email;
    - the Earth Data Hub key (rebuild, and the monthly replacement in `update`);
    - the CDS key;
    - R2 keys: one read-write key for the jobs and one read-only key for statistics;
    - the Vercel token and project IDs.
- **Not needed:** AEMET and Meteocat API keys. M2 uses neither.
- **Runner limits:**
    - Each rebuild step keeps its peak memory under about 5 GB; the current rain build peaks at 6 GB `[DATA]`.
    - Each job finishes within 6 h, splitting the rain build across jobs if needed.
    - A typical month of daily updates should stay well under the 2,000 minutes `[INF]`.

### 5.6 Statistics

- DuckDB reads the Parquet files in R2 with the read-only key.
- A short docs page gives the bucket layout, the connection snippet and a few example queries (e.g. finds against forecast by season and region).
- Nothing on the website depends on it.

### 5.7 Documentation and decisions

| Item | Change |
|---|---|
| **ADR-0022 (Proposed)** | Cloud architecture and hosting: GitHub Actions, R2 state, the Vercel static deployment carrying the web data, and DuckDB for statistics. It fills the pending "hosting of static exports" decision in the [ADR index](../../adr/index.md) |
| **ADR-0023 (Proposed)** | Live operation of M2: the frozen artifact, the frozen XEMA station list and calibration, the temperature tail from the CDS, live forecasts written once, and the week labels |
| **[Architecture](../../architecture.md)** | Rewritten. The stale "two-part model" and "only the first slice exists" lines go |
| **[Model card](../../model-card.md)** | Release date and intended use filled in at launch |
| **[Sources](../../data/sources.md)** | The CDS hourly tail added, and the XEMA terms of use checked before launch (they are marked "not yet checked") |

### 5.8 Projects and order

Four plans, built in this order (owner, 2026-11-13). Each one produces working, testable software on its own.

| # | Project | Done when |
|---|---|---|
| 1 | **Engine** (`pipeline/`, local) | Run locally, `rovellons update` and `rovellons bundle` produce a validated bundle with hindcast and live weeks. ADR-0022 and ADR-0023 are drafted |
| 2 | **Map and "a prop meu"** (`web/`, `contracts/`) | The static site runs locally on a real bundle |
| 3 | **Findings page** | Live in the same site, with statuses read from the register |
| 4 | **Cloud** | R2, the workflows, Vercel and the secrets are in place. A cloud rebuild reproduces the frozen model, and a scheduled update publishes with no local step |

Project 4 includes a short checklist for the owner: create the Cloudflare and Vercel accounts, the tokens and the GitHub secrets. Only the owner can do that.

### 5.9 Checks that must pass before launch

| Check | Pass condition |
|---|---|
| Rebuilt M2 vs the local frozen artifact | Reference predictions equal within 1e-9 |
| CDS Tmax/Tmin vs Earth Data Hub on overlapping days | Daily absolute difference ≤ 0.25 K on all overlapping cells and days. The documented difference is within 0.125 K ([sources](../../data/sources.md)) `[DATA]` |
| XEMA rain extended forward vs the frozen build on overlapping days | Identical, once the smoothing window is complete |
| XEMA sub-daily day totals vs the daily mirror, on the last complete day before a hole | At least 95% of the stations within 0.2 mm. On 2026-10-03, 10-04 and 10-19 the largest difference is 0.1 mm over 187 stations `[DATA]` |
| XEMA terms of use | Read, and allow publishing derived maps with attribution. The dataset is tagged a high-value dataset ("Dades d'Alt Valor") in the portal's metadata `[DATA]`. The Generalitat's reuse notice offers its open-use licence or CC0 `[INST]`. If the terms turn out to forbid it, the build stops and the owner decides; M1, with ERA5-Land rain, is the frozen alternative |
| Bundle | ≤ 50 MB in total; a season loads in ≤ 1 MB compressed |
| `docs/` before publishing under `/docs` | Read through for anything not meant to be public: no plot coordinates or data under agreement ([ADR-0006](../../adr/0006-restricted-data.md)), no credentials, no quotes beyond the limits of `AGENTS.md` |

## 6. Decided by the owner

| Decision | When |
|---|---|
| M2 is the live model, as frozen for the final evaluation | 2026-11-11 |
| Approach A with DuckDB; Neon only when the website must write | 2026-11-12 |
| 100% cloud and automated; local first, then cloud; updated by date | 2026-11-12 |
| Findings page with contrasted hypotheses, own findings, conjectures | 2026-11-12 |
| Zoomable high-resolution map; MapLibre; ICGC basemap not required; weekly slider back in time | 2026-11-12 |
| Past weeks show the finds per cell next to the forecast | 2026-11-12 |
| "A prop meu" button with templates, no AI, instead of a chatbot | 2026-11-12 |
| Private land is the user's responsibility: a one-line disclaimer | 2026-11-12 |
| Order of projects 1 → 2 → 3 → 4; plans prepared now, built in another session | 2026-11-13 |
| Wait for ERA5-Land temperature: each week is published around its Saturday, with M2 unchanged | 2026-11-13 |
| Forest mask: cells with ≥ 10% CORINE 312/313 forest (3,387 cells) | 2026-11-13 |
| Website in Catalan only, with all strings in one file so other languages can be added | 2026-11-13 |
| `docs/` published as a MkDocs site under `/docs` on the same website; the repository stays private | 2026-11-13 |

## 7. My calls (for the owner to check)

1. **Hosting:** the web data ship inside the Vercel deployment, and R2 is private. There is no Vercel Blob and no custom domain (§5.2).
2. **Schedule:** daily `update`, which exits early when nothing is new. GBIF downloads are requested weekly.
3. **Map colours:** one fixed scale for all weeks.
4. **"A prop meu":** a radius of 5–50 km and the top 5 cells.
5. **Off-season weeks:** computed and shown, marked "fora de la finestra avaluada (setembre–desembre)".
6. **Finds on the map:** rovellon records and all fungal records per cell, as numbers.
7. **Basemap:** the ICGC grey context map, with OpenFreeMap Positron as the fallback.
8. **Runner:** designed for the private runner's limits. Going public would only make it faster.
9. **Committed to git:** small frozen files under `pipeline/frozen/m2/`: the manifest, the reference predictions, the station codes and the calibration parameters. The live archive is protected by an R2 bucket lock (§5.3).
10. **Week labels:** weeks first computed after they ended are labelled `retro` and left out of live scoring.
11. **Displayed value:** five fixed bands on the map, and the share, worded as a share, in the panel (§5.4).
12. **Findings text:** drafted from `docs/`, and reviewed by the owner in the pull request.
13. **Temperature replacement:** `update` swaps CDS days for Earth Data Hub days when those arrive, with the overlap check as a release gate.

## 8. Left to the builder

- The bundle's file format (JSON or binary) and its chunking, within the size budget.
- How the model artifact is serialised, provided the reference-prediction check holds.
- The sync tool for R2 (rclone, the AWS CLI or another S3 client) and the bucket's prefix layout.
- The page design, typography and colour scales, within the constraints above.
- The test tooling for the web.

## 9. Open questions for the owner

None left. The four questions raised by the reviewer's read were answered on 2026-11-13 (§6).
