# 07 · Causal inference — thinning effects and biased presences

**Questions.** (a) What is the causal effect of thinning on *Lactarius* fruiting, and how long does it last? (b) How much does accessibility bias in citizen-science presences distort a habitat model, and can it be corrected? Informs [site and stand](../research/site-stand.md) and the use of GBIF data in [data sources](../data/sources.md).

## Concepts to review

- [ ] Potential outcomes, estimands (ATE, ATT), identification assumptions (exchangeability, positivity, consistency)
- [ ] DAGs: confounders, colliders, mediators; d-separation; adjustment sets
- [ ] Experimental vs observational evidence: Poblet's thinning trial ([@bonet2012foreco](../literature/notes/bonet2012foreco.md); check how plots were assigned to treatments before calling it randomised) vs observational stand covariates in regional models ([@demiguel2014foreco](../literature/notes/demiguel2014foreco.md))
- [ ] Difference-in-differences and event-study designs for effects that decay over time ([@collado2021ecolind](../literature/notes/collado2021ecolind.md): the community change seen in 2009 had disappeared by 2011)
- [ ] Effect modification (thinning × September–October temperature)
- [ ] Selection bias in presence-only data: sampling effort as a collider/confounder; target-group background; bias covariates (distance to roads, population)
- [ ] Sensitivity analysis for unmeasured confounding (E-values)

## Exercises

1. Draw the DAG for "basal area → fruiting" with weather, site quality, stand age, management history and picker pressure; identify what a regional model can and cannot estimate.
2. On simulated data with a planted thinning effect that decays over two years: compare naive cross-sectional regression, DiD and an event-study estimator.
3. Simulate presences sampled preferentially near roads (module 00, *hard* dataset); fit a presence-background model with and without bias correction; quantify how far the habitat surface moves.
4. Re-read the Poblet design discrepancies across papers (plots, intensities, stand age; see [conflicts](../research/conflicts.md)) and state which estimand each paper actually identifies.

## Deliverable

A DAG page for the project, a bias-correction choice for GBIF presences, and a frank statement of which stand effects in the docs are causal (experimental) vs associational.
