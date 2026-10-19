---
key: morera2022agrformet
title: "Historical and future spatially-explicit climate change impacts on mycorrhizal and saprotrophic macrofungal productivity in Mediterranean pine forests"
authors: "Morera A., Martínez de Aragón J., De Cáceres M., Bonet J.A., de-Miguel S."
year: 2022
venue: "Agricultural and Forest Meteorology 319:108918"
doi: "10.1016/j.agrformet.2022.108918"
type: article
in_corpus: true
read: full-text
evidence: PR-FT
scope: AGR
region: "Catalonia – 131 CTFC/UdL pine plots, 337–1992 m"
topics: [climate, validation]
match: ["S0168192322001113"]
access: "subscription"
---
# Climate impacts on mycorrhizal vs saprotrophic productivity (Morera et al. 2022)

**One-line takeaway.** Random forest on monthly climate explains ~40% of mycorrhizal productivity (RMSE 128 kg/ha/yr); precipitation carries ~70% of importance, Aug–Oct Tmax is negative; RCP8.5 declines concentrate in the Pyrenees.

## Design
- 131 plots of 10 × 10 m, 337–1992 m; weekly June–December, 1997–2019; >3000 plot-year annual records (§2.1).
- Responses: total, mycorrhizal, saprotrophic fungi. **No *Lactarius*-specific model.**
- Random forest (`ranger`), monthly precipitation and monthly Tmax; environmental-blocking 10-fold CV (§2.2–2.3).
- Hindcast 1976–2019; projections 2020–2100, EURO-CORDEX (4 GCM–RCM couples), RCP4.5/8.5, 1 km (`meteoland`).

## Key results
- Variance explained: total 42%, **mycorrhizal 40%**, saprotrophic 20%; environmental-CV RMSE total 133, **mycorrhizal 128**, saprotrophic 19 kg/ha/yr (§3.1).
- Relative importance: precipitation ≈70%, Tmax ≈30%; for total and mycorrhizal the top predictors are Aug–Oct precipitation and Aug–Oct Tmax.
- Precipitation response: smooth nonlinear for August and October; **step-shaped for September and November**. Tmax Aug–Oct negative; November precipitation slightly positive (§3.1, Fig. 2).
- Hindcast: no significant region-wide change; local declines average −1.47 kg/ha/yr (total).
- RCP8.5 (Table 1): mycorrhizal **−0.23 kg/ha/yr, significant**; total −0.23 not significant; saprotrophic +0.03 significant. RCP4.5: no significant change.
- RCP8.5 declines located in subalpine/montane *P. uncinata* and *P. sylvestris* (Pyrenees), −0.78 kg/ha/yr in affected pixels; none in supra/meso.
- Productivity decreases as a negative-exponential function of Aug and Oct Tmax → colder sites lose more per degree (Discussion).

## Relevance for the model
- Supports Aug–Oct cumulative rain and Tmax-anomaly features; step-shaped September response anticipates H14.
- Defines an aggregate-level environmental-CV error scale (128 kg/ha/yr mycorrhizal).

## Caveats and inconsistencies
- Aggregate guild only (AGR); not transferable to *Lactarius* coefficients.
- Corrigendum (322:109011) changes only the corresponding author's email.

## Data availability
Not public (legal and privacy constraints); available on request.
