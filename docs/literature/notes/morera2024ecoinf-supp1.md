---
key: morera2024ecoinf-supp1
title: "Supplementary Material to: Analysis of climate change impacts on the biogeographical patterns of species-specific productivity of socioeconomically important edible fungi in Mediterranean forest ecosystems"
authors: "Morera A., LeBlanc H., Martínez de Aragón J., Bonet J.A., de-Miguel S."
year: 2024
venue: "Ecological Informatics 81:102557 (mmc1)"
doi: "10.1016/j.ecoinf.2024.102557"
type: supplement
in_corpus: true
read: supplement
evidence: PR-SUPP
scope: LAC
region: "Catalonia – CTFC/UdL pine plots"
topics: [climate, validation, phenology]
match: ["S1574954124000992-mmc1"]
access: "open (CC BY-NC-ND)"
---
# Supplement of Morera et al. 2024

**One-line takeaway.** Holds the *L. deliciosus* benchmark error (RMSE 30.03 kg/ha/yr), observed productivity by region, and the importance/PDP figures (images, read visually from screenshots).

## Design
- Tables S1–S4 (text) and Figs S1–S4 (images). Parent paper: [morera2024ecoinf](morera2024ecoinf.md).

## Key results
- **Table S3** (environmental CV, RMSE kg/ha/yr; mtry / min.node.size / num.trees): *L. deliciosus* **30.03** (3/63/209); *M. procera* 5.17; *B. edulis* 4.08; *T. portentosum* 12.07; *H. repandum* 8.10. RMSE ≈ 5.5× the predicted regional mean [INF].
- **Table S1** observed *L. deliciosus* fresh productivity (min/mean/max, kg/ha/yr): subalpine 0/**0.40**/21.72; montane 0/**9.72**/592.20; supramediterranean 0/3.56/182.79; mesomediterranean 0/6.23/499.15.
- **Table S2** training-sample climate (domain of validity): mean Aug Tmax subalpine 22.1, montane 25.9, supra 28.2, meso 29.9 °C; mean Aug precipitation 77 / 66 / 24 / 37 mm; Oct precipitation range 0–260 mm.
- **Table S4** Aug–Nov trends 2023–2100 (Theil–Sen): Tmax +0.02 °C/yr (RCP4.5) and +0.05–0.06 °C/yr (RCP8.5), all significant; precipitation −0.68 to +0.59 mm/yr, none significant.
- **Fig. S1** (visual reading, ±1 pp): importances flat, ≈10–16% each; Aug prec ≈16, Oct prec ≈14.5, Nov prec ≈14, Sep Tmax ≈12, Sep prec ≈11, Nov Tmax ≈11, Aug/Oct Tmax ≈10.5. Precipitation ≈55%, temperature ≈44%.
- **Fig. S2** (visual reading): September precipitation shows a sigmoid step from ≈4–6 to ≈13–15 between ≈50 and ≈90 mm (steepest ≈60–80 mm) in all regions; November precipitation rises sharply above ≈150–200 mm in montane/supra; Aug and Sep Tmax strongly negative in montane (Aug ≈27→8 between 20 and 24 °C); Oct Tmax positive in subalpine, negative elsewhere; Nov Tmax positive in montane above ≈11 °C.

## Relevance for the model
- Benchmark and its scale (annual, plot-level, environmental CV).
- September-rain threshold candidate (H14); region-dependent temperature effects → interactions with bioclimatic region.

## Caveats and inconsistencies
- Fig. S2 y-axis says "kg ha⁻¹ week⁻¹" but the models are annual; values match annual Table S1 → label error [INF].
- Figure values are visual readings of PDPs (marginal effects, RF extrapolation at range edges).
- Plot counts per region not given here (see [morera2024phd](morera2024phd.md): 18/47/27/39 in Ch. II).

## Data availability
Supplement is part of the open-access article; underlying data not public.
