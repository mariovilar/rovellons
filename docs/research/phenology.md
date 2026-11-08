# Phenology: when rovellons fruit

**Verdict.** The main season runs September–December, with the bulk in October–November at mid-elevation plots. The calendar shifts strongly with bioclimatic region: the peak moves **~6–7 weeks later** from the montane belt to the Mediterranean lowlands. A decadal delay is suggested but not demonstrated; spring fruiting exists but is unquantified.

## 1. Season length and peak in plot data

| Site | Season pattern | Source |
|---|---|---|
| Poblet | Most of the harvest in October–November | [@karavani2018agrformet](../literature/notes/karavani2018agrformet.md) `[PR-FT]` |
| Almazán (Soria) | *L. deliciosus* season **~10 weeks**, peak at **week 45** (early November) | [@agreda2014mycorrhiza](../literature/notes/agreda2014mycorrhiza.md), §3 `[PR-FT, LAC]` |
| Almazán (Soria) | Mycorrhizal fungi start at week 41.7 ± 0.5, end at week 48 | [@agreda2015gcb](../literature/notes/agreda2015gcb.md) `[PR-FT, AGR]` |
| Central Pyrenees, *P. sylvestris* | Seasons of **9–11 weeks**, always September–November | [@bonet2004foreco](../literature/notes/bonet2004foreco.md), §2 `[PR-FT]` |
| Pinar Grande | Most fruit bodies weeks 37–47, more than two months after the critical summer rain | [@buntgen2015funeco](../literature/notes/buntgen2015funeco.md) `[PR-FT, AGR]` |

[@martinezdearagon2007foreco](../literature/notes/martinezdearagon2007foreco.md) describes qualitatively that a dry-wind episode makes fruit bodies vanish within days, and fruiting resumes only after another rain `[PR-FT, untested observation]`. Our test (H11a, 2026-11-09): in Catalonia, a drier, windier week before goes with a lower share of rovellons among fungal records, beyond rain and temperature; the result sits at the threshold ([results](../modeling/hypothesis-tests.md#h11-data) `[DATA]`).

## 2. The regional calendar (Morera 2024, Fig. 2)

Fig. 2 of [@morera2024ecoinf](../literature/notes/morera2024ecoinf.md) (= Fig. 2 of Ch. III of [@morera2024phd](../literature/notes/morera2024phd.md)) shows mean weekly *L. deliciosus* productivity from July to January by bioclimatic region, from CTFC–UdL plots 1997–2022 `[PR-FT, figure; visual reading ±1 week, square-root axis]`.

| Region (plots, thesis Ch. II) | Start | Peak(s) | End | Approx. peak (kg/ha/week) |
|---|---|---|---|---|
| Subalpine (18) | early September | mid-September and mid-October | ≈1 November | ≈0.3 |
| Montane (47) | first signals in August; clear start early September | **mid-September** (highest in the figure), second peak mid-October | mid-December | ≈1.2 |
| Supra-Mediterranean (27) | early October | early November | mid/late December | ≈0.65 |
| Meso-Mediterranean (39) | traces late August–September; start mid-October | late October / early November | early January | ≈1.1 |

Readings `[INF]`:
- **The peak shifts ~6–7 weeks from mountain to lowland**: montane maximum mid-September vs meso/supra-Mediterranean late October–early November. Season end moves from ~1 November (subalpine) to early January (meso-Mediterranean). This confirms the institutional statements in §3.
- **The montane region is bimodal** (September and October), consistent with two rain pulses and with the September-rain threshold of Fig. S2 ([climate-drivers.md](climate-drivers.md#morera-2024-figs-s1s2-spread-importance-and-a-september-threshold)).
- **Weekly values are consistent with the annual scale of Table S1**: ~18 montane weeks at a mean of ≈0.5 kg/ha/week give ≈9 kg/ha/yr; Table S1 gives 9.72. This supports reading the "week⁻¹" label of Fig. S2 as a labeling error (those values are annual).
- **Model use:** a *week-of-year × bioclimatic-region* interaction or a regional prior phenology curve instead of one window for all Catalonia; rain windows anchored to each region's calendar; validate predicted phenology against this table.
- **Limits:** all years pooled (early and late years mixed); the four regions confound altitude and distance to the coast; *L. deliciosus* s.s. as identified by CTFC — other species of the group are not shown.

## 3. Other altitude evidence

`[INF]` Sources agree: the season starts earlier in the mountains and ends later toward the coast.

| Phenomenon | Source | Level |
|---|---|---|
| *P. uncinata* at Meranges (1,648–1,933 m): Russulaceae fruit mainly mid-August to late September; first 50 mm of rain after 1 August around week 34 ± 2, first frost around week 42 ± 2 | [@ponce2023foreco](../literature/notes/ponce2023foreco.md) | `[PR-FT, AGR family]` |
| Pyrenean season starts in the first or second week of August | Martínez de Aragón ([NacióDigital, 4 Dec 2022](https://naciodigital.cat/societat/la-campanya-del-bolet-a-catalunya-tanca-una-temporada-molt-desigual.html)) | `[INST]` |
| Below 1,600 m, peak in mid/late October unless early frosts | Daniel Siscart ([Ara, 4 Oct 2024](https://es.ara.cat/estilo/cosechar-setas-guia-temporada-prometedora_1_5160318.html)) | `[INST]` |
| *L. deliciosus* under *P. halepensis* on 18 December 1993 (p. 62) | Rocabruna et al. 1994 (key `rocabruna1994rcmic`, [RCMic](https://revistes.iec.cat/index.php/RCMic/article/download/22149.001/53854/57006)) | `[PR-FT, regional journal]` |

## 4. Is the season getting later? Suggested, not demonstrated

- At Pinar Grande the mean fruiting week moved from **43.6 to 44.7** (all fungi) and 42.6 to 44.1 (edible) between 1995–2004 and 2004–2013, but **no difference is significant** after Holm–Bonferroni correction ([@buntgen2015funeco](../literature/notes/buntgen2015funeco.md), Fig. 2) `[PR-FT, AGR]`. For *Lactarius* (here *L. deliciosus* + *L. quieticolor* on acid soils) the result appears only in a figure.
- Martínez de Aragón speaks of **a one-month delay** in Solsonès ([3Cat, 5 Apr 2025](https://www.3cat.cat/3catinfo/rovellons-a-labril-una-anomalia-pel-canvi-climatic-o-una-troballa-forca-habitual/noticia/3344727/)) `[INST]`.
- `[INF]` The model should learn phenology from recent data rather than use fixed calendar windows.

## 5. Spring rovellons: real but unquantified

- [@bonet2004foreco](../literature/notes/bonet2004foreco.md) excluded spring fruiting because yields were "very low"; [@buntgen2015funeco](../literature/notes/buntgen2015funeco.md) describes it as short and negligible `[PR-FT]`.
- Correction of v1: the "bimodal" pattern in [@agreda2015gcb](../literature/notes/agreda2015gcb.md) is a sensitivity to March temperature inferred from correlations — **not observed spring fruiting**; sampling covered weeks 35–50 only `[PR-FT, AGR]`.
- MITECO mentions small fruitings in rainy springs ([IECT](https://www.miteco.gob.es/content/dam/miteco/es/biodiversidad/temas/inventarios-nacionales/iect_lactarius_deliciosus_tcm30-164130.pdf)) `[INST]`.
- Enric Gràcia says spring fruiting has advanced by up to a month ([3Cat, 2025](https://www.3cat.cat/3catinfo/rovellons-a-labril-una-anomalia-pel-canvi-climatic-o-una-troballa-forca-habitual/noticia/3344727/)) `[ANEC/INST]`.

Species-level timing from the taxonomic monograph (*L. vinosus* late autumn; *L. sanguifluus* September–November, December in the south): see [taxonomy-hosts.md](taxonomy-hosts.md). Related hypothesis: H5 in [../modeling/hypotheses.md](../modeling/hypotheses.md).
