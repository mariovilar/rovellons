---
key: collado2018foreco
title: "Linking fungal dynamics, tree growth and forest management in a Mediterranean pine ecosystem"
authors: "Collado E., Camarero J.J., Martínez de Aragón J., Pemán J., Bonet J.A., de-Miguel S."
year: 2018
venue: "Forest Ecology and Management 422:223–232"
doi: "10.1016/j.foreco.2018.04.025"
type: article
in_corpus: true
read: full-text
evidence: PR-FT
scope: AGR
region: "Catalonia – Poblet, P. pinaster (thinning experiment)"
topics: [thinning, climate, stand]
match: ["S0378112718301993"]
access: "subscription"
---
# Fungal dynamics, tree growth and thinning at Poblet (Collado 2018)

**One-line takeaway.** Total ECM yield at Poblet tracks same-year latewood growth and Aug–Sep rain; it does not provide evidence that previous-year growth predicts *Lactarius*. [PR-FT, AGR]

## Design
- Poblet *P. pinaster* (planted 1963–1968, stated 50–55 yr), 594–1013 m.
- 27 plots of 100 m²: 14 unthinned (from 2008) + 13 thinned in summer 2009 (28–71% of basal area).
- Weekly sampling Sept–Dec, 2008–2014 (controls) / 2009–2014 (thinned).
- Response = all ECM mushrooms (and saprobes); **not *Lactarius*-specific**.
- Plot climate interpolated (meteoland/DAYMET); dendrochronology: earlywood, latewood (LW), latewood intra-annual density fluctuations (IADFs).

## Key results
- Table 1 mean annual ECM yield per plot: controls 0.56–170.49 kg/ha/yr; thinned 19.33–219.96.
- Spearman: only Aug and Sep precipitation correlated positively with ECM yield; ECM occurrence with Aug, Sep, Oct precipitation. No significant correlation with monthly mean temperature.
- Thinning: strong immediate positive effect in 2009–2010; plots thinned ~35% had the highest ECM production (§3.1). In heavily thinned plots the LW–ECM relation turned negative.
- Lags: strongest raw ECM–LW correlation at lag 0; controlling for September precipitation, strongest at lag 2.
- Table 2: ECM occurrence \(\operatorname{logit} = 1.833 + 0.434\cdot\ln(\text{IADFs}+0.01)\), AUC 0.93. Conditional ECM yield model RMSD 96.15 kg/ha/yr (CF 1.358).
- IADFs frequency correlates with September precipitation (Fig. 3E): dendro predictors largely proxy late-summer rain.

## Relevance for the model
- Aug–Sep rain window confirmed at ECM-guild level at Poblet (H1–H3).
- Weak evidence on the "previous-year productivity" predictor: does not support it for *Lactarius* (see docs/research/climate-drivers.md).
- Intermediate thinning (~30–35%) best for total ECM.

## Caveats and inconsistencies
- Eq. 6 extraction is garbled (whether IADFs enters as \(\ln(\text{IADFs}+0.01)\)); check the PDF before reuse.
- Site climate given as 659 mm / 11.8 °C here vs 524 mm / 14 °C in collado2021ecolind (same station, different altitude stated).
- Plot counts differ from bonet2012foreco (14 vs 17 controls).

## Data availability
No statement.
