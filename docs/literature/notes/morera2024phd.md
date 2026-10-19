---
key: morera2024phd
title: "Climate change impacts on the biogeographical patterns of Mediterranean macrofungi"
authors: "Morera Marra A."
year: 2024
venue: "Doctoral thesis, University of Lleida (supervisor S. de-Miguel; tutor J.A. Bonet). hdl:10803/691268"
doi: ""
type: thesis
in_corpus: true
read: full-text
evidence: THESIS
scope: mixed
region: "Catalonia – CTFC/UdL permanent plot network"
topics: [climate, validation, phenology, data]
match: ["Tamm1de1"]
access: "open (CC BY 4.0; included articles keep original terms)"
---
# Morera PhD thesis (2024)

**One-line takeaway.** Bundles Morera 2021, 2022 and 2024 (Chapters I–III) plus an unpublished diversity chapter; adds the plot-network description, per-region plot counts, validation lessons and an explicit call for weekly-scale analysis.

## Design
- Thesis licence CC BY 4.0 (included publications keep their own terms). Ch I = [morera2021forecosyst](morera2021forecosyst.md); Ch II = [morera2022agrformet](morera2022agrformet.md); Ch III = [morera2024ecoinf](morera2024ecoinf.md); Ch IV = alpha/beta diversity (unpublished at submission; Morera, Peay, Martínez de Aragón, Bonet, de-Miguel).
- Network (p. 33): "over 100 permanent sampling plots" since 1997, 10 × 10 m, weekly July–December, 337–1992 m; forest types *P. halepensis*, *P. sylvestris*, *P. pinaster*, *P. nigra*, *P. uncinata* and two mixtures. Plot allocation random and proportional to pine-ecosystem area (Ch I p. 42).
- Plot counts differ by chapter: 98 (Ch I, 1997–2019, Aug–Dec), 131 (Ch II, Jun–Dec), 130 (Ch III, Jul–Dec, 1997–2022), 100 (Ch IV). The CORA dataset readme gives 132 (incl. holm oak).
- Weather: daily SMC + AEMET interpolated and altitude-corrected to 1 km with `meteoland` (p. 33–34).

## Key results
- **Plots per bioclimatic region** (Ch II Table S1, p. 105): subalpine 18, montane 47, supra-Mediterranean 27, meso-Mediterranean 39 (= 131).
- **Validation lesson** (Ch I Table 2, p. 51): random forest, 15 predictors, total productivity MSE — k-fold 12,148, spatial CV 18,356, environmental CV 19,875 → RMSE ≈110 / ≈135 / ≈141 kg/ha/yr [INF: √MSE]. More predictors enlarge the low/medium climate-similarity area by 58% / 50% (§3.3, p. 52) → more extrapolation.
- Weekly data exist: Ch II aggregated to months "to reduce … the number of potential model predictors compared to working on a daily or weekly scale" (p. 82).
- Future research (p. 217): analyse patterns "at different temporal scales (e.g., monthly or weekly)", because weekly productivity drives pickers' movements and market prices.
- Ch III discussion (p. 137): *L. deliciosus* fruits over a wide bioclimatic range; losses expected at lower altitudes "presumably approaching its ecological limit".
- General discussion (p. 212): warming, not precipitation, drives long-term productivity change.

## Relevance for the model
- Justifies the weekly model as an explicitly open research line; supports the data request.
- Validation protocol (docs/adr validation): environmental/spatial block CV and an area-of-applicability mask.
- Subalpine *L. deliciosus* mean (0.40 kg/ha/yr) rests on 18 plots.

## Caveats and inconsistencies
- Plot counts and sampling months vary across chapters (98/100/130/131; Aug–Dec, Jun–Dec, Jul–Dec); Ch IV says "July and December" [sic].
- Database size: 996 species (p. 33) vs 836 taxa in the CORA dataset (different filtering).
- Ch III text-vs-Table-1 RCP4.5 inconsistency carried over from the paper.

## Data availability
Each chapter: available on request from the corresponding authors; not public "as they are owned by different institutions and affect private forest ownerships". Corresponding: A. Morera (albert.morera@udl.cat / morera.marra@gmail.com); co-corresponding Ch III–IV: S. de-Miguel.
