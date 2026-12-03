# rovellons

**A weekly, validated forecast of where and when *Lactarius* sect. *Deliciosi* ("rovellons") fruit in Catalonia, built on traceable evidence rather than intuition.**

| | |
|---|---|
| **Live map** | <https://rovellons.vercel.app> (Catalan) |
| **Documentation** | <https://rovellons.vercel.app/docs/> (built from [`docs/`](docs/index.md)) |
| **Model card** | [`docs/model-card.md`](docs/model-card.md) |
| **Status** | Live since 2026-11-27 `[DATA]`: model M2, updated daily in the cloud ([ADR-0022](docs/adr/0022-cloud-hosting.md), [ADR-0023](docs/adr/0023-live-operation.md)) |

> Not a guide to edibility or to where you may pick. Most Catalan forest is private land; see [out-of-scope uses](docs/model-card.md#out-of-scope-uses).

## What it forecasts

For each H3 resolution-7 cell over Catalan pine forest and each ISO week, the model gives the expected **share of fungal records that are rovellons**, with a 95% interval and an area-of-applicability flag. The target is presence-only: GBIF records, weighted against all fungal records as the sampling-effort background ([ADR-0015](docs/adr/0015-presence-only-validation.md)). The map shows it as five bands. It is not a yield in kg/ha: that needs plot data this project does not use.

| Model | Weather inputs | Role |
|---|---|---|
| M1 ([ADR-0016](docs/adr/0016-first-model.md)) | ERA5-Land rain and temperature | Reference, not published |
| M2 ([ADR-0021](docs/adr/0021-m2-station-rain.md)) | Meteocat XEMA station rain, interpolated; ERA5-Land temperature, with the newest days filled from Open-Meteo ([ADR-0024](docs/adr/0024-openmeteo-temperature-tail.md)) | Live model |

Both are binomial GAMs trained on seasons 1996–2022.

## Results

Held-out seasons 2023–2025, scored once on 2026-11-11 under a pre-registered protocol ([final evaluation](docs/modeling/final-evaluation.md)) `[DATA]`. Weeks starting September–December, 1,486 cell-weeks, 61 with a presence.

| Model | Deviance per observer-day | vs climatology (95% CI) | AUC | Calibration slope |
|---|---|---|---|---|
| Climatology | 0.314 | — | 0.51 | 0.68 |
| M1 | 0.289 | −8.0% (−11.5%, −4.3%) | 0.73 | 1.36 |
| M2 | 0.290 | −7.5% (−12.1%, −2.7%) | 0.73 | 1.07 |

- Both models beat all three mandatory baselines of the [validation protocol](docs/modeling/validation.md) (climatology, rain rule, heuristic). M2 vs M1 is inconclusive.
- These scores are **not comparable** with the kg-scale benchmark of Morera et al. 2024 (RMSE 30.03 kg/ha/yr, Table S3, [morera2024ecoinf](docs/literature/notes/morera2024ecoinf.md) `[PR-SUPP]`), which needs annual per-plot yields (H13 stays open).

## Why this project

- The state of the art for Catalonia models **annual** productivity from **monthly** weather on the CTFC–UdL permanent plots: weekly sampling July–December, 1997–2022 (§2.1, [morera2024ecoinf](docs/literature/notes/morera2024ecoinf.md)) `[PR-FT]`.
- Its author lists **weekly-scale** analysis as future research (p. 217, [morera2024phd](docs/literature/notes/morera2024phd.md)) `[THESIS]`.
- We found no mushroom-forecast app that publishes validation metrics `[INF]`.

This project targets that gap with explicit, testable hypotheses (H1–H14, [register](docs/modeling/hypotheses.md)) and validation on held-out seasons.

## Key findings

What the literature says, and what our own tests found. Details and sources: [`docs/research/`](docs/research/index.md) and [hypothesis tests](docs/modeling/hypothesis-tests.md).

| Topic | Literature | Our test |
|---|---|---|
| Season timing | Peak shifts ≈6–7 weeks from montane to meso-Mediterranean pine forest (Fig. 2, visual reading, [morera2024ecoinf](docs/literature/notes/morera2024ecoinf.md)) `[PR-FT]` | **H5 supported:** peak +5.5 weeks [1.9, 10.2] later at low coastal than at high inland sites `[DATA]` |
| September rain | Threshold-like response at ≈60–80 mm (Fig. S2, visual reading, [morera2024ecoinf](docs/literature/notes/morera2024ecoinf.md)) `[PR-SUPP]` | **H14 not supported** at weekly scale: step at 70 mm β −0.21 [−0.53, +0.11] `[DATA]` |
| Form of the rain effect | Exponential ([bonet2012foreco](docs/literature/notes/bonet2012foreco.md)), logarithmic ([taye2016funeco](docs/literature/notes/taye2016funeco.md)) or an October hump ([karavani2018agrformet](docs/literature/notes/karavani2018agrformet.md), marketed group, `AGR`) `[PR-FT]` | **H3a supported:** a saturating hump of 28-day rain, optimum ≈133 mm; it is M1's rain term `[DATA]` |
| Rain source | Local storms are missed by coarse data (CTFC press statement) `[INST]` | **H10 supported** (at the threshold): station rain wins 8/10 folds, −1.14% deviance; this became M2 `[DATA]` |
| Stand density | *Lactarius* optimum ≈9.6 m²/ha basal area in Pyrenean Scots pine (Eq. 11, [bonet2008annforsci](docs/literature/notes/bonet2008annforsci.md)) `[PR-FT]`, optimum derived by us `[INF]`; thinning gains last 1–2 years ([bonet2012foreco](docs/literature/notes/bonet2012foreco.md)) `[PR-FT]` | **H7 inconclusive** at the scale of H3 cells `[DATA]` |
| Soil | All pine species of the complex grow on neutral to calcareous soils except the acidophilous *L. quieticolor* ([nuytinck2005mycotaxon](docs/literature/notes/nuytinck2005mycotaxon.md)) `[PR-FT]` | **H9 inconclusive** with ICGC lithology `[DATA]` |

## Repository layout

| Path | What |
|---|---|
| [`pipeline/`](pipeline/README.md) | Python package and `rovellons` CLI: ingest, weekly table, models, cross-validation, hypothesis tests, frozen M2, daily update, data bundle |
| [`web/`](web/README.md) | Static Next.js site (Catalan) that reads only the data bundle |
| [`contracts/`](contracts/README.md) | JSON Schemas of the bundle, exported from the pipeline's pydantic models |
| [`docs/research/`](docs/research/index.md) | Literature synthesis: taxonomy and hosts, soils, climate drivers, phenology, site and stand, conflicts, [changelog](docs/research/changelog.md) |
| [`docs/modeling/`](docs/modeling/) | Predictors, hypotheses and tests, validation protocol, baselines, M1, M2, final evaluation |
| [`docs/data/`](docs/data/) | Data sources and licences, the weekly table, the cloud store |
| [`docs/architecture.md`](docs/architecture.md), [`docs/adr/`](docs/adr/index.md) | Architecture and the decisions behind it: one architecture decision record (ADR) per decision, ADR-0001 to ADR-0026 |
| [`docs/literature/`](docs/literature/index.md), [`literature/`](literature/README.md) | One note per source; generated bibliography and manifest. PDFs and full texts stay local |
| [`docs/study/`](docs/study/index.md), [`study/`](study/README.md) | Study track: statistical methods, each applied to a project question |
| [`reference/`](reference/README.md) | R verification bench: benchmark replication and cross-checks, never a pipeline dependency ([ADR-0010](docs/adr/0010-r-verification.md)) |
| `scripts/` | PEP 723 helper scripts: literature, cloud state, weather and land-cover checks, web checks |
| `.github/workflows/` | CI, the daily `update`, the weekly `gbif` refresh, `rebuild` and `promote` |

## How decisions are recorded

Each decision that shapes the project has an **architecture decision record (ADR)** in [`docs/adr/`](docs/adr/index.md): a short page with the problem, the rule chosen, its consequences and the alternatives rejected. An ADR is *Proposed* until the owner accepts it; a later ADR can supersede it, but none is deleted. Code and docs cite them as ADR-NNNN, so "why is it done this way?" always has a written answer.

## Quick start

Python runs through [uv](https://docs.astral.sh/uv/) only ([ADR-0011](docs/adr/0011-python-tooling.md)). Run from the repository root:

```sh
# Pipeline: list the commands, run the tests
env -u VIRTUAL_ENV uv run --project pipeline rovellons --help
env -u VIRTUAL_ENV uv run --project pipeline pytest pipeline/tests

# Website on the synthetic fixture bundle (Node 24)
cd web && npm ci && npm run build && npm run e2e
```

- Data download and credentials: [`pipeline/README.md`](pipeline/README.md) and [`.env.example`](.env.example). Data land in `data/` (git-ignored) or in `$ROVELLONS_DATA`.
- Website scripts, real bundles and hosting settings: [`web/README.md`](web/README.md).
- Literature tools: [`scripts/lit/README.md`](scripts/lit/README.md).
- Cloud operation: [`docs/operations/cloud-setup.md`](docs/operations/cloud-setup.md).

## Contributing and LLM agents

Read [`AGENTS.md`](AGENTS.md) first. In short:

- every factual claim carries a citekey and an [evidence label](docs/research/evidence-levels.md);
- read the note before the full text;
- never commit literature or data;
- commits follow Conventional Commits.

## Contact

Questions, corrections or data: <mario@vilar.dev>.

## Citing

See [`CITATION.cff`](CITATION.cff), and cite the underlying sources in [`literature/references.bib`](literature/references.bib).

## Licences

Code: MIT ([`LICENSE`](LICENSE)). Documentation and literature notes: CC BY 4.0 ([`LICENSE-docs`](LICENSE-docs)). Third-party literature and data keep their own terms and are not redistributed here.
