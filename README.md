# rovellons

**A weekly, validated forecast of where and when *Lactarius* sect. *Deliciosi* ("rovellons") fruit in Catalonia — built on the published evidence, not on intuition.**

> Status: **modelling phase.** The Python pipeline builds a presence-only weekly model from GBIF records and public weather. Its two frozen versions were scored once on the held-out seasons 2023–2025 (2026-11-11): M1 (ERA5-Land rain) and M2 (Meteocat XEMA station rain). Both beat the mandatory baselines of [`docs/modeling/validation.md`](docs/modeling/validation.md) ([final evaluation](docs/modeling/final-evaluation.md)). M2 forecasts are live at <https://rovellons.vercel.app> since the first production deploy on 2026-11-27 `[DATA]`; a daily cloud update adds each week once its weather data are complete (see the [model card](docs/model-card.md) and [ADR-0022](docs/adr/0022-cloud-hosting.md)).

## Why this project

Mushroom-forecast apps abound; none we could find publishes validation metrics. The scientific state of the art for Catalonia (CTFC–UdL permanent-plot network, 1997–2023) models **annual** productivity from **monthly** weather; the best species-specific model for *L. deliciosus* reports an environmental-CV RMSE of 30.03 kg ha⁻¹ yr⁻¹ (Morera et al. 2024). Its authors list **weekly-scale** analysis as an open research line. This project targets exactly that gap, with explicit, testable hypotheses (H1–H14) and honest validation.

## What is in the repo

| Path | What |
|---|---|
| [`docs/research/`](docs/research/index.md) | Literature synthesis: taxonomy and hosts, soils, climate drivers, phenology, site and stand, conflicts, changelog — every claim labelled by evidence level |
| [`docs/modeling/`](docs/modeling/) | Candidate predictors, hypothesis register and tests, validation protocol, models M1 and M2, final evaluation |
| [`docs/data/`](docs/data/) | Data sources, licences, caveats; status of data-access requests |
| [`docs/architecture.md`](docs/architecture.md), [`docs/adr/`](docs/adr/) | Target architecture and the decisions behind it |
| [`literature/`](literature/README.md), [`docs/literature/`](docs/literature/index.md) | Bibliography and manifest (generated), one structured note per source; PDFs stay local |
| [`docs/study/`](docs/study/index.md), `study/` | Study track: logistic regression, GLM/GLMM/GAM, trees, ensembles, clustering, time series and causal inference, each applied to a project question |
| `reference/` | R verification bench: replication of the published benchmark and cross-checks of the Python models ([ADR-0010](docs/adr/0010-r-verification.md)) |
| `pipeline/` | The Python pipeline: data builds, models, cross-validation, hypothesis tests and the final evaluation (`rovellons` CLI) |
| `web/`, `contracts/` | Placeholders for the static web app and the data contract between it and the pipeline |

## Key findings so far (details and sources in `docs/research/`)

- Late-summer rain drives fruiting; September rain shows the clearest threshold-like response (≈60–80 mm, visual reading of Morera et al. 2024 Fig. S2).
- The season shifts by ~6–7 weeks from montane to meso-Mediterranean pine forests (Morera et al. 2024 Fig. 2).
- *Lactarius*-specific optima favour **open stands** (basal-area optimum ≈10 m² ha⁻¹ in Pyrenean Scots pine; thinning effects are real but transient).
- Taxonomy matters: *L. deliciosus* grows on neutral-to-calcareous soils; only *L. quieticolor* is acidophilous (Nuytinck & Verbeken 2005), which reframes earlier "acid soil" results.

## Working with LLM agents

Read [`AGENTS.md`](AGENTS.md). In short: evidence labels on every claim, notes before full texts, never commit literature or data.

## Licences

Code: MIT ([`LICENSE`](LICENSE)). Documentation and literature notes: CC BY 4.0 ([`LICENSE-docs`](LICENSE-docs)). Third-party literature and data keep their own terms and are not redistributed here.
