# 02 · GLM, GLMM and GAM — how much fruits

**Question.** Given that fruiting occurs, how much (kg/ha)? And how should zeros, plots and years be modelled? Informs **H3** (functional form of rain), **H6** (previous-year signal) and the two-part (hurdle) design used across the literature.

## Concepts to review

- [ ] Exponential family, link vs variance function; Gaussian on \(\log(y)\) vs Gamma(log) vs Tweedie
- [ ] Back-transformation bias: why de-Miguel et al. multiply by a Snowdon factor (\(\text{CF} = 2.301\) for marketed; 12.47 in Bonet 2008's *Lactarius* model signals poor fit) — [@demiguel2014foreco](../literature/notes/demiguel2014foreco.md), [@bonet2008annforsci](../literature/notes/bonet2008annforsci.md)
- [ ] Zero-inflated vs hurdle (two-part) models; Tweedie as a single-model alternative for zero-heavy continuous data
- [ ] Random intercepts and slopes; crossed random effects (plot, year); partial pooling; ICC
- [ ] GLMM estimation: Laplace / adaptive quadrature vs variational Bayes vs MCMC; priors, R-hat, effective sample size, posterior predictive checks
- [ ] GAMs: penalised splines, effective degrees of freedom, `te()` interactions (e.g. month × rain), concurvity
- [ ] Model comparison: AIC/BIC vs cross-validated deviance

## Data

Simulation (module 00) with random year and plot effects; later CTFC–UdL data.

## Exercises

1. Reproduce de-Miguel's two-stage structure on simulated data; verify the basal-area optimum \(\sqrt{G^*} = -2\cdot\beta_1/\beta_2\) (≈22 m²/ha for marketed occurrence) is recovered.
2. Compare log-normal + Snowdon, Gamma GLM and Tweedie GLM for conditional yield; predictive error on held-out years.
3. Add crossed random effects for plot and year; compare the variance shares with Alday's ≈44% (year) and ≈34% (plot) ([@alday2017scirep](../literature/notes/alday2017scirep.md)).
4. GAM for October rain: is Karavani's hump (optimum ≈125 mm, `[INF]` from Table S3) supported or an artefact of the \(\sqrt{P} - P\) parameterisation? (**H3**)
5. Add previous-year productivity as a covariate under different simulated truths (with and without a carry-over effect) and see when it is identifiable (**H6**).

## Tooling (Python; R cross-check in `reference/`, [ADR-0010](../adr/0010-r-verification.md))

| Task | Tool |
|---|---|
| GLMs (log-normal, Gamma, Tweedie) | `statsmodels` `GLM` |
| Gaussian mixed model on \(\log(y)\) | `statsmodels` `MixedLM` (crossed effects via `vc_formula`) |
| Hurdle / two-part model with crossed plot and year effects | `bambi`, family `hurdle_lognormal` or `hurdle_gamma`: the de-Miguel/Karavani two-stage structure as a single model |
| Fast approximate GLMM (cross-check) | `statsmodels` `BinomialBayesMixedGLM` |
| GAM | `statsmodels` `GLMGam` or `pygam`; `CyclicCubicSplines` for week of year |
| GAMM | `bambi` with `bs()` or `hsgp()` terms plus `(1|plot)` |

Exercise 3 doubles as a tool check. Fit the same crossed-effects model three ways:

- with `bambi`;
- with `BinomialBayesMixedGLM`;
- in `reference/`, with `glmmTMB`.

Compare the variance components with each other and with the simulated truth. Do the same for exercise 4: compare `GLMGam` and `pygam` with `mgcv`.

## Deliverable

Recommended structure for the yield stage (family, random effects, functional form of rain) with evidence from simulation and, later, real data.
