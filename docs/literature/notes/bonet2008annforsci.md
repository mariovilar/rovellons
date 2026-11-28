---
key: bonet2008annforsci
title: "Empirical models for predicting the production of wild mushrooms in Scots pine (Pinus sylvestris L.) forests in the Central Pyrenees"
authors: "Bonet J.A., Pukkala T., Fischer C.R., Palahí M., Martínez de Aragón J., Colinas C."
year: 2008
venue: "Annals of Forest Science 65:206"
doi: "10.1051/forest:2007089"
type: article
in_corpus: true
read: full-text
evidence: PR-FT
scope: LAC
region: "Central Pyrenees – P. sylvestris, 846–1528 m"
topics: [stand, climate]
match: ["forest-2007089", "forest2007089"]
access: "unknown"
---
# Empirical mushroom yield models, Pyrenean Scots pine (Bonet 2008)

**One-line takeaway.** The marketed-*Lactarius* model peaks at a low basal area (≈9.6 m²/ha), favours north aspects and gentle slopes, and does **not** include altitude; the often-quoted "≈20 m²/ha" optimum refers to total/marketed mushrooms. [PR-FT, LAC]

## Design
- Same 1995–1997 mushroom data as bonet2004foreco, restricted to the 24 of 36 plots intact in 2006; stand variables back-calculated from 2006 measurements and growth cores.
- Elevation 846–1528 m; \(G\) 1.0–54.8 m²/ha (mean 20.6); age 10–55 yr.
- Mixed models on \(\ln(\text{annual yield})\) with random plot and year effects.

## Key results
- Table I: marketed *Lactarius* mean **7.9 kg/ha** (SD 21.6, max 104.5).
- Eq. 11, marketed *Lactarius* (all coefficients \(p < 0.05\)):
  \(\ln y = -0.192 + 1.016\cdot\ln G - 0.106\cdot G + 1.489\cdot\cos(\text{Asp}) - 0.0151\cdot\text{Slo}^{1.5}\)
  - Snowdon CF **12.472** (very large → poor fit of the fixed part); variances: plot 0.527, year 0.847, residual 1.659 (Table II).
  - Fixed-effect optimum \(G^* = 1.016/0.106 = \mathbf{9.6}\) **m²/ha** [INF].
- Other groups: total \(\ln y = 0.981 + 2.483 \ln G - 0.128\, G + 0.934 \cos(\text{Asp}) - 0.0135\, \text{Slo}^{1.5}\) (optimum ≈19.4 [INF]); marketed \(-6.236 + 1.246 \ln G - 0.0599\, G + 0.00459\, \text{Alt}\) (optimum ≈20.8 [INF]); edible includes altitude.
- **Altitude is not in the *Lactarius* model**; it is significant only for edible and marketed totals.
- Year factor vs autumn rain (Table III, total): 1995 +0.006 (60.0 mm), 1996 +0.564 (72.6 mm), 1997 −0.571 (33.2 mm).

## Relevance for the model
- Basal-area shape for *Lactarius*: open stands (low optimum); north-aspect term cos(Asp) and slope penalty as candidate site features.
- Corrects the earlier report claim (v1) of a ~20 m²/ha optimum for *Lactarius*.

## Caveats and inconsistencies
- Only 3 years and 24 plots; CF 12.47 means the optimum is qualitative, not calibrated.
- Abstract says marketed *Lactarius* "showed similar relationships" (incl. elevation); Eq. 11 has no elevation term.
- Table III title says Sept–Nov rain; text says Sept–Oct.
- bonet2012foreco cites this paper as giving 15–20 m²/ha for marketed *Lactarius*, inconsistent with Eq. 11.
- Basal area is collinear with site index, age and tree size (authors' caveat).

## Data availability
No statement.
