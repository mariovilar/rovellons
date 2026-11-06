# reference/

R verification bench ([ADR-0010](../docs/adr/0010-r-verification.md)). Nothing here is part of the forecast; the pipeline never imports or calls it.

| Job | Folder (planned) | Needs | Compares |
|---|---|---|---|
| Benchmark replication | `benchmark/` | CTFC–UdL plot data (restricted, ADR-0006) | `ranger` + `mlr3mbo` + `meteoland`, 10-fold environmental CV → RMSE vs 30.03 kg/ha/yr (H13) |
| GLMM/GAM cross-check | `glmm_gam/` | module 00 simulations | `glmmTMB`, `mgcv` vs `bambi`, `statsmodels`, `pygam` |
| M1 cross-check | `m1/` | `rovellons export m1-reference` (real training rows, CSV in `data/reference/`) | `mgcv` REML vs `pygam` λ = 100: effective degrees of freedom, fitted shares, contrasts ([M1](../docs/modeling/m1.md#cross-check-with-mgcv-adr-0010)) |
| Arm-B interpolation check | `interp/` | `meteoland`'s own example data | `meteoland` 2.2.8 vs `pipeline/src/rovellons/interp.py`: occurrence, no-elevation weighted mean, leave-one-out skill ([ADR-0017](../docs/adr/0017-h10-station-rain.md)) |
| Spot checks | `spot_checks/` | module 00 simulations | `dlnm` vs our cross-basis; `CAST` vs our AOA index |

Conventions

- Environment managed with `renv`; commit `renv.lock`, not `renv/library/`.
- Standalone `.R` scripts; no `rpy2`.
- Exchange with Python through files only. Inputs are read from `data/` (never committed). Outputs are small result tables (coefficients, variance components, RMSE) written to `data/reference/` and summarised, with evidence labels, in the relevant `docs/study/` or `docs/modeling/` page.
- Restricted data rules (ADR-0006) apply unchanged: no rows, plot IDs or coordinates in committed files.

Setup: R from Homebrew (`brew install r`; R 4.6.2 on 2026-11-05), `renv` 1.3.1 from CRAN. `mgcv` ships with R as a recommended package. Run scripts from `reference/` so that `renv` activates: `Rscript m1/m1_crosscheck.R`. Exchange is by CSV, so `arrow` is not needed (it is slow to build against Homebrew R).
