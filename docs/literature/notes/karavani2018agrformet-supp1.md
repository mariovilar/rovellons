---
key: karavani2018agrformet-supp1
title: "Supplementary Material to: Effect of climatic and soil moisture conditions on mushroom productivity and related ecosystem services in Mediterranean pine stands facing climate change"
authors: "Karavani A., De Cáceres M., Martínez de Aragón J., Bonet J.A., de-Miguel S."
year: 2018
venue: "Agricultural and Forest Meteorology 248:432–440 (mmc1)"
doi: "10.1016/j.agrformet.2017.10.024"
type: supplement
in_corpus: true
read: supplement
evidence: PR-SUPP
scope: ≈LAC
region: "Catalonia – Poblet, P. pinaster"
topics: [climate, soil]
match: ["S0168192317303441-mmc1"]
access: "subscription"
---
# Supplement of Karavani et al. 2018 (model coefficients)

**One-line takeaway.** The published coefficients (Table S3, marketed ≈ 80% *Lactarius*); they match the MSc thesis values that earlier report versions wrongly treated as thesis-only.

## Design
- Tables S1 (total), S2 (edible), S3 (marketed). Eq. 1 = occurrence (logistic); Eq. 3 = conditional yield. Months 8–11 = Aug–Nov. Parent: [karavani2018agrformet](karavani2018agrformet.md).

## Key results (Table S3, marketed; estimate (SE))
- Precipitation-based occurrence: intercept −7.589 (1.591); raindays Sep **+0.466** (0.079); \(\log(P_\text{Oct})\) **+1.144** (0.286); Tmin Nov **+0.369** (0.148, \(p = 0.013\)).
- Precipitation-based yield: intercept −9.236 (1.634); raindays Aug + raindays Sep **+0.127** (0.021); \(P_\text{Oct}\) **−0.045** (0.007); \(\sqrt{P_\text{Oct}}\) **+1.006** (0.137); \(\log(T_\text{Nov})\) **+2.823** (0.626).
- Soil-moisture occurrence: intercept 1.909 (2.258, \(p = 0.398\)); \(\text{SM}_\text{Sep} + \text{SM}_\text{Oct}\) **+6.847** (1.217); Tmax Oct **−0.624** (0.151); Tmin Nov **+0.784** (0.204).
- Soil-moisture yield: intercept −3.099 (2.491); \(\log(\text{SM}_\text{Oct})\) **+1.859** (0.446); Tmax Oct −0.285 (0.127); Tmax Nov **+4.839** (1.661).
- October-rain optimum in the yield model: \(\sqrt{P^*} = 1.006 / (2\cdot 0.045)\) → **\(P_\text{Oct} \approx \mathbf{125}\) mm** [INF]; domain Poblet 2008–2015.
- Tables S1–S2 (AGR) show the same pattern: September rain/raindays (+), Sep–Oct Tmax (−), Nov–Dec Tmin (+).

## Relevance for the model
- Priors for signs and nonlinear form of October rain; rainy-day counts as features (H2).

## Caveats and inconsistencies
- Tmax Nov +4.839 is disproportionate and paired with negative Oct Tmax → likely collinearity/overfit with 8 years; do not reuse as an effect size.
- The 0.369 Tmin Nov coefficient belongs to the precipitation model; the soil-moisture model's is 0.784.
- Soil-moisture coefficients are on a proportion-of-field-capacity scale; not comparable in magnitude with precipitation coefficients.
- Fig. S1 (soil-moisture model calibration) is an image, not extracted.

## Data availability
Supplement is public with the article; data not published.
