# 00 · Simulation sandbox

**Question.** Can we generate synthetic plot × week data whose "true" structure comes from published models, so every later method can be tested against a known answer?

**Why first.** Until the CTFC–UdL plot data arrive ([access requests](../data/access-requests.md)), simulation is the only way to practise methods on data with the right shape: zero-inflated, hierarchical (plots within regions, years), seasonal, and with lagged weather effects. It is also the honest way to check whether a method *can* recover an effect before believing what it says on real data.

## Building blocks (all from verified sources)

| Component | Source | What to take |
|---|---|---|
| Occurrence (logistic) | [@karavani2018agrformet-supp1](../literature/notes/karavani2018agrformet-supp1.md) Table S3 `[PR-SUPP]` | \(\operatorname{logit} p = -7.589 + 0.466\cdot\text{raindays}_\text{Sep} + 1.144\cdot\log(P_\text{Oct}) + 0.369\cdot\text{Tmin}_\text{Nov}\) |
| Conditional yield (log scale) | same, Table S3 `[PR-SUPP]` | \(\ln y = -9.236 + 0.127\cdot(\text{raindays}_\text{Aug+Sep}) - 0.045\cdot P_\text{Oct} + 1.006\cdot\sqrt{P_\text{Oct}} + 2.823\cdot\log(T_\text{Nov})\) (hump in October rain, optimum ≈125 mm `[INF]`) |
| Stand effect (basal area hump) | [@demiguel2014foreco](../literature/notes/demiguel2014foreco.md) Table 3 `[PR-FT]` | \(\beta_1\cdot\ln G + \beta_2\cdot\sqrt{G}\) with marketed \(\beta_1 = 1.988\), \(\beta_2 = -0.846\) (occurrence) |
| Weekly calendar by region | [@morera2024ecoinf](../literature/notes/morera2024ecoinf.md) Fig. 2 `[PR-FT, visual reading]` | onset/peak/end per bioclimatic region (see [phenology](../research/phenology.md)) |
| Inter-annual variability | [@alday2017scirep](../literature/notes/alday2017scirep.md) `[PR-FT]` | year explains ≈44% of variance, plot ≈34% (AGR: mycorrhizal biomass, Scots pine) → random year and plot effects |
| Weather | ERA5-Land / Meteocat (real series) | drive the simulation with real weather so lags and autocorrelation are realistic |

Caveats: Karavani's models are annual and for one site (Poblet, *P. pinaster*, 2008–2015); de-Miguel's are for the marketed group (AGR). The simulator borrows *shapes and magnitudes*, it does not claim these are the true Catalan weekly processes.

## Exercises

1. Write a generator: plots (region, basal area, aspect) × years × weeks → occurrence (Bernoulli) and yield (log-normal given occurrence), with random year and plot intercepts.
2. Distribute annual simulated yield across weeks with the regional calendar; add weekly noise.
3. Plant known effects you will try to recover later: a 2–4-week rain lag (module 06), a September threshold at 70 mm (modules 01, 03), a thinning effect that decays over two years (module 07).
4. Produce three datasets: *easy* (large \(n\), weak noise), *realistic* (≈130 plots × 25 years like the CTFC network), *hard* (realistic + presence-only sampling biased towards roads, for module 07).

## Deliverable

`study/00_simulation/simulate.py` plus a short page of the data-generating process with its parameters and their sources. The generator is reused by every module.
