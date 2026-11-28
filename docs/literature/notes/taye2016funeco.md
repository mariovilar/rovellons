---
key: taye2016funeco
title: "Meteorological conditions and site characteristics driving edible mushroom production in Pinus pinaster forests of Central Spain"
authors: "Taye Z.M., Martínez-Peña F., Bonet J.A., Martínez de Aragón J., de-Miguel S."
year: 2016
venue: "Fungal Ecology 23:30–41"
doi: "10.1016/j.funeco.2016.05.008"
type: article
in_corpus: true
read: full-text
evidence: PR-FT
scope: LAC
region: "Castilla y León – Pinares Llanos de Almazán (Soria), P. pinaster on sands, 1000–1200 m"
topics: [climate, soil, stand]
match: ["S1754504816300514"]
access: "subscription"
---
# Weather and site drivers in Soria P. pinaster (Taye 2016)

**One-line takeaway.** *Lactarius* group occurrence rises with \(\ln(\text{Aug--Oct rain})\) and with soil acidity **within pH 5.1–7.0 on sands**; conditional yield rises with \(\ln(\text{Sep--Oct rain})\) and finer texture and falls with stand age; temperature was not significant. [PR-FT, LAC]

## Design
- Almazán (Soria), 1000–1200 m; Arenosols/Regosols on sands.
- 15 fenced plots of 150 m² (5×30 m) across stand-age classes; weekly Sept–Dec (weeks 35–50), 1997–2013 (17 yr).
- Weather from one station (Lubia, 15–30 km away); monthly rain and temperature. Soil pH, texture and OM measured once per plot.
- *L.* group *deliciosus* = *L. deliciosus* + *L. sanguifluus* + *L. semisanguifluus* (76% of marketed fresh weight); 53.73% zero records.
- Hurdle GLMM: logistic occurrence + gamma (log link) conditional yield; year random intercept; bootstrap (2000).

## Key results
- Table 2: *Lactarius* mean 20.64 kg/ha/yr (SD 35.11, max 303.95); occurrence 0.46. pH mean 6.01 (SD 0.49), **range 5.09–6.96**; sand 76.8–93.8%; stand age 9–151 yr.
- Table 3, occurrence: intercept −10.543; **\(\ln(P_\text{Aug+Sep+Oct})\) +3.249** (SE 1.085; boot CI 1.500–6.075); **pH −0.888** (SE 0.337; CI −1.591 to −0.209).
  - +10% Aug–Oct rain → odds \(\times\, 1.10^{3.249} \approx 1.36\) [INF].
- Conditional yield: intercept −1.307; **\(\ln(P_\text{Sep+Oct})\) +1.032** (SE 0.479); **\(\ln(\text{Age})\) −0.346** (SE 0.101); loamy sand +0.588, sandy loam +0.960 vs sand (sandy loam ≈ ×2.6 [INF]).
- AUC occurrence 81–90% (bootstrap range). Year random effect = 25% of conditional-yield variance for *Lactarius*.
- Temperature not significant in any model.

## Relevance for the model
- Log-rain terms in the Aug–Oct window (H1–H3); texture/water-holding capacity as site feature; stand age negative.
- Soil pH: effect estimated only within acid–neutral sands — says nothing about calcareous soils (see docs/research/soils.md).

## Caveats and inconsistencies
- The "OR 1.275 per 10 mm", "~100 mm onset" and "pH \(\beta\) −0.8845" figures come from the MSc thesis (taye2014msc), **not** this paper.
- [INF] Under Nuytinck & Verbeken's taxonomy, acid-sand "*L. deliciosus*" in Iberia may include *L. quieticolor*; the group label hides this.
- One weather station 15–30 km away for all plots.

## Data availability
No statement.
