---
key: morera2021forecosyst
title: "Performance of statistical and machine learning-based methods for predicting biogeographical patterns of fungal productivity in forest ecosystems"
authors: "Morera A., Martínez de Aragón J., Bonet J.A., Liang J., de-Miguel S."
year: 2021
venue: "Forest Ecosystems 8:21"
doi: "10.1186/s40663-021-00297-w"
type: article
in_corpus: false
read: full-text
evidence: PR-FT
scope: AGR
region: "Catalonia – 98 CTFC/UdL plots, 1997–2019"
topics: [validation, climate, data]
access: "unknown"
---
# Statistical vs ML methods for fungal productivity (Morera et al. 2021)

**One-line takeaway.** Tree ensembles beat GLMM/GWR/ANN, and the CV scheme changes estimated error by almost 2×; read via the open-access article and Chapter I of [morera2024phd](morera2024phd.md).

## Design
- 98 permanent plots, weekly August–December, 1997–2019; annual total productivity.
- Models: random forest, XGBoost, SVM, ANN (5 or 15 predictors), GLMM, GWR; k-fold, spatial and environmental CV.

## Key results
- Table 2 (thesis p. 51), MSE for total productivity — random forest 15 predictors: k-fold 12,148; spatial 18,356; environmental 19,875 (RMSE ≈110 / ≈135 / ≈141 kg/ha/yr [INF]).
- Decision-tree models cut MSE by up to 10% vs XGB, ≈40% vs ANN and GLMM, ≈20% vs GWR (k-fold); similar trends with environmental/spatial CV.
- 15-predictor models extrapolate over a larger area (low/medium similarity +58% / +50%) and over-predict along the coast (§3.3).

## Relevance for the model
- Validation protocol: use environmental/spatial block CV; add an area-of-applicability mask; keep the predictor set parsimonious.

## Caveats and inconsistencies
- Aggregate (total) productivity, not *Lactarius*.
- Not in the local corpus: numbers taken from the thesis chapter (same paper); fetch the OA PDF to verify.

## Data availability
Not public ("legal constraints … owned by different institutions"); available on reasonable request.
