---
key: martinezrodrigo2024sustain
title: "Not extracted (machine-learning prediction of the mycological potential of Lactarius deliciosus in managed Mediterranean pine forests)"
authors: "Martínez-Rodrigo R., Águeda B., Ágreda T., Altelarrea J.M., Fernández-Toirán L.M., Rodríguez-Puerta F."
year: 2024
venue: "Sustainability 16:5656"
doi: "10.3390/su16135656"
type: article
in_corpus: false
read: full-text
evidence: PR-FT
scope: LAC
region: "Castilla y León – Soria, P. pinaster, 17 plots, 1997–2021"
topics: [climate, phenology, validation]
access: "unknown"
---
# ML for *L. deliciosus* potential in Soria (Martínez-Rodrigo et al. 2024)

**One-line takeaway.** ANN/RF presence–absence models for *L. deliciosus* (accuracy ≈0.72–0.75 in validation); December frosts stop production; zero-yield years are common.

## Design
- 17 *P. pinaster* plots, 1997–2021; monthly climate (Tmax, Tmean, Tmin, P, RH; 60 variables/yr) plus forest structure and Landsat indices.
- ANN and random forest for presence/absence and yield.

## Key results
- Presence/absence accuracy: ANN 0.84 train / 0.72 validation; RF 0.71 / 0.75.
- Results rank October precipitation first (ANN).
- Frost: low December temperatures stop *L. deliciosus* yield.
- No production in 2004, 2005, 2007 and 2017; highest in 2014.
- Previous-year summer GNDVI and winter NDVI among top predictors.

## Relevance for the model
- End-of-season frost trigger; zero-inflated structure; prior-year vegetation indices (H6).

## Caveats and inconsistencies
- Abstract names January precipitation and November humidity as top predictors; Results name October precipitation — internal inconsistency.
- Exact title not captured in our notes; verify.

## Data availability
Data explicitly not shareable (agreement with Junta de Castilla y León).
