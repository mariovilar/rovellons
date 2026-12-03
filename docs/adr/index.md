# Architecture Decision Records

An **architecture decision record** (ADR) is a short page that writes down one decision that shapes the project: the problem behind it (*Context*), the rule we chose (*Decision*), what it makes easier or harder (*Consequences*) and what we rejected and why (*Alternatives considered*). When someone asks "why is it done this way?", the answer is already written, with its evidence.

| Status | Meaning |
|---|---|
| Proposed | Written, waiting for the owner's decision |
| Accepted | In force: code and docs follow it |
| Superseded by ADR-XXXX | Replaced by a later ADR; kept, never deleted |
| Deprecated | No longer applies, with nothing replacing it |

**When to write one:** a choice that touches more than one module, changes the model, its data or its validation, or would be costly to undo. A change that would contradict an accepted ADR needs a new ADR, not a silent change ([AGENTS.md](https://github.com/mariovilar/rovellons/blob/main/AGENTS.md) §4). New records start from [the template](0000-template.md); an accepted record is amended only with a dated note.

| ADR | Decision | Status |
|---|---|---|
| [0001](0001-monorepo.md) | Single repository for pipeline, web, contracts and docs | Accepted |
| [0002](0002-literature-local-only.md) | Literature full texts local only; notes, bib and manifest committed | Accepted |
| [0003](0003-citekey-scheme.md) | Citekey scheme | Accepted |
| [0004](0004-evidence-labels.md) | Evidence labels mandatory for factual claims | Accepted |
| [0005](0005-hypothesis-register.md) | Hypothesis register drives experiments | Accepted |
| [0006](0006-restricted-data.md) | Handling of restricted data | Accepted |
| [0007](0007-target-and-resolution.md) | Target taxon and temporal resolution | Accepted |
| [0008](0008-validation-protocol.md) | Validation protocol; leave-season-out CV for year-level covariates (amendment 2026-11-07, accepted 2026-11-13) | Accepted |
| [0009](0009-study-track.md) | Study track (notebooks as percent-format `.py`, separate from production) | Accepted |
| [0010](0010-r-verification.md) | Python in production and study; R only in `reference/` for verification (benchmark replication, GLMM/GAM cross-checks) | Accepted |
| [0011](0011-python-tooling.md) | Python tooling: uv-only, PEP 723 scripts, pyproject deferred until `pipeline/` | Accepted |
| [0012](0012-h3-resolution.md) | H3 grid resolution 7 | Accepted |
| [0013](0013-weather-base-source.md) | ERA5-Land daily as the base weather source; Meteocat only for H10 | Accepted |
| [0014](0014-pipeline-project-layout.md) | `pipeline/` as a standalone uv project with src layout | Accepted |
| [0015](0015-presence-only-validation.md) | Presence-only response (binomial share of fungal observer-days) and validation splits | Accepted |
| [0016](0016-first-model.md) | First model: binomial GAM (pygam, week × cell-climate tensor) with a gradient-boosting reference; two smoothing penalties and parametric rain terms (amended 2026-11-05) | Accepted |
| [0017](0017-h10-station-rain.md) | H10 station rain: own Daymet-method interpolation of XEMA + AEMET (checked against meteoland), ERA5 + station residuals, and ROCIO_IBEB, vs ERA5-Land | Accepted |
| [0018](0018-h6-previous-year-ndvi.md) | H6 previous-year NDVI: MODIS MOD13Q1 via AppEEARS, CORINE 2018 coniferous and mixed forest mask, monthly means per H3 cell | Accepted |
| [0019](0019-h7-basal-area.md) | H7 basal area: ICGC–CREAF 2016–2017 map (20 m, LiDAR), CORINE 312/313 mask, mean per H3 cell | Accepted |
| [0020](0020-h9-lithology.md) | H9 lithology: ICGC lithological groups 1:250,000 classed siliceous / carbonate / mixed from `QUIMISME`, fractions of each cell's CORINE 312/313 forest | Accepted |
| [0021](0021-m2-station-rain.md) | M2: M1 with XEMA rain (arm-B method to 2026-07-31), without the `wet_28d` and `p_season` smooths if no worse by 0.5% in three CV schemes; M1 stays frozen | Accepted |
| [0022](0022-cloud-hosting.md) | Cloud hosting: scheduled GitHub Actions, state in a private R2 bucket, web data inside the Vercel static deployment, DuckDB for statistics | Accepted |
| [0023](0023-live-operation.md) | Live operation of M2: frozen artifact with a reference check, XEMA rain and CDS temperature extended incrementally, write-once live forecasts, week labels, forest and applicability masks, rebuild from public sources | Accepted |
| [0024](0024-openmeteo-temperature-tail.md) | Open-Meteo IFS 9 km Tmax/Tmin, with frozen per-point offsets, for at most 4 days that ERA5-Land has not published yet; ERA5-Land replaces them on arrival | Accepted |
| [0025](0025-icgc-land-cover-mask.md) | ICGC land-cover map 2024 (classes 221 and 225, burns excluded; CORINE for the part of a border cell outside the map) as the forest mask instead of CORINE 2018 | Accepted |
| [0026](0026-forest-inside-the-hexagon.md) | Colour only the conifer forest (ICGC 221 + 225, 50 m) inside each hexagon from zoom 9, over a 15% tint of the hexagon, from a static cell-index layer coloured per week in the browser | Accepted |

Pending decisions (to become ADRs): none.
