---
key: morera2024ecoinf
title: "Analysis of climate change impacts on the biogeographical patterns of species-specific productivity of socioeconomically important edible fungi in Mediterranean forest ecosystems"
authors: "Morera A., LeBlanc H., Martínez de Aragón J., Bonet J.A., de-Miguel S."
year: 2024
venue: "Ecological Informatics 81:102557"
doi: "10.1016/j.ecoinf.2024.102557"
type: article
in_corpus: true
read: full-text
evidence: PR-FT
scope: LAC
region: "Catalonia – CTFC/UdL permanent plot network, pine forests (4 bioclimatic regions)"
topics: [climate, phenology, validation, data]
match: ["S1574954124000992-main"]
access: "open (CC BY-NC-ND)"
---
# Species-specific climate models for edible fungi (Morera et al. 2024)

**One-line takeaway.** The only Catalan model built specifically for *L. deliciosus*: a monthly-climate random forest with an environmental-CV RMSE of 30.03 kg/ha/yr (the benchmark to beat), showing a montane productivity core and RCP8.5 losses at the low/dry margin.

## Design
- 130 permanent plots of 10 × 10 m (100 m²) across subalpine, montane, supra- and mesomediterranean pine forests (§2.1).
- Weekly collection July–December, 1997–2022; fresh biomass aggregated to annual kg/ha/yr (§2.1).
- Five species modelled separately: *L. deliciosus*, *B. edulis*, *H. repandum*, *T. portentosum*, *M. procera*. The paper does not state whether "*L. deliciosus*" includes *L. sanguifluus*/*L. vinosus*; most likely the taxon as identified (s.s.) — unconfirmed.
- Model: one random forest per species (`ranger`); predictors = monthly precipitation and monthly mean Tmax, August–November only. No stand, site or soil predictors (§2.2).
- Weather: daily SMC (Meteocat) + AEMET station data, interpolated and altitude-corrected with `meteoland`, aggregated monthly (§2.2).
- Validation: environmental 10-fold CV; hyperparameters by Bayesian optimisation (`mlr3mbo`) minimising RMSE (§2.2).
- Projections 2023–2100 under RCP4.5/8.5 with 4 GCM–RCM couples (Table S4) over current CORINE pine forest (incl. *P. uncinata*).

## Key results
- Benchmark error: RMSE **30.03 kg/ha/yr** for *L. deliciosus* (Table S3; see [morera2024ecoinf-supp1](morera2024ecoinf-supp1.md)) — the largest of the five species.
- Partial dependence (§3.1): productivity rises with precipitation in every month; Tmax in August and September negative; for Oct–Nov the Tmax sign is region-dependent (positive subalpine/montane, negative supra/meso).
- Current productivity (§3.2, Figs 3–4): predicted maxima ">30 kg/ha/yr" in subalpine and montane regions; regional mean **5.5 kg/ha/yr**, the highest of the five species.
- Observed means (Table S1): montane 9.72, meso 6.23, supra 3.56, **subalpine 0.40** kg/ha/yr — the subalpine "maximum" is a model prediction not supported by the observed sample (18 subalpine plots, per [morera2024phd](morera2024phd.md)).
- Phenology (Fig. 2, visual reading, sqrt axis): peak mid-September in montane (≈1.2 kg/ha/week, second pulse mid-October); late Oct–early Nov in supra/meso; season ends ≈1 Nov (subalpine) to early January (meso). Peak shifts ≈6–7 weeks from montane to meso [INF].
- Projections (Table 1): RCP4.5 no significant change in any region; RCP8.5 montane −0.06 (−12%), supramediterranean −0.04 (−18%), subalpine and meso NA (n.s.).
- Discussion: losses concentrate at lower elevations where the species is "presumably approaching its ecological limit"; core areas largely unaffected.

## Relevance for the model
- Defines the benchmark (annual, plot-level, environmental CV) — comparable only under the same scale and CV scheme (see docs/modeling/validation.md).
- Fig. 2 gives a regional phenology prior → week-of-year × bioclimatic-region interaction (H5).
- Fig. S2 September-rain step (≈60–80 mm) → H14.
- Supports a PET/Tmax-aware moisture term: projected losses are warming-driven (Table S4 precipitation trends n.s.).

## Caveats and inconsistencies
- §3.3 text says *L. deliciosus* decreases under RCP4.5 too; Table 1 shows NA for every region under RCP4.5.
- Table 1 caption periods "2023–2061 and 2061 and 2100" vs text "2023–2060 vs 2061–2100".
- Unit of Table 1 trend values (−0.06, −0.04) not stated.
- Fig. S2 y-axis labelled "kg ha⁻¹ week⁻¹" although models are annual — almost certainly a label error (values consistent with Table S1 annual means).
- mtry search range 1–6 while 8 predictors are described (Table S3) — unexplained.
- Abstract/conclusions ("loss of a high percentage") are stronger than Table 1.

## Data availability
"Not publicly available due to legal and privacy constraints" (multi-institution ownership, private forest land); available on request from the corresponding authors.
