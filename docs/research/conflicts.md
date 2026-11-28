# Conflicts and inconsistencies

Contradictions between sources, and internal inconsistencies within sources, are tracked here rather than resolved by inference. `[INF]` marks our reading.

## Resolved with full texts

| Conflict | Resolution | Since |
|---|---|---|
| Signs of [@demiguel2014foreco](../literature/notes/demiguel2014foreco.md) basal-area coefficients (all positive in v1) | PDF extraction artifact. Table 3: \(\beta_2 = -0.846\), \(\beta_6 = -0.913\); the hump is correct | v2 |
| Design of [@bonet2012foreco](../literature/notes/bonet2012foreco.md) | 30 plots (17 + 13), 0–77% removed, differences 90.6 and 53.6 kg/ha | v2 |
| Acidity effect vs calcicolous species | **Largely resolved.** The monograph puts *L. deliciosus* on neutral-calcareous and *L. quieticolor* on acid soils. The thesis account adds acid, often sandy soils for *L. quieticolor* (p. 83) but no Iberian collection [@nuytinck2005phd] `[THESIS]`; at Soria, [@buntgen2015funeco](../literature/notes/buntgen2015funeco.md) counts 162 *L. quieticolor* vs 1,617 *L. deliciosus* fruit bodies (Methods, p. 9) `[PR-FT]`. `[INF]` The Soria acidity effect likely reflects mixing with *L. quieticolor*. Open: no production data on calcareous soil ([soils.md](soils.md)) | v4 Catalonia (H9, 2026-11-08): no clear difference in the share between forest over siliceous and over carbonate rock at cell scale; SoilGrids shows no forest soil below pH 5.5 `[DATA]` ([results](../modeling/hypothesis-tests.md#h9-data)) |
| "Silicicolous" label for *L. deliciosus* (v1–v3) | Withdrawn: contradicts [@nuytinck2005mycotaxon](../literature/notes/nuytinck2005mycotaxon.md) | v4 |
| Morera 2024 Figs. S1–S2 unread | Read from screenshots: spread importance; September threshold ≈60–80 mm | v4 |
| Positive altitude ([@bonet2008annforsci](../literature/notes/bonet2008annforsci.md)) vs null (Alday 2017 *Sci. Rep.*) | Altitude is not in Bonet 2008's *Lactarius* model. Resolved for LAC | v2 |
| [@karavani2018agrformet](../literature/notes/karavani2018agrformet.md) coefficients | Published in supplement Table S3 and **identical to the thesis** (0.466, 1.144, 0.369, 6.847, −0.624). v2 removed them by mistake | v3 |
| CORA: species table or plot series? | Open file: 836 taxa with mean weight per carpophore; no plots, dates or coordinates ([@morera2024cora](../literature/notes/morera2024cora.md)) | v3 |
| [@collado2020soilbiol](../literature/notes/collado2020soilbiol.md) unread | Read: negative guild-level mycelium–yield correlation (see "Mycelium and yield" below) | v3 |
| Significance of temperature | Depends on place and month; [@morera2024ecoinf](../literature/notes/morera2024ecoinf.md) shows the sign change by region. Explained | v2 |
| One-week vs one-month phenological delay | Büntgen's week is not significant after correction; the month is a statement. **Neither is demonstrated** | v2 |
| "No quantification of LAC phenology by altitude in Catalonia" | It exists: Fig. 2 of [@morera2024ecoinf](../literature/notes/morera2024ecoinf.md) ([phenology.md](phenology.md)) | v4.1 |

## Still open

| Conflict | Detail | Status |
|---|---|---|
| **Climate projections** | Karavani 2018: +23–93% at Poblet (one GCM, two RCMs, future climate truncated to 2008–2015 range). Morera 2024 (LAC): RCP 4.5 no change; RCP 8.5 −12% montane, −18% supra-Mediterranean, subalpine stable. Morera 2022 (mycorrhizal): RCP 8.5 −0.23 kg/ha/yr, Pyrenean *P. uncinata*/*P. sylvestris*. Ágreda 2015 (mycorrhizal, Soria): 2051–2080 53.5 kg/ha (rain model) vs 24.2 (water balance) | `[INF]` Divergence from method (rain only vs evaporative demand), region and assumptions. Most recent and specific evidence (Morera 2024): moderate losses at dry margins, not collapse |
| **Morera 2024: text vs table** | Text says *L. deliciosus* also declines under RCP 4.5; Table 1 has NA in all regions. Legend period also inconsistent | Internal inconsistency; we follow the table |
| **Bonet 2004 vs Bonet 2008** | Same data (1995–1997): one finds no aspect effect, the other +1.489. Means 1.79 vs 7.9 kg/ha | Probably different methods and plot subsets; neither paper explains |
| **Bonet 2012 cites Bonet 2008** | Attributes a 15–20 m²/ha *Lactarius* optimum to Bonet 2008; Eq. 11 gives ≈9.6 | Citation error within the same group |
| **\(\ln(0)\) in Bonet 2012** | Model includes \(\ln(G_\text{rem})\) with unthinned plots | Treatment not explained |
| **Second-year thinning effect** | ×2 for the group (Bonet 2012) vs not detectable for *L. deliciosus* s.s. (Liu 2016) | `[INF]` Plausibly carried by *L. vinosus*, dominant at Poblet ([@castano2017soilbiol](../literature/notes/castano2017soilbiol.md)); direct test missing |
| **Mycelium and yield** | [@liu2016foreco](../literature/notes/liu2016foreco.md): positive for *L. deliciosus* s.s. (species qPCR; \(R^2\) 0.88 and 0.73). [@collado2020soilbiol](../literature/notes/collado2020soilbiol.md): **negative** (−0.18 to −0.39), guild ergosterol vs November yield | Not directly contradictory (different measures). `[INF]` Mycelium as predictor is species- and context-dependent |
| **Rain effect size in Bonet 2010** | Text: doubling autumn rain ×5 total production. From the Table 3 year factor: ≈8.9× (total), ≈16× (marketed) `[INF]`. Year-factor fit \(R^2\) 0.756 with \(n = 8\) years | Unexplained; Fig. 5 may use another reference |
| **Solsonès plots** | Martínez de Aragón 2007: 23 plots (11 *P. nigra*, 7 *P. sylvestris*, 5 *P. halepensis*). Bonet 2010: 21 (11, 6, 4) | Unexplained |
| **Bonet 2010 on Bonet 2008** | Says Bonet 2008 was "for a single species" (*P. sylvestris*); Bonet 2008 does have a marketed-*Lactarius* model | Description error within the same group |
| **Morera 2024: predicted map vs observed sample** | Text/map: >30 kg/ha/yr subalpine and montane. Table S1: observed subalpine mean 0.40, the lowest | Only montane supported; subalpine value probably model extrapolation ([site-stand.md](site-stand.md)) |
| **Morera 2024 Fig. S2 units** | Axis "kg ha⁻¹ week⁻¹", text describes an annual model | Probable label error; values fit the annual scale; cross-checked against Fig. 2 ([phenology.md](phenology.md)) |
| **Plot counts in the CTFC–UdL network** | Morera thesis: 98 (Ch. I), 131 (Ch. II), 130 (Ch. III), 100 (Ch. IV); CORA: 132 incl. holm oak. Months sampled also vary (Aug–Dec, Jun–Dec, Jul–Dec) | Probably different subsets by aim and period. Ask which version is shared |
| **Morera 2024 hyperparameters** | Text: 8 predictors (\(P\) and Tmax Aug–Nov); mtry search space 1–6 (Table S3) | Unexplained |
| **CORA: *L. deterrimus*** | 111 carpophores of a spruce associate in a pine/holm-oak network | Possible misidentification or spruce plantations |
| **Prior-year productivity** | For: Olano 2020, Liu 2016. Against: Ágreda 2015, Alday 2017 FE, Collado 2018, Primicia 2016 (same-year links only), Collado 2020 (guild mycelium −) | Open at plot scale. H6 not supported in Catalonia (2026-11-08): previous-year forest NDVI adds no skill to the cell-week model, under spatial or leave-season-out CV `[DATA]` ([results](../modeling/hypothesis-tests.md#h6-data)) |
| **Poblet experiment details** | Follow-ups disagree: 14 or 15 controls, 12 or 13 thinned, intensities 28–71%, 30–70% or 20–70%, stand age 50–55 or 60 years. Collado 2020: **26 plots (13 + 13), 26–71%**; Castaño 2017 uses 28, 17 with *L. vinosus* | Use the original Bonet 2012 design (30 plots, 17 + 13, 0–77%) |
| **Poblet climate** | 659 mm, 11.8 °C (Collado 2018) vs 524 mm, 14 °C (Collado 2021), same station | Different periods and altitudes |
| **Liu 2016** | 1.52 kg/ha in 2009 (Results) vs 3.6 (Discussion) | Unexplained |
| **Martínez de Aragón 2007** | Tables 4 and 6 disagree on two coefficients (0.015 vs 0.01; sign of an intercept) | We use Table 4 |
| **Ágreda 2014** | Discussion vs Table 3: peak year (1999 or 2006), superiority of the 11–20-year class, "10-year drop" | We follow the tables |
| **Ágreda 2015** | \(R^2\) in Table 1 and text swapped; "seven age classes" but six listed | Minor |
| **Büntgen 2015** | 1,617 or 1,781 *Lactarius* fruit bodies; rain window Jul–Sep, Jun–Aug or Jun–Sep depending on section | Internal inconsistency |
| **Martínez-Rodrigo 2022 and 2024** | Abstract vs results inconsistencies; basal-area optimum (from v1) | Unchanged; not in local corpus |
| **2018 record and CTFC means in the press** | 167 vs >600 kg/ha; means 43–65 kg/ha | `[INST]`, unverified. Validate against Alday 2017 FE (2014) instead |
| **Total tonnage** | ~69,000, ~10,000 or ~4,600 t/yr | Different definitions |
| **GBIF count for Catalonia** | 784 records with the GADM filter vs provincial facets | Re-run with a polygon |
