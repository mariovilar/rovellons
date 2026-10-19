# reference/

R verification bench ([ADR-0010](../docs/adr/0010-r-verification.md)). Nothing here is part of the forecast; the pipeline never imports or calls it.

| Job | Folder (planned) | Needs | Compares |
|---|---|---|---|
| Benchmark replication | `benchmark/` | CTFC–UdL plot data (restricted, ADR-0006) | `ranger` + `mlr3mbo` + `meteoland`, 10-fold environmental CV → RMSE vs 30.03 kg/ha/yr (H13) |
| GLMM/GAM cross-check | `glmm_gam/` | module 00 simulations | `glmmTMB`, `mgcv` vs `bambi`, `statsmodels`, `pygam` |
| Spot checks | `spot_checks/` | module 00 simulations | `dlnm` vs our cross-basis; `CAST` vs our AOA index |

Conventions

- Environment managed with `renv`; commit `renv.lock`, not `renv/library/`.
- Standalone `.R` scripts; no `rpy2`.
- Exchange with Python through files only. Inputs are read from `data/` (never committed). Outputs are small result tables (coefficients, variance components, RMSE) written to `data/reference/` and summarised, with evidence labels, in the relevant `docs/study/` or `docs/modeling/` page.
- Restricted data rules (ADR-0006) apply unchanged: no rows, plot IDs or coordinates in committed files.
