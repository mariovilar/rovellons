# Climate drivers

**Verdict.** Late-summer rain (August–September, then October) is the dominant driver, acting with roughly a one-month lag at monthly resolution. Late-summer heat hurts; a mild autumn extends the season until frost. The *direction* of these effects is well replicated; their *predictive power* from climate alone is modest (\(R^2\) 0.12–0.40), and no published model works at weekly resolution.

## 1. Rain is the main signal

### Catalan studies

**[@bonet2012foreco](../literature/notes/bonet2012foreco.md)** — Poblet, *P. pinaster*; the only Catalan *Lactarius* model with thinning and rain together (§3) `[PR-FT, LAC]`.
- Fitted model: *Lactarius* = \(\exp(0.480 - 0.0932\cdot G_\text{rem} + 0.874\cdot\ln G_\text{rem} + 0.0282\cdot P_\text{Aug+Sep})\).
- Each extra 10 mm of August–September rain multiplies yield by **≈1.33** `[INF: e^0.282]`.
- 2008 had the most August–November rain (306 mm) but the lowest yield (3.7 kg/ha), because August–September rain was the lowest (67 mm). `[INF]` The early window matters more than the late one. Caveat: only 3 years, and 2008 had 15 unthinned plots.

**[@karavani2018agrformet](../literature/notes/karavani2018agrformet.md)** — Poblet, 28 plots of 100 m², 2008–2015, marketed group (§3.4) `[PR-FT, ≈LAC]`. Coefficients in supplement Table S3 `[PR-SUPP]`:

| Model | Fit | Terms (SE) |
|---|---|---|
| Occurrence, precipitation-based | AUC **0.96** | intercept −7.589; rainy days Sep **+0.466** (0.079); \(\log P_\text{Oct}\) **+1.144** (0.286); Tmin Nov **+0.369** (0.148) |
| Conditional yield, precipitation-based | RMSD **51.3 kg/ha/yr** | intercept −9.236; rainy days Aug+Sep **+0.127** (0.021); \(P_\text{Oct}\) **−0.045** (0.007); \(\sqrt{P_\text{Oct}}\) **+1.006** (0.137); \(\log T_\text{Nov}\) +2.823 (0.626) |
| Occurrence, soil-moisture-based | AUC 0.93 | \((\text{SM}_\text{Sep} + \text{SM}_\text{Oct})\) **+6.847** (1.217); Tmax Oct **−0.624** (0.151); Tmin Nov +0.784 (0.204) |
| Conditional yield, soil-moisture-based | RMSD 69.7 | \(\log \text{SM}_\text{Oct}\) +1.859; Tmax Oct −0.285; Tmax Nov **+4.839** (1.661) |

- The October-rain hump peaks at \(\sqrt{P^*} = 1.006/(2\cdot 0.045)\), i.e. **\(P_\text{Oct} \approx \mathbf{125}\) mm**; above that, predicted yield falls `[INF]`. Domain: Poblet 2008–2015.
- The +4.839 for November Tmax is disproportionate and sits next to a negative October Tmax: likely collinearity or overfitting with 8 years. Do not reuse as an effect size.
- Authors: in all models precipitation acts **with a one-month lag**, and the number of rainy days is often more significant than accumulated rain (§4.2).
- Total and edible groups show the same pattern (Tables S1–S2) `[PR-SUPP, AGR]`: September rain/rainy days (+), September–October Tmax (−), November–December Tmin (+).

**[@morera2024ecoinf](../literature/notes/morera2024ecoinf.md)** — 130 plots of 100 m², 1997–2022, weekly July–December, *L. deliciosus* modelled on its own (§3.1) `[PR-FT, LAC]`.
- Random forest on monthly precipitation and Tmax, August–November only.
- Partial dependence: productivity rises with precipitation in every month.
- **Prediction error:** RMSE **30.03 kg/ha/yr** under environmental cross-validation (mtry 3, min.node.size 63, 209 trees; supplement Table S3) — the highest of the five species, ~5.5× the predicted regional mean `[PR-SUPP, LAC]`. `[INF]` The response is zero-inflated and heavy-tailed (observed maximum 592 kg/ha/yr), so RMSE is driven by exceptional years. **This is the benchmark** — annual, per plot, not weekly.
- The paper does not say whether "*L. deliciosus*" includes *L. sanguifluus* or *L. vinosus*.

**[@morera2022agrformet](../literature/notes/morera2022agrformet.md)** — 131 plots, 1997–2019 (§3.1) `[PR-FT, AGR mycorrhizal]`.
- Relative importance ≈**70% precipitation, 30% temperature**.
- Explains **40%** of variance, RMSE **128 kg/ha/yr** (environmental CV).
- Rain response smooth in August and October, **stepped in September and November**.

**Alday et al. 2017, *Sci. Rep.*** (19 *P. sylvestris* plots; key `alday2017scirep`, [PMC5382911](https://pmc.ncbi.nlm.nih.gov/articles/PMC5382911)) `[PR-FT, AGR]`: August–October precipitation coefficient on mycorrhizal biomass 6.17 ± 2.88, about four times the temperature coefficient.

**[@martinezdearagon2007foreco](../literature/notes/martinezdearagon2007foreco.md)** — Solsonès, 23 plots of 400 m², 1997–2001, cross-sectional regressions on 5-year medians, \(n \approx 22\) (Tables 4–5) `[PR-FT]`:

| Species / group | Climate variable | \(R^2\) |
|---|---|---|
| *L. deliciosus* (LAC) | October rain, \(\exp(-4.861 + 0.0679\cdot P_\text{Oct})\) | 0.27 |
| *L. sanguifluus* (LAC) | September water surplus | 0.22 |
| Total production (AGR) | Sep–Oct \(P - \text{PET}\) + August soil Tmin | **0.66** |

The authors note that **both *Lactarius* species depend more on stand than on climate**.

### Soria studies: same direction, low predictive power

**[@taye2016funeco](../literature/notes/taye2016funeco.md)** — Almazán, *P. pinaster* on sands, 15 plots of 150 m², 1997–2013 (Table 3) `[PR-FT, LAC]`.
- Occurrence: \(\ln(P_\text{Aug--Oct})\) **+3.249** (SE 1.085); a 10% rain increase multiplies the odds by ≈1.36 `[INF]`. pH −0.888 (see [soils.md](soils.md)).
- Conditional yield: \(\ln(P_\text{Sep+Oct})\) +1.032; \(\ln(\text{age})\) −0.346; texture matters.
- **Temperature not significant** in any model. Occurrence AUC 81–90%.
- "OR 1.275 per 10 mm" and "onset near 100 mm" (cited in v1) come from the **thesis** ([MEDfOR thesis](https://www.medfor.eu/sites/default/files/editor/zelalem_mengiste_medfor_thesis_final.pdf), key `taye2014msc`) `[THESIS]`, not the published paper.

**[@martinezpena2012foreco](../literature/notes/martinezpena2012foreco.md)** — Pinar Grande, *P. sylvestris* on acid soils, 18 plots, 1995–2009 (§3.2) `[PR-FT, LAC]`.
- *Lactarius* = \(\exp(-3.309 + 0.008\cdot P_\text{Aug--Oct} + 0.106\cdot\sum T_\text{Sep--Nov} + 0.653\cdot\ln H_\text{dom} - 0.018\cdot G)\); **\(R^2\) 0.261**, RMSE 25.75 kg/ha/yr.
- In this continental site the authors judge autumn temperature more influential than rain: a minimum rain amount first, then favorable temperatures.

**Olano et al. 2020** (key `olano2020agrformet`, [*Agric. For. Meteorol.* 288–289:108015](https://uvadoc.uva.es/bitstream/handle/10324/73839/Primary-productivity-and-climate-control-mushroom-_2020_Agricultural-and-For.pdf?sequence=1)) `[PR-FT, LAC]`: best climate model for *L. deliciosus* **\(R^2_\text{adj}\) 0.122**.
**Martínez-Rodrigo et al. 2022** (key `martinezrodrigo2022remotesens`, [*Remote Sens.* 14:5025](https://www.mdpi.com/2072-4292/14/19/5025/html)) `[PR-FT, LAC]`: \(R^2 \approx 0.3\); yield takes off above **~150 mm** of September–November rain.

**Verdict.** Direction established and replicated. Functional form varies: exponential-linear in mm ([@bonet2012foreco](../literature/notes/bonet2012foreco.md), [@martinezpena2012foreco](../literature/notes/martinezpena2012foreco.md)), logarithmic ([@taye2016funeco](../literature/notes/taye2016funeco.md)), humped for October rain ([@karavani2018agrformet](../literature/notes/karavani2018agrformet.md)). The only published mm threshold (~150 mm) is from Soria.

### Morera 2024, Figs. S1–S2: spread importance and a September threshold

Both figures are images; read from screenshots, so values are approximate (±1 pp in S1; ± a few mm/kg in S2) `[PR-SUPP, visual reading]`.

**Fig. S1 — relative importance for *L. deliciosus*.**
- Rain: Aug ≈16%, Oct ≈14.5%, Nov ≈14%, Sep ≈11%. Tmax: Sep ≈12%, Nov ≈11%, Aug and Oct ≈10.5%.
- Rain ≈55%, temperature ≈44% in total. **No month dominates** (10–16%), unlike *B. edulis* (Aug rain ≈25%) or *T. portentosum* (Oct Tmax ≈25%).
- `[INF]` Supports a season-cumulative (Aug–Nov) rain feature rather than a single month.

**Fig. S2 — partial dependence by bioclimatic region.**
- **September rain:** sigmoid step from ≈4–6 to ≈13–15 units between ≈50 and 90 mm **in all four regions**, steepest at ≈60–80 mm; subalpine peaks near 75 mm. **The most consistent threshold in the reviewed literature.**
- November rain: flat to ≈150 mm, then rises sharply in montane (to ≈32) and supra-Mediterranean (to ≈21).
- August rain: shallow U, rising above ≈120 mm. October rain: weak increase in montane, supra- and meso-Mediterranean.
- August Tmax: strongly negative in montane between ≈20 and 24 °C (≈27 → ≈8); flat elsewhere. September Tmax: negative in montane, 16–20 °C.
- October Tmax: **positive in subalpine** (≈6 → ≈15 at 17 °C), **negative in the other three** (≈11–12 at 15–17 °C → ≈4–5 at 21–23 °C). November Tmax: positive in montane above ≈11 °C.
- **Inconsistency:** the y-axis reads "kg ha⁻¹ week⁻¹" but the model is annual; values (5–30) fit the annual scale — almost certainly a label error (see [phenology.md](phenology.md) for the cross-check).
- PDPs are marginal; the random forest extrapolates at range edges.

## 2. Temperature changes sign with month and place

**Late summer: heat hurts.**
- August–September Tmax reduces *L. deliciosus* productivity in every region ([@morera2024ecoinf](../literature/notes/morera2024ecoinf.md), §3.1) `[PR-FT, LAC]`.
- August–October Tmax negative for mycorrhizal fungi ([@morera2022agrformet](../literature/notes/morera2022agrformet.md)) `[PR-FT, AGR]`.
- October Tmax negative in Karavani's soil-moisture model `[PR-SUPP, ≈LAC]`.

**Autumn: sign depends on place.** For October–November, [@morera2024ecoinf](../literature/notes/morera2024ecoinf.md) finds Tmax **positive in subalpine and montane, negative in supra- and meso-Mediterranean** `[PR-FT, LAC]`. Consistent with:
- November temperature positive at Poblet ([@karavani2018agrformet](../literature/notes/karavani2018agrformet.md)).
- Sum of Sep–Nov temperatures positive at cold, continental Pinar Grande ([@martinezpena2012foreco](../literature/notes/martinezpena2012foreco.md)) `[PR-FT, LAC]`.
- Temperature not significant at Almazán ([@taye2016funeco](../literature/notes/taye2016funeco.md)) `[PR-FT, LAC]`.
- Sep–Oct Tmin \(r = 0.46\) with *L. deliciosus* yield in Soria (Olano 2020) `[PR-FT, LAC]`.

`[INF]` Autumn warmth helps where it is cold and hurts where it is warm → model a temperature × bioclimatic-region (or altitude) interaction.

**Market data.** Weekly Mercabarna data (2002–2007): same-week mean temperature **+0.605 (\(t = 3.07\))** on the change in log quantity arriving; rain not significant; no climate lags in the model ([@alfranca2015forests](../literature/notes/alfranca2015forests.md), Table 6) `[PR-FT, LAC, market data]`. 48% of supply comes from provinces outside the climate calculation, so this is not forest production.

**End of season.** Frost ends it (Martínez-Rodrigo 2024, key `martinezrodrigo2024sustain`, [*Sustainability* 16:5656](https://www.mdpi.com/2071-1050/16/13/5656)) `[PR-FT, LAC]`. [@martinezdearagon2007foreco](../literature/notes/martinezdearagon2007foreco.md) observes it qualitatively in Solsonès: fruiting starts after a soaking rain and continues until frosts.

No published threshold in °C exists. The only number found is a Castilian bulletin: days of 12–20 °C and nights above 5 °C ([Micocyl, 28 Oct 2024](https://micocyl.es/sites/default/files/editor/parte_mico_20241028.pdf)) `[INST]`.

## 3. Soil moisture: proximate driver, not the best predictor

- At Poblet, combined Sep+Oct soil moisture enters occurrence at \(\beta = +6.847\) (supplement Table S3; AUC 0.93). **But precipitation models predict better**: RMSD 51.3 vs 69.7 kg/ha/yr ([@karavani2018agrformet](../literature/notes/karavani2018agrformet.md), §3.4, §4.4) `[PR-FT, ≈LAC]`. Authors: moisture is the proximate driver, rain the better predictor.
- Caveat: Decagon probes ran only from April 2013; the rest of the series was reconstructed with the *medfate* model.
- For the mycorrhizal guild, \(P - \text{ETo}\) and rain give near-identical predictions over the observed period (\(r^2 = 0.96\)) ([@agreda2015gcb](../literature/notes/agreda2015gcb.md), §3) `[PR-FT, AGR]` — but diverge strongly when projected (see §6).

**Soil thresholds for *L. vinosus* mycelium.** [@castano2017soilbiol](../literature/notes/castano2017soilbiol.md) quantify extramatrical mycelium of *L. vinosus* by qPCR at Poblet, monthly June 2013–May 2014, probes at 10 cm `[PR-FT, LAC: L. vinosus]`.
- Mycelium peaks in March (261 kg/ha), minimum in November (44 kg/ha); rises September→October with the first autumn rains, collapses in November.
- **Mycelium declines when soil temperature exceeds 20 °C and volumetric water content drops below 0.10 m³/m³** (August VWC ≈8%).
- Limits: one annual cycle; no link to fruiting, hence no lag.
- `[INF]` Candidate binary or "stress degree-week" features for a weekly model, derivable from ERA5-Land soil temperature and moisture layers.
- **Our test (H12, 2026-11-09):** in Catalonia, summers with more days of unusually dry, warm ERA5-Land topsoil are not followed by a lower autumn share of rovellons, at equal autumn rain and temperature (+0.03 logit for 22 vs 0 days; interval −0.38 to +0.31). The literal 0.10 m³/m³ threshold does not transfer to ERA5-Land ([results](../modeling/hypothesis-tests.md#h12-data) `[DATA]`).

No *Lactarius* study using Sentinel-1/2, SMAP, SMOS or SPEI was found.

## 4. Prior-year productivity: evidence is split

**For:**
- Remote-sensing-only model for *L. deliciosus* in Soria: **\(R^2_\text{adj}\) 0.551**, using prior-year ESA CCI soil moisture and NDVI (Olano 2020) `[PR-FT, LAC]`.
- Soil mycelium of *L. deliciosus* (Poblet, Nov 2009) predicts same-year fruiting (**\(R^2\) 0.88**) and next-year fruiting (**\(R^2\) 0.73**), \(n = 22\) ([@liu2016foreco](../literature/notes/liu2016foreco.md), Table 1) `[PR-FT, LAC]`. Limits: one sampling date, gel-band quantification, few plots.

**Against:**
- No prior-year effect in first/second-order autocorrelation of mycorrhizal-yield residuals ([@agreda2015gcb](../literature/notes/agreda2015gcb.md), §3) `[PR-FT, AGR]`.
- Rain–production cross-correlation significant only at lag 0 ([@alday2017funeco](../literature/notes/alday2017funeco.md)) `[PR-FT, AGR]`.
- [@collado2018foreco](../literature/notes/collado2018foreco.md): total ECM fungi linked to **same-year** latewood (a proxy for September rain); no evidence that prior-year growth predicts *Lactarius* `[PR-FT, AGR]`.
- [@primicia2016agrformet](../literature/notes/primicia2016agrformet.md): 19 high-productivity CTFC plots in Solsonès and Prades; positive link with **same-year** latewood, especially dry *P. pinaster* at Prades (\(r\) = 0.75–0.82, \(n = 7\)); no one-year lag tested `[PR-FT, AGR]`.
- [@collado2020soilbiol](../literature/notes/collado2020soilbiol.md): **negative** correlation between mycelial biomass and yield at Poblet (−0.18 to −0.39 by guild and treatment) `[PR-FT, AGR]`. Mycelium as guild-level ergosterol; November yield only. `[INF]` Does not directly contradict Liu 2016 (species-specific qPCR), but suggests a guild-level "soil fungal biomass" proxy would likely carry the wrong sign.

**Verdict.** Plausible mechanism (mycelial reserves), contradictory evidence, more split than in v2. Positive signals come from species-specific measures or remote sensing; null/negative from guild-level data. Tested as H6 ([hypotheses](../modeling/hypotheses.md)): in Catalonia, previous-year April–October forest NDVI adds no skill to the cell-week model, under spatial or leave-season-out CV ([results](../modeling/hypothesis-tests.md#h6-data) `[DATA]`). That is a null at ≈ 5 km² and for the share of fungal records; plot-scale carry-over stays open.

## 5. Interannual variability is extreme

- 53.7% of *Lactarius* records in Soria are zeros ([@taye2016funeco](../literature/notes/taye2016funeco.md)).
- Almazán: no *L. deliciosus* fruit body in any plot in **2004, 2005, 2007 and 2011** ([@agreda2014mycorrhiza](../literature/notes/agreda2014mycorrhiza.md)) `[PR-FT, LAC]`.
- Coefficient of variation 141.7% (Olano 2020) `[PR-FT, LAC]`.
- In Catalonia, year explains **44%** of variance (Alday 2017 *Sci. Rep.*) `[PR-FT, AGR]`.

**Catalan record year: 2014.** 212.5 kg/ha total and **74.3 kg/ha marketed vs a mean of 23.1** (+222%); 1 Aug–30 Oct rain 322 mm, 51% above the mean ([@alday2017funeco](../literature/notes/alday2017funeco.md), Table 1) `[PR-FT, AGR]`. The other Spanish record year, 2006 (+271% total), **has no Catalan data**.

`[INF]` This structure argues for a two-part model (occurrence × conditional yield) with a random year effect — as used by [@demiguel2014foreco](../literature/notes/demiguel2014foreco.md), [@taye2016funeco](../literature/notes/taye2016funeco.md), [@karavani2018agrformet](../literature/notes/karavani2018agrformet.md) and Sánchez-González et al. 2019 (key `sanchezgonzalez2019forecosyst`, [*Forest Ecosystems* 6:52](https://link.springer.com/content/pdf/10.1186/s40663-019-0211-1.pdf)) `[PR-FT, AGR]`.

## 6. Climate-change projections disagree

| Source | Projection | Scope |
|---|---|---|
| [@karavani2018agrformet](../literature/notes/karavani2018agrformet.md) | **+23–93%** at Poblet; one GCM, two RCMs, future climate truncated to the 2008–2015 range | ≈LAC |
| [@morera2024ecoinf](../literature/notes/morera2024ecoinf.md) (Table 1) | RCP 4.5: no significant change. RCP 8.5: **−12% montane, −18% supra-Mediterranean**, subalpine core stable. Precipitation trends non-significant in all four GCM–RCM pairs (Table S4) → losses come from warming | LAC |
| [@morera2022agrformet](../literature/notes/morera2022agrformet.md) | RCP 8.5: −0.23 kg/ha/yr (significant), concentrated in Pyrenean *P. uncinata* and *P. sylvestris* | AGR mycorrhizal |
| [@agreda2015gcb](../literature/notes/agreda2015gcb.md) | 2051–2080: 53.5 kg/ha with the rain model vs **24.2** with the water-balance model (observed 1997–2011: 51.7) | AGR mycorrhizal, Soria |

`[INF]` The divergence comes from method (rain only vs evaporative demand), region and assumptions. The most recent and specific evidence ([@morera2024ecoinf](../literature/notes/morera2024ecoinf.md)) points to moderate losses at the dry low-elevation margin — a **contraction at the low, dry edge, not an upslope shift**, and not a collapse. The thesis discussion agrees ([@morera2024phd](../literature/notes/morera2024phd.md), p. 137).

Next: [phenology.md](phenology.md) · predictors derived from this page: [../modeling/predictors.md](../modeling/predictors.md).
