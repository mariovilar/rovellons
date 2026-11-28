---
key: karavani2018agrformet
title: "Effect of climatic and soil moisture conditions on mushroom productivity and related ecosystem services in Mediterranean pine stands facing climate change"
authors: "Karavani A., De Cáceres M., Martínez de Aragón J., Bonet J.A., de-Miguel S."
year: 2018
venue: "Agricultural and Forest Meteorology 248:432–440"
doi: "10.1016/j.agrformet.2017.10.024"
type: article
in_corpus: true
read: full-text
evidence: PR-FT
scope: ≈LAC
region: "Catalonia – Poblet, 50-yr even-aged P. pinaster, siliceous sandy-loam soil"
topics: [climate, phenology, soil]
match: ["S0168192317303441-main"]
access: "subscription"
---
# Climate and soil moisture vs mushroom yield at Poblet (Karavani et al. 2018)

**One-line takeaway.** Closest published Catalan proxy for *Lactarius* (the "marketed" group is 80% *Lactarius* by fresh weight): precipitation acts with a one-month lag, rainy days beat rain totals, and precipitation-based models predict better than soil-moisture-based ones.

## Design
- Poblet Natural Park: MAT 11.8 °C, 665 mm/yr, summer drought mid-June–mid-September (§2.1).
- 28 plots of 100 m² in 50-year-old even-aged *P. pinaster*; 446–2657 trees/ha; basal area 20.9–81.7 m²/ha; 594–1013 m; slope 2–13%; siliceous sandy-loam soil.
- Weekly harvests early September–end December, 2008–2015 (15 plots) and 2009–2015 (13 plots); most yield in Oct–Nov.
- Marketed group: 7 species; **80% of fresh biomass is *Lactarius* group *deliciosus***, 13% *M. procera*; marketed = 43% of total yield. Table 1 marketed mean 37.09 kg/ha/yr (SD 72.63, max 452.24), occurrence probability 0.70.
- Soil moisture: Decagon 5TM at 12–15 cm from April 2013 only; earlier values reconstructed with the `medfate` water-balance model.
- Two-stage mixed models (logistic occurrence × lognormal conditional yield, Snowdon correction), plot random effect only; monthly predictors; precipitation-based and soil-moisture-based versions. Coefficients only in the supplement ([karavani2018agrformet-supp1](karavani2018agrformet-supp1.md)).

## Key results
- Marketed, precipitation-based occurrence: rainy days in September (+), October rainfall (+), November mean Tmin (+); **AUC 0.96** (§3.4).
- Marketed, precipitation-based yield: October rainfall hump-shaped (increase then decrease), November mean \(T\) (+); **RMSD 51.3 kg/ha/yr**.
- Marketed, soil-moisture-based: occurrence Sep+Oct soil moisture (+), Nov Tmin (+), Oct Tmax (−), AUC 0.93; yield RMSD 69.7.
- **Precipitation-based models out-predict soil-moisture models** in every group (total RMSD 83.2 vs 98.7; marketed 51.3 vs 69.7).
- One-month lag: "precipitation … exhibited a one-month time lag" (§4.2); soil moisture becomes significant one month after precipitation.
- Number of rainy days often a better predictor than cumulative rainfall (§4.2).
- Temperature switches sign: hot Sep–Oct harmful, warm Nov–Dec beneficial.
- Projection 2016–2100: median marketed productivity **+23–93%** vs current (Table 2).

## Relevance for the model
- Lag structure (H1), rain persistence (H2), October-rain optimum (≈125 mm, [INF] from supplement), sign-switching temperature terms.
- Argues for precipitation features as predictors and soil moisture as mechanistic support.

## Caveats and inconsistencies
- Single site, 8 years, plot random effect only (no year effect).
- Projection uses one GCM (CNRM-CM5) with two RCMs and truncates future weather to the 2008–2015 range.
- Negative March-precipitation and Nov–Dec soil-moisture effects dismissed by the authors as artefacts.

## Data availability
No statement in the main text.
