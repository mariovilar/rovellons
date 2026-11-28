# Candidate predictors

Candidate features for the weekly model, ordered roughly by strength of evidence. Every row cites the sources it rests on, using the [evidence labels](../research/evidence-levels.md) and scope tags (`LAC` = *Lactarius* sect. *Deliciosi*, `≈LAC` = the "marketed" group at Poblet, ~80% *Lactarius* by weight, `AGR` = aggregate mushroom groups).

Per-paper details, with table and page references, are in [`docs/literature/notes/`](../literature/index.md).

!!! note "How to read this table"
    The **sign** column is the direction reported in the literature, not a constraint we impose. Rows tagged `[INF]` are our own derivations from published coefficients. "Visual reading" means the value was read from a published figure (±1 week / ±10 mm).

## Weather and climate

| Predictor | Suggested form | Sign | Evidence | Scope |
|---|---|---|---|---|
| August–September (and October) precipitation | Rolling sums with 2–6 week lags | + | ×1.33 yield per +10 mm Aug+Sep at Poblet [@bonet2012foreco]; \(\ln P_\text{Aug--Oct}\) in occurrence [@taye2016funeco]; [@martinezpena2012foreco]; [@morera2024ecoinf]; [@karavani2018agrformet]; [@alday2017funeco] `[PR-FT]` | LAC, ≈LAC, AGR |
| **September precipitation with a threshold** | Step or sigmoid; step between ≈60 and ≈80 mm | + (jump) | Partial dependence for *L. deliciosus*, same shape in all four bioclimatic regions [@morera2024ecoinf] `[PR-SUPP]` (visual reading, Fig. S2) | LAC |
| Accumulated August–November precipitation | Season sum | + | Importance spread across all four months (≈10–16% each), no dominant month [@morera2024ecoinf] `[PR-SUPP]` (visual reading, Fig. S1) | LAC |
| High November precipitation | Threshold at ≈150 mm | + in montane and supra-Mediterranean | [@morera2024ecoinf] `[PR-SUPP]` (visual reading, Fig. S2) | LAC |
| Rainy days | Counts in rolling windows | + | Rain-day counts often outperform accumulated rain [@karavani2018agrformet] `[PR-FT]` | ≈LAC |
| October precipitation | Hump: \(-0.045\cdot P + 1.006\cdot\sqrt{P}\) | ∩, optimum ≈125 mm `[INF]` | Yield model coefficients, Table S3 [@karavani2018agrformet] `[PR-SUPP]`; cross-sectional association [@martinezdearagon2007foreco] `[PR-FT]` | ≈LAC, LAC |
| Soil moisture or \(P - \text{PET}\) | ERA5-Land layers or a site water balance | + | Occurrence coefficient +6.847 for Sep+Oct soil moisture (Table S3), but soil-moisture models predict **worse** than precipitation models (RMSD 69.7 vs 51.3 kg/ha/yr) [@karavani2018agrformet] `[PR-FT]`/`[PR-SUPP]`; \(R^2\) 0.66 for total production [@martinezdearagon2007foreco]; [@agreda2015gcb] `[PR-FT]` | ≈LAC, AGR |
| Soil heat and drought stress | Weeks with soil \(T > 20\) °C and \(\text{VWC} < 0.10\) m³/m³ (ERA5-Land 0–7 cm) | − (on mycelium) | Thresholds for *L. vinosus* extraradical mycelium, one year only [@castano2017soilbiol] `[PR-FT]`. Link to fruiting not tested. Catalonia (H12): June–August days with ERA5-Land soil drier than the point's summer 10th percentile and above 20 °C; 22 vs 0 days changes the autumn share by +0.03 logit (−0.38, +0.31), inconclusive ([results](hypothesis-tests.md#h12-data)) `[DATA]` | LAC (*L. vinosus*) |
| August–September Tmax | Anomaly | − | [@morera2024ecoinf]; [@morera2022agrformet]; [@karavani2018agrformet] `[PR-FT]` | LAC, AGR |
| October–November temperature × region | Interaction with bioclimatic region or altitude | + where cold, − where warm | Region-dependent sign of Oct Tmax [@morera2024ecoinf]; + [@martinezpena2012foreco]; Nov Tmin + [@karavani2018agrformet]; not significant [@taye2016funeco] `[PR-FT]` | LAC |
| Frost | Count or end-of-season threshold | Cut-off | Martínez-Rodrigo et al. 2024 (*Sustainability*) `[PR-FT]`; qualitative in [@martinezdearagon2007foreco] | LAC |
| Dry wind episode | Vapour pressure deficit and wind | − (short term) | Observation only [@martinezdearagon2007foreco] `[PR-FT]`. Catalonia: a 7-day dry-wind index (max VPD × wind, ERA5-Land) lowers the next week's share by −0.48 logit, 90th vs 10th percentile (−1.14, −0.01); H11a supported at the threshold, no spatial-CV skill ([results](hypothesis-tests.md#h11-data)) `[DATA]` | — |
| Previous-year NDVI and soil moisture | Annual covariate | +? (disputed) | For: Olano et al. 2020; mycelium predicts next-year fruiting \(R^2\) 0.73 [@liu2016foreco]. Against: no inter-year residual effect [@agreda2015gcb], [@alday2017funeco]; same-year links only [@collado2018foreco], [@primicia2016agrformet]; guild-level mycelium negatively correlated with yield [@collado2020soilbiol] `[PR-FT]` Catalonia: previous-year April–October forest NDVI adds no skill to M1 (H6 not supported, [results](hypothesis-tests.md#h6-data)) `[DATA]` | LAC / AGR |

## Site, stand and soil

| Predictor | Suggested form | Sign | Evidence | Scope |
|---|---|---|---|---|
| Bioclimatic region or dominant pine | Categorical | Observed *L. deliciosus* means: montane 9.72 > meso 6.23 > supra 3.56 > subalpine 0.40 kg/ha/yr (subalpine rests on 18 plots) [@morera2024ecoinf] (Table S1), [@morera2024phd]; Scots pine and maritime pine > Aleppo pine for the marketed group [@demiguel2014foreco]; natural > plantation [@bonet2010cjfr] | `[PR-FT]`/`[PR-SUPP]` | LAC, AGR |
| **Basal area** | \(\ln G - G\), with a **low** optimum for *Lactarius* | ∩ (optimum ≈10 m²/ha) or − | ≈9.6 m²/ha [@bonet2008annforsci] `[INF]` from Eq. 11; linear negative [@martinezpena2012foreco]; ≈16–22 m²/ha for the marketed group [@demiguel2014foreco] `[INF]`; ≈15.5 m²/ha marketed [@bonet2010cjfr] `[INF]`. Catalonia, cell scale: H7 inconclusive; the share's change from the 10th to the 90th percentile of cell basal area is +0.08 logit (−0.72, +1.14), and the term worsens M1's spatial CV ([results](hypothesis-tests.md#h7-data)) `[DATA]` | LAC, AGR |
| Recent thinning | Indicator for 1–2 years, by intensity | + (light/moderate), transient | ×5 year 1, ×2 year 2 [@bonet2012foreco]; effect gone by year 3 [@collado2021ecolind]; no year-2 effect for *L. deliciosus* s.s. [@liu2016foreco] `[PR-FT]` | LAC |
| Stand age or dominant height | Age class; \(H_\text{dom}\) optimum 13–14 m | − or ∩ (mixed) | Peak at 11–20 yr [@agreda2014mycorrhiza]; \(\ln(\text{age})\) − [@taye2016funeco]; \(H_\text{dom}\) ∩ [@martinezpena2012foreco]; null [@bonet2004foreco] `[PR-FT]` | LAC |
| LAI or canopy cover | Continuous (LiDAR) | + for *L. sanguifluus* | \(R^2\) 0.53 together with age, cross-sectional [@martinezdearagon2007foreco] `[PR-FT]` | LAC (species) |
| Aspect × slope | \(\cos(\text{aspect})\) and \(\text{slope}^{1.5}\) | + north-facing, − steep | [@bonet2008annforsci] (LAC); [@demiguel2014foreco] (AGR); null [@bonet2004foreco] `[PR-FT]`. Our records, cell-mean \(\cos(\text{aspect})\): the north-facing advantage fades from September to November (season ≈2 weeks earlier), no clear seasonal average, fragile ([H8](hypothesis-tests.md#h8-data)) `[DATA]` | LAC, AGR |
| Altitude | Only if climate is **not** in the model | Proxy | Absent from the *Lactarius* model of [@bonet2008annforsci]; positive cross-sectionally [@martinezdearagon2007foreco] and as \(\ln(\text{altitude})\) for the marketed group [@bonet2010cjfr] `[PR-FT]` | — |
| Soil texture and water holding capacity | Fine fraction (SoilGrids) | + finer | Loamy sand ×2.6 vs sand [@taye2016funeco]; silt/clay +, sand − [@martinezpena2012foreco] `[PR-FT]` | LAC |
| pH and lithology | Lithology mask; pH only as a flag for clearly acid soils (< 5) | Weak within 5–8. Acid < 5: probably − for the calcicolous species, + only for *L. quieticolor* | Habitat descriptions [@nuytinck2005mycotaxon] `[PR-FT]` (monograph, qualitative); *L. quieticolor* on acid, often sandy, sometimes wet soils (p. 83) [@nuytinck2005phd] `[THESIS]`; pH − within 5.1–7.0 on sands, possibly mixing in *L. quieticolor* [@taye2016funeco] `[PR-FT]`. Catalonia, cell scale: SoilGrids has no forest soil below pH 5.5; siliceous vs carbonate rock gives +0.22 logit (−0.87, +1.19), H9 inconclusive, and the terms worsen M1's spatial CV ([results](hypothesis-tests.md#h9-data)) `[DATA]` | LAC |
| Recent fire or regeneration cut | Indicator: 0–4 yr after fire, 0–10 yr after cut | ≈0 | [@gassibe2014jforres] (AGR); [@agreda2014mycorrhiza] (LAC) `[PR-FT]` | — |

## Structure

| Predictor | Suggested form | Sign | Evidence | Scope |
|---|---|---|---|---|
| Year and plot (cell) random effects | Hierarchical | — | Year explains 44% of variance (Alday et al. 2017, *Sci. Rep.*); 25% of conditional yield [@taye2016funeco] `[PR-FT]` | AGR, LAC |
| Week-of-year × bioclimatic region | Region-specific phenology prior | — | Peak shifts ≈6–7 weeks from montane (mid-Sept) to meso-Mediterranean (late Oct / early Nov) [@morera2024ecoinf] `[PR-FT]` (visual reading, Fig. 2) | LAC |
| Moon phase | Null contrast | ? | `[INST]` / `[ANEC]` only. Catalonia: full vs new moon +0.25 logit (−0.11, +0.62), H11b inconclusive ([results](hypothesis-tests.md#h11-data)) `[DATA]` | — |

## Design consequences `[INF]`

1. **Two-part model** (occurrence × conditional yield) with a year random effect, as in essentially all of the literature.
2. **Rain and rain days as main drivers**, temperature in interaction with region. Soil moisture / \(P - \text{PET}\) as a sensitivity variable (it matters for projections, see [@agreda2015gcb]) rather than the primary predictor.
3. **LiDAR basal area with an \(\ln G - G\) form**, expecting a low optimum for *Lactarius*.
4. Phenology must be **region-specific**: no single season window for all of Catalonia.
