---
key: bonet2012foreco
title: "Immediate effect of thinning on the yield of Lactarius group deliciosus in Pinus pinaster forests in Northeastern Spain"
authors: "Bonet J.A., de-Miguel S., Martínez de Aragón J., Pukkala T., Palahí M."
year: 2012
venue: "Forest Ecology and Management 265:211–217"
doi: "10.1016/j.foreco.2011.10.039"
type: article
in_corpus: true
read: full-text
evidence: PR-FT
scope: LAC
region: "Catalonia – Poblet (Tarragona), P. pinaster plantation, siliceous sandy-loam soils"
topics: [thinning, stand, climate]
match: ["S0378112711006621"]
access: "subscription"
---
# Thinning effect on Lactarius group deliciosus (Bonet 2012)

**One-line takeaway.** In a ~50-year-old Poblet *P. pinaster* stand, thinning multiplied Lactarius group yield ~5× in year 1 and ~2× in year 2, and August+September rain was the other significant driver. [PR-FT, LAC]

## Design
- Natural Park of Poblet, 594–1013 m, slope 3–23%; siliceous soils, sandy-loam texture (§2.1).
- 100 m² (10×10 m) fenced plots. 15 unthinned plots in 2008; 15 more in 2009 inside 1600 m² thinning plots; thinning in Jul–Aug 2009 in 13 of them. 2009–2010: **30 plots = 17 unthinned + 13 thinned** (§2.2).
- Basal area removed 0–77% (abstract) = 0–44.9 m²/ha (Table 1, mean 23.7). Pre-thinning \(G\) 20.9–81.7 m²/ha.
- Weekly sampling Sept–Dec, all sporocarps with cap >1 cm, 2008–2010 (3 seasons).
- Group = *L. deliciosus*, *L. sanguifluus*, *L. vinosus*; 63.5% of total ECM yield at the site.
- Weather from a station near Prades. Aug+Sep rain: 67.2 mm (2008), 116.3 (2009), 134.6 (2010).
- Model: non-linear least squares on yield (75 observations).

## Key results
- Thinned − unthinned mean difference: **90.6 kg/ha (2009), 53.6 kg/ha (2010)**; ANOVA \(F = 6.97\), \(p = 0.0106\) (§3).
- Table 1 group mean yield: 3.7 kg/ha (2008), 58.8 (2009), 105.9 (2010).
- Model (all terms \(p < 0.05\); RSE 87.65):
  \(\text{Lactarius} = \exp(0.48026 - 0.09318\cdot G_\text{removed} + 0.87365\cdot\ln(G_\text{removed}) + 0.02819\cdot P_\text{Aug+Sep})\)
  - Optimum removal ≈ 0.87365/0.09318 = **9.4 m²/ha** [INF]; the paper says "about 10 m²/ha".
  - Above ~35 m²/ha removed, the model predicts less than unthinned (paper text).
  - Each +10 mm of Aug+Sep rain multiplies yield by \(e^{0.2819}\) ≈ **1.33** [INF].
- Pre- or post-thinning basal area was not significant once removed basal area was included.
- 2008 had the highest Aug–Nov rain (306 mm) but the lowest yield [INF: early window matters more; 3 years only, confounded with the thinning period].

## Relevance for the model
- Thinning as a transient covariate (1–2 years); see H-stand predictors and `docs/research/site-stand.md`.
- Aug+Sep rain as a yield driver supports the late-summer rain window (H1–H3).

## Caveats and inconsistencies
- `ln(G_removed)` is undefined for the 17 unthinned plots; the paper does not say how this was handled. Do not reuse the equation without the data.
- Only 3 seasons; site dominated by *L. vinosus* (see castano2017soilbiol), so "group" results are not *L. deliciosus* s.s.
- Follow-up papers report different plot counts and thinning ranges for the same experiment (see collado2018foreco, collado2021ecolind, liu2016foreco, castano2018foreco, collado2020soilbiol).

## Data availability
No statement.
