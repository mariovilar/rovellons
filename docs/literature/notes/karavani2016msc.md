---
key: karavani2016msc
title: "The role of soil moisture in predicting edible wild mushroom productivity"
authors: "Karavani A."
year: 2016
venue: "MSc thesis, MEDfOR Erasmus Mundus (University of Lleida)"
doi: ""
url: "https://medfor.eu/sites/default/files/editor/karavani_et_al_final.pdf"
type: thesis
in_corpus: false
read: full-text
evidence: THESIS
scope: "≈LAC"
region: "Catalonia – Poblet, P. pinaster, 28 plots × 100 m²"
topics: [climate, phenology]
access: "open (MEDfOR website; licence not stated)"
---
# Karavani MEDfOR thesis, precursor of Karavani et al. 2018 (Karavani 2016)

**One-line takeaway.** Two-stage monthly models for Poblet "marketed" mushrooms (79–80% *Lactarius*): precipitation acts with a one-month lead, soil moisture one month after precipitation; most coefficients match the published supplement of karavani2018agrformet. [THESIS, ≈LAC]

## Design
- Poblet *P. pinaster*, 28 plots × 100 m², weekly Sept–Dec 2008–2015.
- Two-stage mixed models (logistic occurrence, then log-yield; plot random effect; lme4), monthly resolution.
- Soil moisture from Decagon 5TM probes at 12–15 cm (logged from April 2013), reconstructed daily with the *medfate* water-balance model.

## Key results
- *Lactarius* spp. = **79%** of marketed fresh weight at Poblet (39% of edible, 34% of total). The published paper gives 80%.
- Marketed occurrence, climate model: AUC 0.96; rainy days Sept \(\beta\) 0.466 (SE 0.079); \(\log(\text{Oct precipitation})\) \(\beta\) 1.144 (SE 0.286); Nov Tmin \(\beta\) 0.369 (SE 0.148).
- Marketed occurrence, soil-moisture model: AUC 0.93; Sep+Oct soil moisture \(\beta\) 6.847 (SE 1.217); Oct Tmax \(\beta\) −0.624; Nov Tmin \(\beta\) 0.784.
- Marketed yield: climate model RMSD 51.3 kg/ha/yr (rainy days Aug+Sep \(\beta\) 0.127; hump-shaped Oct rain); soil-moisture model RMSD 69.7.
- Lags: precipitation significant one month before season start (August for marketed); soil moisture one month after precipitation.
- Another specification: Sep–Oct Tmax −0.225 and Nov–Dec Tmin +0.259.

## Relevance for the model
- Lag structure for H1 (rain lead) at monthly resolution; rainy-day counts as a feature (H2).

## Caveats and inconsistencies
- Multiple specifications with different coefficients for similar variables; cite the published supplement (karavani2018agrformet, Table S3) where values exist.
- Monthly data cannot distinguish a 15- from a 30-day lag.
- Title: the MEDfOR thesis record (medfor.eu/master/role-soil-moisture-predicting-edible-wild-mushroom-productivity, 3rd edition 2014/2016, advisors M. De Cáceres and S. de Miguel) gives the title above and links this same PDF as the thesis, so the linked document is the thesis. The PDF's own title page (dated 21 July 2016) carries a different title: "Effect of climatic and micro-climatic conditions on the provisioning of fungal-based ecosystem services in Mediterranean pine stands". No UdL repository record of the thesis was found. [INF]

## Data availability
Not stated.
