# Study track

A structured refresher of the core statistical-learning toolkit, **built on the project's own questions**. Every module answers a question the forecast actually needs answered, so the study work and the project reinforce each other instead of competing for time.

> Decision record: [ADR-0009](../adr/0009-study-track.md). Notebooks live in `study/` (repository root); this section is the syllabus and the place where conclusions are written up.

## Rules

1. **One question per module, tied to the project.** Each module names the hypothesis (H#, see [hypotheses](../modeling/hypotheses.md)) or design decision it informs.
2. **Theory recap is short and personal.** A page of your own notes per method (assumptions, estimator, diagnostics, failure modes) — not a textbook rewrite.
3. **Simulate first, then real data.** Until the CTFC–UdL plot data arrive, fit every method on data simulated from published models (known truth → can you recover it?), then on the public data (GBIF presences + ERA5-Land/Meteocat). See [module 00](00-simulation-sandbox.md).
4. **Every module ends with a verdict** in its page: what the method says about the question, how sure we are, and what (if anything) moves to `docs/modeling/`. Evidence labels apply: conclusions from simulated data are `[INF]` about methods, never findings about mushrooms.
5. **Study ≠ production.** Notebooks may be messy; anything reused by the forecast is moved into `pipeline/` with tests.
6. **Restricted data never appear in committed notebook output** (no rows, no plot IDs, no coordinates). Notebooks are committed as `.py` files without outputs.

## Modules

| # | Module | Methods | Project question | Informs |
|---|---|---|---|---|
| 00 | [Simulation sandbox](00-simulation-sandbox.md) | Data-generating processes from published equations | Can we generate realistic synthetic plot × week data with known truth? | All modules |
| 01 | [Logistic regression](01-logistic-occurrence.md) | Logistic GLM, splines, calibration, separation | Does fruiting occur this week in this cell? | H1, H2, H14 |
| 02 | [GLM, GLMM and GAM](02-glm-glmm-gam.md) | Gamma/Tweedie GLM, hurdle models, random effects, GAM | How much fruits, given that it fruits? | H3, H6; two-part design |
| 03 | [Decision trees](03-trees.md) | CART, pruning, interpretability | Where are the thresholds (e.g. September rain)? | H14, H7 |
| 04 | [Random forests and boosting](04-random-forests-boosting.md) | RF, gradient boosting, PDP/ALE, importance pitfalls, block CV | Can we match/beat Morera 2024 (RMSE 30.03) honestly? | H13, ADR-0008 |
| 05 | [Clustering](05-clustering.md) | k-means, GMM, hierarchical, functional clustering of curves | Are Morera's four bioclimatic regions the right strata? Are there phenology types? | H4, H5 |
| 06 | [Time series](06-time-series.md) | ACF/PACF, decomposition, distributed-lag models, rolling-origin CV | What is the rain→fruiting lag at weekly resolution? | H1, H2, H5, H12 |
| 07 | [Causal inference](07-causal-inference.md) | DAGs, potential outcomes, adjustment, DiD, sensitivity | What is the causal effect of thinning, and how biased are citizen-science presences? | Stand effects; GBIF bias |

Suggested order: 00 → 01 → 02 → 03 → 04 → 06 → 05 → 07. Modules 06 and 07 benefit most from the CTFC data; 01–04 can be done well on simulation + public data.

## Core references (textbooks and methods papers)

These are standard methodological references, not project evidence, so they are not in the literature corpus.

- James, Witten, Hastie, Tibshirani (2021). *An Introduction to Statistical Learning*, 2nd ed. (ISLR2; Python edition 2023).
- Hastie, Tibshirani, Friedman (2009). *The Elements of Statistical Learning*, 2nd ed.
- Gelman, Hill, Vehtari (2020). *Regression and Other Stories*.
- Wood (2017). *Generalized Additive Models: An Introduction with R*, 2nd ed. (theory, and the `mgcv` used for cross-checks in `reference/`; see [ADR-0010](../adr/0010-r-verification.md)).
- Hyndman, Athanasopoulos (2021). *Forecasting: Principles and Practice*, 3rd ed.
- Gasparrini, Armstrong, Kenward (2010). Distributed lag non-linear models. *Statistics in Medicine* 29:2224–2234.
- Roberts et al. (2017). Cross-validation strategies for data with temporal, spatial, hierarchical, or phylogenetic structure. *Ecography* 40:913–929.
- Meyer, Pebesma (2021). Predicting into unknown space? Estimating the area of applicability of spatial prediction models. *Methods in Ecology and Evolution* 12:1620–1633.
- Hernán, Robins (2020). *Causal Inference: What If*.
