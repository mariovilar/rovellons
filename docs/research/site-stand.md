# Where: region, stand structure, disturbance and topography

**Verdict.** For *L. deliciosus* the best-supported region is the **montane bioclimatic belt**. Within a stand, *Lactarius* prefers **more open stands than the marketed group as a whole** (basal-area optimum ≈10 m²/ha vs ≈20). Moderate thinning boosts yield **for one or two years only**. North aspect is probable but contested; altitude works mainly as a climate proxy. A comarca ranking is **not published** — any ranking here is `[INF]`.

## 1. Region

### *L. deliciosus*: montane, not subalpine

The only *L. deliciosus*-specific map is [@morera2024ecoinf](../literature/notes/morera2024ecoinf.md) (§3.2, Figs. 3–4) `[PR-FT, LAC]`. Text and **predicted** map place the highest productivity in the subalpine and montane regions (>30 kg/ha/yr). Mean over the study area: **5.5 kg/ha/yr**, the highest of the five species modelled.

**Observed training data do not support the subalpine region** (supplement Table S1) `[PR-SUPP, LAC]`:

| Region | Observed mean (kg/ha/yr) | Observed max |
|---|---|---|
| Montane | **9.72** | 592.2 |
| Meso-Mediterranean | 6.23 | 499.2 |
| Supra-Mediterranean | 3.56 | 182.8 |
| Subalpine | **0.40** | 21.7 |

- The sample is unbalanced: **18 subalpine, 47 montane, 27 supra- and 39 meso-Mediterranean plots** ([@morera2024phd](../literature/notes/morera2024phd.md), Ch. II Table S1). The subalpine mean rests on few plots; one year or two plots could move it. The thesis discussion (p. 137) still calls subalpine a maximum zone, following the predicted map.
- `[INF]` The >30 kg/ha/yr subalpine prediction may be random-forest extrapolation in climate space, or the text may refer to montane cells. **Only the montane region is supported by both observed and predicted data.** Meso-Mediterranean (observed) exceeds supra-Mediterranean. The subalpine sample has the coolest climate (mean August Tmax 22.1 °C vs 25.9 montane and 29.9 meso-Mediterranean; Table S2), which bounds where the model is valid.

### Marketed group (AGR)

[@demiguel2014foreco](../literature/notes/demiguel2014foreco.md) (Table 1, Fig. 2) `[PR-FT, AGR]`, 19-species marketed group:

| Forest type | Plots | Years | Marketed (kg/ha/yr) |
|---|---|---|---|
| *P. pinaster* | 30 | 5 (2008–2012) | **44.5** |
| *P. sylvestris*–*P. nigra* | 7 | 6 | 30.2 |
| *P. sylvestris* | 43 | 13 | 26.3 |
| *P. halepensis* | 8 | 11 | 14.8 |
| *P. nigra* | 14 | 11 | 12.6 |
| *P. nigra*–*P. halepensis* | 5 | 6 | 4.4 |

- Regional mean ≈14 kg/ha/yr, ≈4,600 t/yr. The authors warn that **pinaster plots cover a limited area and should not be extrapolated**; they have only 5 years.
- Solsonès, same hierarchy for edible marketed: ***P. sylvestris* 22.8 > *P. nigra* 7.8 > *P. halepensis* 5.3 kg/ha/yr** ([@martinezdearagon2007foreco](../literature/notes/martinezdearagon2007foreco.md)) `[PR-FT, AGR]`.
- [@bonet2010cjfr](../literature/notes/bonet2010cjfr.md): 45 plots (24 *P. sylvestris* plantations in Ribagorça, 21 natural stands in Solsonès). *P. sylvestris* stands produce more than twice the marketed yield of *P. nigra* or *P. halepensis*, and **natural stands outproduce plantations**. No *Lactarius*-specific model `[PR-FT, AGR]`.
- [@primicia2016agrformet](../literature/notes/primicia2016agrformet.md) (supplement Table A1): ***L. deliciosus* is among the top-10 species by biomass in all five pine types sampled** (Solsonès: *P. sylvestris*, *P. nigra*, *P. halepensis*; Prades: *P. sylvestris*, *P. pinaster*). *L. sanguifluus* top-10 in Solsonès *P. sylvestris*, *L. vinosus* in Prades *P. pinaster*. Plots chosen in highly productive areas — not representative `[PR-SUPP]`.

### Comarques (inference only)

**No comarca ranking is published.** `[INF]` Combining [@morera2024ecoinf](../literature/notes/morera2024ecoinf.md) (montane), [@demiguel2014foreco](../literature/notes/demiguel2014foreco.md) and plot-network locations, the best-founded candidate is the *P. sylvestris* belt of the Pre-Pyrenees and Pyrenees (Solsonès, Berguedà, Alt Urgell, Ripollès, Pallars, Ribagorça). Poblet and Prades are very productive per hectare in wet years. `[INF]` The coastal *P. halepensis* strip has the lowest productivity and the lowest plot density.

## 2. Stand structure

### Basal area: *Lactarius* likes open stands

| Study | Group | Form | Optimum |
|---|---|---|---|
| [@bonet2008annforsci](../literature/notes/bonet2008annforsci.md), *P. sylvestris*, central Pyrenees (Eq. 11) | Marketed *Lactarius* (LAC) | \(\ln y = -0.192 + 1.016 \ln G - 0.106\, G + 1.489 \cos(\text{aspect}) - 0.0151\, \text{slope}^{1.5}\) | **≈9.6 m²/ha** `[INF: 1.016/0.106]` |
| [@bonet2008annforsci](../literature/notes/bonet2008annforsci.md) | Total / marketed (AGR) | \(\ln G - G\) | ≈19.4 / ≈20.8 m²/ha |
| [@bonet2010cjfr](../literature/notes/bonet2010cjfr.md), *P. sylvestris*, *P. nigra*, *P. halepensis* (Table 2) | Marketed (AGR) | \(+2.635 \ln G - 1.338 \sqrt{G}\) | **≈15.5 m²/ha** `[INF]`; paper says 10–20 (Results) and 15–20 (abstract), linked to the basal-area growth peak (20–40 years) |
| [@martinezpena2012foreco](../literature/notes/martinezpena2012foreco.md), *P. sylvestris*, Soria | *Lactarius* (LAC) | **Linear negative** (−0.018 per m²/ha) | No optimum; high yields over a wide range |
| [@demiguel2014foreco](../literature/notes/demiguel2014foreco.md), Catalonia | Marketed, 19 spp. (AGR) | \(\beta_1\cdot\ln G + \beta_2\cdot\sqrt{G}\); \(\beta_2 = -0.846\) (occurrence), \(\beta_6 = -0.913\) (yield) | **≈22 m²/ha** (occurrence), **≈16 m²/ha** (yield), fixed effects `[INF: √G* = −2β1/β2 (occurrence), −2β5/β6 (yield)]`; by forest type the paper gives 10–15 (*P. halepensis*) to 35–40 m²/ha (*P. pinaster*) |
| [@agreda2014mycorrhiza](../literature/notes/agreda2014mycorrhiza.md), *P. pinaster*, Soria | Production | Spearman correlation n.s. | — |

- [@bonet2008annforsci](../literature/notes/bonet2008annforsci.md) warn that basal area correlates with site index, age and tree size; effects cannot be separated.
- **Our test (H7, 2026-11-08):** in Catalonia, at the scale of H3 cells (≈5 km²), the share of rovellons among fungal records shows no clear change with the cell's mean coniferous basal area. The 2016–2017 ICGC–CREAF map was used, and cell means span 16–32 m²/ha between the 10th and 90th percentiles. The interval holds both the decline expected from the plots and no change ([results](../modeling/hypothesis-tests.md#h7-data) `[DATA]`).
- The *Lactarius* model has a Snowdon correction factor of **12.47** (total 1.51, marketed 3.01; Table II) and the largest residual variance (1.659): the fixed part strongly underpredicts on the original scale. `[INF]` Read ≈9.6 m²/ha as a qualitative shape (maximum in open stands), not a calibrated value. Only 3 years and 24 plots.

### Thinning: strong but transient

[@bonet2012foreco](../literature/notes/bonet2012foreco.md) (Poblet) `[PR-FT, LAC]`: thinning multiplies *Lactarius* group yield **×5 in year 1 and ×2 in year 2**. 30 plots of 100 m² (17 unthinned, 13 thinned), 0–77% of basal area removed; thinned–unthinned differences 90.6 kg/ha (2009) and 53.6 kg/ha (2010).
- Optimum removal ≈**9.4 m²/ha** of basal area `[INF: 0.874/0.0932]` (paper: "about 10"). **Removing more than ~35 m²/ha predicts less yield than no thinning.**
- Multiplicative with August–September rain: larger absolute gains in wet years.
- **Unresolved:** the equation contains \(\ln(G_\text{rem})\), undefined at \(G_\text{rem} = 0\) (17 unthinned plots); the paper does not explain the treatment. Do not reuse without the data.

**The effect is transient.**
- [@collado2021ecolind](../literature/notes/collado2021ecolind.md) follow the plots for 11 years (2009–2019) `[PR-FT, LAC]`. In 2009 the change in fruit-body composition was driven by ***L. vinosus* and *L. deliciosus*** under both light and heavy thinning; in 2010 it persisted only under light thinning (20–30% basal area removed); **by 2011 it had disappeared**. Mean September–October temperature modulated the thinning effect; rain did not.
- For *L. deliciosus* s.s., [@liu2016foreco](../literature/notes/liu2016foreco.md) detect the effect in 2009 (\(p \approx 0.045\)) but **not in 2010** (\(p = 0.34\)) `[PR-FT, LAC]`.
- **Species composition at Poblet.** [@castano2017soilbiol](../literature/notes/castano2017soilbiol.md): *Lactarius* fruit bodies there are "mainly *L. vinosus*", ~15 kg/ha/yr (authors' unpublished data); [@liu2016foreco](../literature/notes/liu2016foreco.md) give 2.9 kg/ha/yr for *L. deliciosus* s.s. `[PR-FT]`. `[INF]` The year-2 ×2 of Bonet 2012 plausibly comes mainly from *L. vinosus*, which is why Liu 2016 does not detect it in *L. deliciosus* s.s. Castaño 2017 does not analyze thinning: an explanation, not a proof.
- [@collado2020soilbiol](../literature/notes/collado2020soilbiol.md): thinning reduces soil fungal mycelium for years (mycorrhizal 2.2 → 1.4 mg/g); the above/below-ground ratio rises with thinning intensity and fades with time `[PR-FT, AGR]`. Authors read it as a resource shift toward reproduction after disturbance.
- Below ground, thinning **does not alter the soil fungal community** ([@castano2018foreco](../literature/notes/castano2018foreco.md)) `[PR-FT, AGR]`.
- `[INF]` The response is in fruiting, not community; the mechanism proposed is more water available to remaining trees.
- Against: the northern-Iberia pooled model finds thinning non-significant (Sánchez-González 2019, key `sanchezgonzalez2019forecosyst`) `[PR-FT, AGR]`.

### Stand age and dominant height: mixed

- **Young stands.** Almazán: *L. deliciosus* **7.0 kg/ha/yr** on average and **18.9 kg/ha/yr in 11–20-year stands**, vs 3.1 at 0–10 years and 2.4–6.7 in older classes ([@agreda2014mycorrhiza](../literature/notes/agreda2014mycorrhiza.md), Table 3) `[PR-FT, LAC]`. Post-hoc tests support the difference only against 0–10 and 41–60 years, not "all others" as the discussion claims.
- Yield scales with \(\text{age}^{-0.346}\) ([@taye2016funeco](../literature/notes/taye2016funeco.md)) `[PR-FT, LAC]`.
- Optimum dominant height 13–14 m, ≈45 years ([@martinezpena2012foreco](../literature/notes/martinezpena2012foreco.md)) `[PR-FT, LAC]`.
- Pyrenees: no significant age preference; *Lactarius* in all age classes from 5 to 84 years ([@bonet2004foreco](../literature/notes/bonet2004foreco.md), §3.3) `[PR-FT, LAC]`.
- *L. sanguifluus* = \(\exp(0.88 - 0.064\cdot\text{age} + 1.293\cdot\text{LAI})\), \(R^2\) 0.53, the strongest relation in [@martinezdearagon2007foreco](../literature/notes/martinezdearagon2007foreco.md): younger stands with more foliage `[PR-FT, LAC]`.

## 3. Clear-cuts and fire

- In regeneration cuts (0–10 years) *L. deliciosus* produces little ([@agreda2014mycorrhiza](../literature/notes/agreda2014mycorrhiza.md), Table 3) `[PR-FT, LAC]`.
- After fire in *P. pinaster*, mycorrhizal edibles were **0.5 kg/ha burned vs 61.6 kg/ha unburned** in years 1–4 after fire ([@gassibe2014jforres](../literature/notes/gassibe2014jforres.md)) `[PR-FT, AGR]`. No *Lactarius* series. The model's "recovery in year 3" coincides with a very wet year (each post-fire year is a single climate year), so it **cannot be read as recovery**.

## 4. Topography

**Aspect — sources disagree.**
- [@bonet2008annforsci](../literature/notes/bonet2008annforsci.md) *Lactarius* model: cos(aspect) **+1.489**, slope negative `[PR-FT, LAC]`.
- [@bonet2004foreco](../literature/notes/bonet2004foreco.md), with **the same sampling years** (1995–1997) and a superset of plots (36 vs 24), finds **no aspect preference** `[PR-FT, LAC]`. Landowners' belief in SW slopes is not confirmed.
- [@demiguel2014foreco](../literature/notes/demiguel2014foreco.md): occurrence increases toward north, especially on steep slopes; data up to 38% slope `[PR-FT, AGR]`.
- [@bonet2010cjfr](../literature/notes/bonet2010cjfr.md): aspect not significant for the marketed group (\(\cos(\text{aspect})\cdot\ln(\text{slope}+1) = +0.219\), \(p = 0.099\)); no *Lactarius* model, so **it does not resolve the conflict** `[PR-FT, AGR]`.
- `[INF]` A north-aspect effect is probably real for the marketed group; for *Lactarius* it depends on the model specification.

**Altitude — a proxy.**
- **Not in** the *Lactarius* model of [@bonet2008annforsci](../literature/notes/bonet2008annforsci.md) (the abstract overgeneralizes).
- [@bonet2010cjfr](../literature/notes/bonet2010cjfr.md): \(\ln(\text{altitude})\) +3.956 for marketed, range 530–1,528 m; authors warn it cannot be generalized and probably acts via water availability `[PR-FT, AGR]`. `[INF]` With the fixed part, 500 → 1,500 m multiplies marketed yield by ≈77 — not credible to extrapolate.
- *L. deliciosus* = \(\exp(-3.626 + 0.004\cdot\text{altitude})\), \(R^2\) 0.24, cross-sectional, \(n \approx 22\) ([@martinezdearagon2007foreco](../literature/notes/martinezdearagon2007foreco.md)) `[PR-FT, LAC]`.
- [@demiguel2014foreco](../literature/notes/demiguel2014foreco.md): marketed hump in altitude, \(0.575\cdot\sqrt{\text{Alt}} - 0.009\cdot\text{Alt}\), optimum ≈1,020 m with fixed effects `[INF]`; positive in *P. halepensis*, humped in *P. sylvestris* and *P. nigra*, explained by more rain with altitude and frost at the upper limit `[PR-FT, AGR]`.
- Alday 2017 *Sci. Rep.*: no overall altitude effect in *P. sylvestris*, but interannual variability increases with it `[PR-FT, AGR]`.
- `[INF]` If climate is already in the model, altitude adds little.

## 5. Where you may pick

There is no general picking licence in Catalonia. 78% of forest is private ([DAAM 2013](https://govern.cat/govern/docs/2014/01/09/11/32/e5094c86-6274-4421-a879-45e6b7ed7c2a.pdf)) `[INST]`. The Poblet pilot was abandoned according to the press ([Diari de Tarragona, 2021](https://www.diaridetarragona.com/camp/El-sector-forestal-demana-que-simplanti-la-llicncia-per-anar-a-collir-bolets-20210919-0033.html)) `[ANEC]`. Which regulated zones are active in October 2026 could not be confirmed.

Predictors derived here: [../modeling/predictors.md](../modeling/predictors.md) (basal area, thinning, age, aspect, altitude). Hypotheses H7, H8.
