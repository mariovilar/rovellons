# ADR-0010: Python in production and study; R only as a verification bench

- **Status**: Accepted
- **Date**: 2026-10-19

## Context

The pipeline is planned in Python ([architecture](../architecture.md)) and the web app in TypeScript ([ADR-0001](0001-monorepo.md)). In this field, though, several reference tools are R packages:

- The benchmark used `ranger` and `mlr3mbo` ([@morera2024ecoinf](../literature/notes/morera2024ecoinf.md) §2.2 `[PR-FT]`), with weather interpolated by `meteoland` ([@morera2024phd](../literature/notes/morera2024phd.md) `[THESIS]`).
- The canonical implementations of several methods in the study track are R packages: `mgcv`, `lme4`, `glmmTMB`, `dlnm` and `CAST`.

Running two languages in production doubles environments, CI and failure modes. Excluding R entirely has two costs:

- The benchmark cannot be replicated with its own tools.
- The Python GLMM/GAM routes, which are less mature, have nothing independent to be checked against.

## Decision

- **Python** for `pipeline/`, `study/` and `scripts/`. These run in production and are where the methods are learnt.
- **R** only in `reference/`, as a verification bench:
  - managed with `renv`;
  - standalone scripts, no `rpy2`;
  - never imported or called by the pipeline.
- Python and R exchange **files only**: input datasets (e.g. module 00 simulations) and small result tables (coefficients, variance components, RMSE). No shared code.
- `reference/` has exactly three jobs:
  1. **Benchmark replication** (needs the CTFC–UdL data). Re-run the *L. deliciosus* model with `ranger` + `mlr3mbo` under 10-fold environmental CV, with weather from `meteoland`, and check that the error is close to RMSE 30.03 kg/ha/yr. This number becomes the anchor for H13.
  2. **GLMM/GAM cross-check** (can start now on simulated data). Fit the same models with `glmmTMB`/`mgcv` and with the Python routes below. Compare the estimates with each other and with the simulated truth.
  3. **Spot checks of hand-built components.** Compare our DLNM cross-basis with `dlnm`, and our AOA index with `CAST`, on the same inputs.
- Restricted data used in `reference/` follow [ADR-0006](0006-restricted-data.md) exactly as in Python.

### Python routes and their R references

Versions are the latest on PyPI on 2026-10-19. The APIs named were checked in those releases.

| Need | Python route (production / study) | R reference (verification) | Known gap of the Python route |
|---|---|---|---|
| GLM: Gamma, Tweedie, negative binomial | `statsmodels` 0.15 `GLM`; `glum` 3.4 for penalised or large fits | `glm` | none material |
| Gaussian mixed model (e.g. log-yield) | `statsmodels` `MixedLM` | `lme4::lmer` | crossed plot × year effects only through variance components (`vc_formula`), which is clumsy |
| Non-Gaussian GLMM, hurdle, zero-inflated | `bambi` 0.21 (PyMC), families `bernoulli`, `gamma`, `negativebinomial`, `hurdle_lognormal`, `hurdle_gamma`, `hurdle_poisson`, `hurdle_negativebinomial`, `zero_inflated_*`; fast check with `statsmodels` `BinomialBayesMixedGLM` / `PoissonBayesMixedGLM` (variational Bayes) | `glmmTMB`, `lme4::glmer` | no maximum-likelihood (Laplace) fit; Bayesian, so priors must be stated and MCMC diagnosed |
| GAM | `statsmodels` `GLMGam` (`BSplines`, `CyclicCubicSplines`; penalty via `select_penweight` / `select_penweight_kfold`); `pygam` 0.12 (`te()`, `gridsearch`) | `mgcv` | smoothing selection less refined than `mgcv` REML; no random effects |
| GAMM (smooths + random effects) | `bambi` with `bs()` or `hsgp()` terms plus group effects | `mgcv::gamm` / `gam` with `s(…, bs = "re")` | Bayesian only |
| Distributed lag non-linear models | own cross-basis (spline in exposure ⊗ spline in lag) → GLM/GAM | `dlnm` | hand-built |
| Random forest | `scikit-learn` 1.9 `RandomForestRegressor` | `ranger` | different defaults (e.g. `max_features` vs `mtry`); both are tuned |
| Bayesian hyperparameter tuning | `optuna` 5.0 | `mlr3mbo` | different optimiser; tuning budget reported |
| Environmental block CV | k-means on predictors → `GroupKFold` | (as in the benchmark) | hand-built |
| Area of applicability | own implementation of the dissimilarity index (Meyer & Pebesma 2021) | `CAST` | hand-built |
| Plot-level weather | station data and ERA5-Land with `xarray` | `meteoland` | differs from the benchmark's weather unless replicated |
| Causal estimators | `statsmodels` / `linearmodels` 7.1 (DiD, event studies); `dowhy` 0.14; `econml` 0.17 | — | — |
| Glass-box boosting (GAM-like) | `interpret` 0.7 (Explainable Boosting Machine) | — | optional bridge between modules 02 and 04 |

## Consequences

- H13 gets two reference numbers:
  - the published RMSE 30.03;
  - our replication with the original tools.
  The second isolates our model's gain from implementation and weather differences `[INF]`.
- Non-Gaussian mixed models are still learnt the Bayesian way in Python, but each conclusion has an independent frequentist check.
- A second environment (`renv.lock`) must be kept working. To contain this, `reference/` has no CI requirement beyond "the scripts run", and is not on the forecast's critical path.
- If CTFC data never arrive, job 1 is dropped. Jobs 2–3 still stand.

## Alternatives considered

- **Python only** (first draft of this ADR, withdrawn the same day before publication). It was simpler, but the benchmark could not be replicated and there was no independent check of the GLMM/GAM routes.
- **R for all statistics, Python for the pipeline.** Uses the best tools, but means two production languages and duplicated feature engineering.
- **`rpy2` bridge.** Adds an R installation to every Python environment and makes failures opaque.
