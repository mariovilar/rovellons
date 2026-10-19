# 01 · Logistic regression — occurrence

**Question.** Given the weather of the previous weeks and the site, what is the probability that *Lactarius* fruits in a plot (or H3 cell) this week? Informs **H1** (lag), **H2** (rain persistence) and **H14** (September threshold).

## Concepts to review

- [ ] Bernoulli likelihood, logit link, odds ratios and their interpretation on log vs linear predictors (e.g. per 10 mm vs per log-mm)
- [ ] Maximum likelihood, Wald vs likelihood-ratio tests, deviance
- [ ] Non-linearity: polynomial vs natural splines vs hinge (piecewise-linear) terms for thresholds
- [ ] Complete/quasi-complete separation; Firth / ridge as remedies
- [ ] Rare events and class imbalance (most plot-weeks are zeros)
- [ ] Calibration (reliability curves, Brier score) vs discrimination (AUC); why AUC alone is not enough to judge a forecast
- [ ] Presence-only data: logistic regression with background points ≈ inhomogeneous Poisson process ≈ MaxEnt; what the intercept means then

## Data

- Simulation (module 00) with a planted September threshold at 70 mm.
- Public: GBIF/iNaturalist presences of *L. deliciosus* in Catalonia (coordinate uncertainty ≤ 1 km) + background points + ERA5-Land weather. See [data sources](../data/sources.md).
- Later: CTFC–UdL plot × week presence/absence (true zeros).

## Exercises

1. Fit the Karavani-style annual occurrence model on simulated data and recover its coefficients ([@karavani2018agrformet-supp1](../literature/notes/karavani2018agrformet-supp1.md)).
2. Weekly version: rain accumulated over windows of 1–6 weeks; compare windows by deviance. Does the planted lag come out?
3. Threshold: compare linear, log, spline and hinge terms for September rain; estimate the hinge location with a profile likelihood and a CI (**H14**).
4. Persistence vs total: rain days vs total mm with both in the model (**H2**); check collinearity.
5. Calibration on held-out years, not only AUC.
6. Presence-only on GBIF: show how sampling bias shifts the fitted surface (prepares module 07).

## Pitfalls specific to this project

- Literature reports ORs on different scales (per 10 mm in a thesis vs log-mm in the paper: [@taye2014msc](../literature/notes/taye2014msc.md) vs [@taye2016funeco](../literature/notes/taye2016funeco.md)); convert before comparing.
- GBIF presences are not fruiting/no-fruiting data; the response changes meaning.

## Deliverable

Verdict on H1/H2/H14 from simulation (method check) and, when available, from real data; preferred functional form for rain in the occurrence stage.
