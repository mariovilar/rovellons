# ADR-0022: Cloud hosting of the forecast: GitHub Actions, a private R2 bucket, Vercel static, DuckDB

- **Status**: Accepted (owner, 2026-12-03)
- **Date**: 2026-11-14

Who decided what is marked on every item: **owner** (with the date), **design** (a call of the design (`docs/superpowers/specs/2026-11-13-cloud-forecast-design.md`, not published), approved by the owner on 2026-11-13 (plans (`docs/superpowers/plans/README.md`, not published)); its §7 calls were written "for the owner to check"), or **builder** (a choice made while building the engine, 2026-11-13/14). Design and builder choices are `[INF]`; the owner accepted them as written on 2026-12-03, after the system had run in production since 2026-11-27 `[DATA]`. The live operation of M2 itself is [ADR-0023](0023-live-operation.md).

## Context

- **What the owner asked for** (design §1, §6):
    - the weekly M2 forecast in public, the project's results in public, and a system that runs with no local machine (owner, 2026-11-12);
    - approach A, static files plus object storage, with DuckDB for statistics; Neon only if the website must accept writes (owner, 2026-11-12);
    - local first, then cloud; projects in the order engine → map → findings → cloud (owner, 2026-11-13);
    - the repository stays private, and `docs/` is published as a MkDocs site under `/docs` on the same website (owner, 2026-11-13).
- **Free tiers** `[INST]` (vendor pages, read 2026-11-13; design §3). Nothing here was re-read for this ADR.

| Service | What matters here |
|---|---|
| GitHub Actions, private repository | Standard Linux runner: 2 vCPU, 7–8 GB RAM (the vendor's pages disagree), 14 GB SSD. 2,000 free minutes a month; 6 h per job. Public repositories get 4 vCPU and 16 GB with no minute limit |
| Cloudflare R2 | 10 GB-month of storage, 1 M writes and 10 M reads a month, no egress fees. The `r2.dev` public URL is rate-limited and "not intended for production"; public serving needs a custom domain |
| Vercel Hobby | Non-commercial personal use only. Up to 100 MB per CLI deployment upload, 100 deployments a day, 100 GB of fast data transfer a month. Vercel Blob: 10,000 reads a month, blocked for 30 days when a limit is exceeded |

- **Sizes the hosting must carry** `[DATA]`:

| What | Size | Source |
|---|---|---|
| State M2 needs (inputs and derived files) | a few hundred MB: ERA5-Land 95 MB, GBIF 36 MB, XEMA 18 MB, boundary 30 MB, DEM 12 MB, `rain_xema.nc` 65 MB, `h3r7_week.parquet` 45 MB | design §5.2 |
| One season of the web bundle (season 2021, 52 weeks × 3,387 forest cells) | 2.67 MB as plain JSON, 0.65 MB gzip-compressed | [changelog](../research/changelog.md), 13 November (`forecast.predict`) |
| 30 seasons | ≈ 80 MB plain, ≈ 19 MB gzip | same |

- **Memory of the engine's heavy steps** `[DATA]` (macOS, Darwin 25.6.0, arm64; the runner is Linux, so these are indications, not runner measurements `[INF]`):

| Step | Peak resident memory | Source |
|---|---|---|
| `forecast.predict` on one season (335,660 rows, one chunk; `PRED_CHUNK_ROWS = 400_000`) | 0.29 → 2.05 GiB, about 1.8 GiB for the chunk; 1.4 s | engine Task 5 report; `pipeline/src/rovellons/forecast.py` |
| Rain build 1996-08-01 → 2026-07-31 (6,455 cells, 236 stations), 1,500 cells per interpolation call | 5.85 GB (footprint 7.36 GB) | engine Task 10 report; comment on `CHUNK_DAYS` in `rebuild.py` |
| Same, 500 cells per call (`rebuild.CELL_CHUNK`) | 3.19 GB (footprint 4.08 GB), 2,707 s, output equal to the frozen file | engine Task 10 report, fix round 2; comment on `CELL_CHUNK` in `rebuild.py` |
| `extend_xema` alone, 1,500 cells per call, then 500 (`rain_arms.FROZEN_CELL_CHUNK`) | 5.41 GB, then 2.73 GB; output byte-identical (2026-11-16) | engine Task 12b; comment on `FROZEN_CELL_CHUNK` in `rain_arms.py` |
| Daily `update` (two seasons recomputed), 1,500 cells per call | 6.17 GB and 6.65 GB (2026-11-16, runs 2 and 3) | engine Task 12 run numbers; run logs |
| Daily `update`, 500 cells per call | 4.78 GB (2026-11-16, run 4, `no-change`; one run each, and runs 2 and 3 differed by 0.5 GB) | same |
| `update --full` (all 31 seasons), 500 cells per call | 7.44 GB, 733 s, CPU 1,261 s + 417 s (2026-11-16, run 5); 7.24 GB, 922 s before the change | same |
| `forecast.rows`, one whole season, before and after it reads only the days its weeks need | 3.81–4.53 GB, then 0.64–0.89 GB (2026-11-17; seasons 1996, 2010, 2026, `ru_maxrss` of a fresh process at commits 75a9056 and 8d3602f) | [ADR-0023](0023-live-operation.md), Consequences |
| Daily `update` after that change | 4.44 GB, CPU 81 s + 18 s (2026-11-17, run C `20261117T221928Z`, `no-change`) | ADR-0023, Consequences; run logs in the data clone, `/usr/bin/time -l` |
| `update --full` after that change | 4.43 GB, CPU 266 s + 38 s (2026-11-17, run B `20261117T215557Z`, `no-change`; `p` bit-identical in all 31 seasons after run A `20261117T213844Z`) | same |

## Decision

1. **Approach A** (owner, 2026-11-12). Scheduled GitHub Actions jobs compute the forecast, keep the state as files in object storage, and publish a static website. Nothing runs between updates.
2. **State in a private Cloudflare R2 bucket** (design §5.2).
    - It holds the inputs, the derived files, the frozen model's pickle, the predictions (hindcast and live), the run logs, and a copy of each published web bundle.
    - A job syncs the state down to a local directory (`ROVELLONS_DATA`), runs the pipeline unchanged, validates, and syncs the changes back. No rewrite of the pipeline for remote file systems.
    - The sync tool and the prefix layout are left to the builder (design §8). Plan 4 proposes the AWS CLI against R2's S3 endpoint.
    - **For plan 4** (final review, 2026-11-16) `[INF]`: the sync must exclude dot files and dot directories. The store and the bundle write their temporary files under dot names (`.tmp-…` beside hindcast, live and run files, `.bundle.tmp-…` and `.bundle.old-…` beside the bundle, `.store_provenance.json.tmp`), and the readers ignore them; a sync that copies one would put a stray file in the bucket, which under the bucket lock on the live prefix (decision 7) could not be removed. The model directory's `aoa.npz.part` and `m2_model.pkl.part` are not dot names and need the same care (`aoa.save`, `rebuild._write_pickle`).
3. **The web data travel inside the Vercel static deployment** (design §7, call 1). There is no public bucket, no Vercel Blob and no custom domain.
    - Budget: the whole bundle ≤ 50,000,000 bytes and each season or detail file ≤ 1,000,000 bytes on disk (`BUNDLE_MAX_BYTES`, `SEASON_MAX_GZIP_BYTES` in `bundle.py`). `bundle.validate` refuses a bundle over either.
    - Season and detail files are gzip-compressed JSON, decompressed in the browser (builder; [ADR-0023](0023-live-operation.md), decision 10).
4. **Workflows** (design §5.5; schedule: design §7, call 2):

    | Workflow | Trigger | What it does |
    |---|---|---|
    | `update` | daily cron and manual | sync down → `rovellons update` → `rovellons bundle` → `next build` plus `mkdocs build` into `/docs` → deploy to Vercel production → sync up and keep the run log |
    | `gbif` | weekly | request the new GBIF downloads (asynchronous; `update` uses them when ready) |
    | `rebuild` | manual only | everything from public sources into a fresh prefix ([ADR-0023](0023-live-operation.md), decision 12); it must reproduce the frozen reference predictions before it may replace the live state |
    | `web` | push and pull request on `web/`, `contracts/` | lint, type check, tests, build against a small committed fixture bundle |

5. **Deploy rule** (builder, 2026-11-13, from the engine's `update`):
    - deploy only when the run log's `status` is `published`; `no-change`, `blocked` and `failed` runs deploy nothing;
    - a failed deploy must be retryable. The next `update` reports `no-change`, because the bundle content is the same, so the deploy step compares the run's `bundle_hash` with the hash of the last successful deploy instead of trusting `status` alone. Plan 4 proposes `state/deployed.json` for that.
6. **One writer, idempotent runs, failure** (design §5.5):
    - a shared GitHub concurrency group serialises every workflow that writes;
    - every run can be repeated;
    - on failure nothing is deployed, the run log says why, GitHub's failed-workflow email reaches the owner, and the site keeps the last good release.
    - The concurrency group and the failed-workflow email are the design's claims about GitHub Actions, not checked against the vendor's pages `[INF]`; both behaved as designed in the first cloud run (Consequences, 2026-11-27/28) `[DATA]`.
7. **The live archive** (design §5.3, §7 call 9): kept under an R2 bucket-lock retention rule on its prefix (the design's claim about R2, not yet checked against the vendor's pages `[INF]`). Every bundle also lists the SHA-256 of each live file (`live_sha256` in `manifest.json`, `bundle.py`). Since the final review (2026-11-16), `update` blocks before writing anything to the forecast store (the inputs are already fetched and extended by then) when a live file listed in the previous bundle is missing or changed, so a partial sync-down cannot be refilled with new values, and `bundle.write` refuses a bundle that drops or changes a listed hash ([ADR-0023](0023-live-operation.md), decisions 10 and 14).
8. **Secrets** in GitHub Actions secrets, never in the repository (design §5.5): GBIF user, password and email; the Earth Data Hub key (`EDH_API_KEY`); the CDS key (`CDSAPI_URL`, `CDSAPI_KEY`); one read-write R2 key for the jobs and one read-only key for statistics; the Vercel token and project IDs. AEMET and Meteocat API keys are not needed: M2 uses neither. The pipeline reads credentials only from the environment or the libraries' own files, and `update` scrubs known credential values and URL user info from every error text it logs (`update._scrub`).
9. **Runner** (design §7, call 8): designed for the private runner's limits.
    - Each rebuild step stays under about 5 GB of peak memory (design §5.5), and each job within 6 h, splitting the rebuild across jobs if needed.
    - The rain step meets it with 500 cells per interpolation call: 3.19 GB `[DATA]` (table above). Since `forecast.rows` reads only the days its weeks need (plan 4 Task 1b, [ADR-0023](0023-live-operation.md) decision 14), the daily `update` peaks at 4.44 GB and `update --full` at 4.43 GB `[DATA]` (2026-11-17, one run each; table above), against 4.78 GB and 7.44 GB before. So the full run, which happens on the first cloud run, in a rebuild and after a re-freeze, is no longer at the limit of the private runner (7–8 GB `[INST]`): both runs sit under the design's about 5 GB per step `[DATA]`, with a margin measured in single runs only `[INF]`. Wall times of 2026-11-17 are not comparable with earlier ones (the machine slept during the runs; ADR-0023, Consequences); CPU time fell. These are macOS figures, so indications for the Linux runner `[INF]`.
10. **Statistics with DuckDB** (owner, 2026-11-12): DuckDB reads the Parquet files in R2 with the read-only key, on whatever machine asks. Nothing on the website depends on it. A short docs page will give the bucket layout and example queries (design §5.6).
11. **Docs under `/docs`** in the same deployment (owner, 2026-11-13), after the read-through of design §5.9 (no plot coordinates or data under agreement, [ADR-0006](0006-restricted-data.md); no credentials; quotes within `AGENTS.md`).

## Consequences

- **Nothing to keep alive.** No server or database runs between updates, and history is just files `[INF]` (design §4).
- **Rollback by deployment.** The design relies on Vercel deployments being atomic and immutable, with a bad release undone by promoting the previous one, and on Vercel keeping past deployments (design §5.2, §5.3). These properties are not among the vendor facts read on 2026-11-13 `[INF]`; plan 4 should confirm them.
- **Upload budget.** The bundle is measured at ≈ 19 MB gzip for 30 seasons `[DATA]`, under its 50 MB budget and the 100 MB per-upload limit `[INST]`. The MkDocs site travels in the same upload; its size is not measured yet.
- **Non-commercial use.** Vercel Hobby is for non-commercial personal use `[INST]`, and most GBIF records carry NC licences (≈ 70%, [sources](../data/sources.md) `[INF]`). The website must stay non-commercial.
- **"Data through" dates can lag on the website.** The bundle's content hash ignores the input dates ([ADR-0023](0023-live-operation.md), decision 10), so a day on which only input dates moved is `no-change` and is not deployed. The deployed manifest keeps the older dates until the next `published` run `[INF]`.
- **Minutes.** A month of daily updates should stay well under the 2,000 free minutes `[INF]` (design §5.5); plan 4 measures it over at least three scheduled days. One no-change update takes ≈ 4 min of job time and the rebuild ≈ 95 min `[DATA]` (next section); the three scheduled days are not yet measured.
- **No writes from the website.** User accounts or user-submitted finds would need Neon and a new ADR.
- **Launch gates** (design §5.9): the XEMA terms of use are now recorded in [sources](../data/sources.md) (commit 49f9686); the cloud rebuild that reproduces the frozen model ran on 2026-11-26/27 and passed its comparison (next section). The `docs/` read-through is not recorded here.
- **The rebuild's ICGC inputs come from the bucket.** GitHub-hosted runners could not connect to `datacloud.icgc.cat` (ConnectTimeout, rebuild run 45883861385, 2026-11-26, two attempts) `[DATA]`, so the rebuild takes the two ICGC files from `static/icgc/` in the bucket, copied from the local store and checked by SHA-256 (`rebuild.STATIC_INPUTS`; `rebuild --static-from`). Owner's decision, 2026-11-26.
- **Accounts.** Only the owner can create the Cloudflare and Vercel accounts, the tokens and the GitHub secrets (design §5.8).

### First cloud run (2026-11-26/27)

All rows `[DATA]`, GitHub-hosted ubuntu runner (Linux), from the run IDs and the rebuild log `rebuild-20261126T224352Z` named in each row.

| Item | Measured | Earlier estimate / note |
|---|---|---|
| Rebuild wall clock | ≈ 95 min (22:43 → 00:18 UTC), run 45906572087 | limit 360 min per job (decision 9); the rain step alone took 2,707 s locally |
| Steps that dominate (s) | rain 2,478; xema 1,707; gbif_newest 798; update 431; era5land 90; table 25; elevation 9; folds 8; gbif_frozen 5; refit 3 | rain 2,478 s on the runner vs 2,707 s locally (table above) |
| Rebuild peak RSS | 5.22 GB, reached at the table step and kept to the end (`peak_rss_bytes_so_far`) | design: about 5 GB per step; runner 7–8 GB `[INST]` |
| Rebuild comparison | ok: `reference_max_abs` 8.85e-14, `clim_tmax_max_abs` 3.6e-15, stations equal; 8,143 training rows, 287 presence cell-weeks; no accepted differences | gate `REFERENCE_TOL = 1e-9` ([ADR-0023](0023-live-operation.md)) |
| Rebuild output in R2 | `rebuild/45906572087/`: 150 objects, 676 MB (`aws s3 ls --summarize`) | free tier 10 GB-month `[INST]` |
| No-change update job | ≈ 4 min of job time (17:55:26 → 17:59:04; 17:59:07 → 18:03:17), runs 46045543484 and 46045547635 | the minute budget (2,000 a month `[INST]`) is not yet checked over scheduled days |
| First production deploy | 2026-11-27, update run 46038032856 (forced deploy after promote), <https://rovellons.vercel.app> (Vercel Hobby, production alias) | |
| Bundle at first deploy | XEMA to 2026-11-25, ERA5-Land to 2026-11-21, GBIF created 2026-11-26; 16 live weeks (deployed `manifest.json`) | the week of 2026-11-23 waits for ERA5-Land to 2026-11-22 |

- **R2 jurisdiction** (owner, 2026-11-26): the bucket is in the EU jurisdiction; the repository variable `R2_JURISDICTION` chooses the endpoint (commit 198ac64).
- **Vercel token** `[DATA]` (runs 46002898039 failed, 46038032856 ok): a token limited to the project can deploy (the owner refused a full-account token). `VERCEL_ORG_ID` must be the team ID `team_…`; a wrong value gives "Project not found".
- **Launch URL checks** `[DATA]` (curl, 2026-11-27): `/`, `/sobre`, `/sobre/`, `/troballes`, `/docs/` and `/docs/model-card/` answer 200; `/sobre.html` gives 308 to `/sobre` and `/docs` 308 to `/docs/`; an unknown path gives the 404 page; `data/seasons/*.json.gz` is served as `application/gzip` without `Content-Encoding`; `manifest.json` is Brotli-compressed.
- **Schedule** `[DATA]`: the 07:00 UTC cron did not fire on 2026-11-27, the first day after the workflows reached main. Step 6 (three scheduled days and the month's minutes under 2,000) is still open.
- **Failure path** (Step 4) `[DATA]`: update run 46044971415 with `simulate_failure=after-update` failed after the state sync; no new Vercel deployment was made and the site did not change. GitHub sent the failure e-mails to the owner, who confirmed them on 2026-11-28 `[DATA]`.
- **Overlap** (Step 5) `[DATA]`: update runs 46045543484 and 46045547635 were dispatched back to back; the second stayed pending until the first ended (17:59:04 → 17:59:07 UTC); both were `no-change`, with no deploy. This is consistent with the concurrency group of decision 6, as observed in these two runs `[INF]`.

## Alternatives considered

- **B: Postgres (Neon) plus a Vercel app** (design §4). Live SQL and a path to user writes, but a database to keep within limits, credentials at runtime, a server path to keep fast and a schema to migrate, for data that change once a week. Rejected by the owner (2026-11-12).
- **C: static site plus Neon for statistics only** (design §4). Two stores to keep consistent for one benefit, SQL in a browser; DuckDB gives SQL over the same files. Rejected by the owner (2026-11-12).
- **Vercel Blob for the web data:** 10,000 reads a month and a 30-day block when exceeded `[INST]`. A public map would hit it (design §5.2).
- **A public R2 bucket through `r2.dev`:** rate-limited and "not intended for production" `[INST]`; serving R2 publicly needs a custom domain. The deployment already carries the data.
- **A public repository** (4 vCPU, 16 GB, no minute limit `[INST]`): the owner keeps the repository private (2026-11-13). Going public later would only make the runs faster (design §7, call 8).

## Open points for the owner

**Accepted 2026-12-03** (owner): the ADR as written. Points 1 and 3 are thereby decided as they stand (the design's calls; no redeploy on `no-change` days, the "data through" dates may lag). Points 4 and 5 stay open: they wait on vendor pages and on Meteocat's answer, not on a decision. Point 6 is a note.

1. Accept or change the design's calls this ADR rests on: data inside the Vercel deployment with a private R2 (call 1), a daily `update` (call 2), sizing for the private runner (call 8), the bucket lock on the live prefix (call 9).
2. The deploy rule of decision 5 (builder): deploy on `published`, and retry by comparing hashes with the last deploy. **Accepted by the owner on 2026-11-17.**
3. Whether the lag of the "data through" dates on `no-change` days is acceptable, or whether such days should redeploy (one deployment a day, within the 100 a day `[INST]`).
4. The Vercel rollback and retention properties of the Consequences, and the R2 bucket lock (decision 7), to be confirmed against the vendors' pages. The failed-workflow e-mail (decision 6) works: the owner received the e-mails of the failed update runs of 2026-11-27, including the simulated failure (run 46044971415) `[DATA]`. The concurrency group behaved as designed on 2026-11-27: of two updates dispatched back to back, the second waited for the first (runs 46045543484, 46045547635) `[DATA]`.
5. The XEMA terms of use, a launch gate (design §5.9): checked on 2026-11-26 and ambiguous. The owner chose to publish with the Meteocat attribution and the open-data licence, and to ask Meteocat in writing; open until Meteocat answers ([sources](../data/sources.md)) `[DATA]`.
6. The design's own header still says "draft for the owner's approval", while the plans (`docs/superpowers/plans/README.md`, not published) record the owner's approval on 2026-11-13. The header is stale; this task did not edit the design.
