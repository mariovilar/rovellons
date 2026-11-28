# Soils

**Verdict (v4).** Taxonomy places all pine-associated species of the complex in Catalonia on **neutral to calcareous soils**; only *L. quieticolor* is acidophilous ([@nuytinck2005mycotaxon](../literature/notes/nuytinck2005mycotaxon.md)) `[PR-FT, monograph]`. Yet **every production study with soil data sampled only acid-to-neutral sands (pH 4–7)**. Within pH 5–8, pH is probably a weak predictor; texture and water retention are defensible predictors.

## Correction of v1–v3

Until v3 this documentation stated, from MITECO `[INST]` and a Funga Nordica summary `[GUIDE]`, that *L. deliciosus* is silicicolous (acid-loving). **That was wrong.** The taxonomic monograph says the opposite in both the key and the species account: *L. deliciosus* grows on **neutral to calcareous soils**, and the only acid-soil species in the group is *L. quieticolor* (see [changelog.md](changelog.md)).

## Production studies with soil data

| Study | Soil range sampled | Result |
|---|---|---|
| [@taye2016funeco](../literature/notes/taye2016funeco.md) (Almazán) | **pH 5.09–6.96**, sands (76.8–93.8% sand) | pH **−0.888** on occurrence (SE 0.337, bootstrap CI −1.59 to −0.21). On yield: loamy sand ×2.6 and sandy loam ×1.8 vs sand `[PR-FT, LAC]` |
| [@martinezpena2012foreco](../literature/notes/martinezpena2012foreco.md) (Pinar Grande) | pH 4–5, sandy to loamy sand | **pH not correlated with *Lactarius***. Sand negative (−0.24); silt, clay and water-holding capacity positive (+0.19 to +0.22) `[PR-FT, LAC]` |
| [@castano2018foreco](../literature/notes/castano2018foreco.md) / [@castano2017soilbiol](../literature/notes/castano2017soilbiol.md) / [@bonet2012foreco](../literature/notes/bonet2012foreco.md) (Poblet) | Siliceous loamy sand, **pH 6.7 ± 0.3** (Castaño 2018) or 6.1–6.6 (Castaño 2017) | *L. deliciosus*, *L. vinosus* and *L. sanguifluus* fruit there, **mostly *L. vinosus*** `[PR-FT]` |
| [@ponce2023foreco](../literature/notes/ponce2023foreco.md) (Meranges) | Granite and slate, pH 4.7–5.3 | Minimal presence `[PR-FT]` |
| [@buntgen2015funeco](../literature/notes/buntgen2015funeco.md) (Pinar Grande) | pH 4–5 | *L. deliciosus* and *L. quieticolor* `[PR-FT]` |

## Reading of the acid-vs-calcareous conflict (largely resolved)

- All complex species growing under pine in Catalonia (*L. deliciosus*, *L. sanguifluus*, *L. semisanguifluus*, *L. vinosus*, *L. cyanopus*) are neutral-to-calcareous per the monograph; *L. vinosus* less strictly, which fits Poblet (pH 6.1–6.7).
- `[INF]` The acid sands of Soria (pH 4–5 at Pinar Grande; 5.1–7.0 at Almazán) are *L. quieticolor* habitat, and [@buntgen2015funeco](../literature/notes/buntgen2015funeco.md) explicitly records "*L. deliciosus* and *L. quieticolor*" there. Part of the "*L. deliciosus*" in those studies is plausibly *L. quieticolor*, and Taye's negative pH effect may reflect that mix. **No paper tests this.**
- The full *L. quieticolor* account (missing from our scan of the monograph) is in the thesis version. It reads: with *Pinus*, August–October, on "acid, often sandy, sometimes wet soils" (p. 83), but with **no Iberian collection** among those examined (pp. 83–84). The thesis overview says most European species "seem to prefer" a somewhat calcareous soil (p. 11) ([@nuytinck2005phd](../literature/notes/nuytinck2005phd.md)) `[THESIS]`. The monograph's collection lists also include *L. semisanguifluus* on acidic soil (p. 159) ([@nuytinck2005mycotaxon](../literature/notes/nuytinck2005mycotaxon.md)) `[PR-FT]`.
- `[INF]` This strengthens the *L. quieticolor* reading of the Soria acid sands, but does not show that the species occurs in Catalonia. It also makes the calcareous preference a tendency, not an exclusion, which favours a soft acid-soil flag (H9) over a hard mask.
- **Remaining uncertainty:** no production study has sampled calcareous soils; the monograph's habitat statements are qualitative, with no pH values.
- `[INF]` Within pH 5–8, pH is probably weak. The real question is whether clearly acid soils (\(\text{pH} < 5\)) are worse for the calcicolous species (hypothesis H9). Texture and water retention remain defensible, consistent with a water-limited system.

## Mycelium thresholds in soil

Soil temperature > 20 °C and \(\text{VWC} < 0.10\) m³/m³ reduce *L. vinosus* mycelium ([@castano2017soilbiol](../literature/notes/castano2017soilbiol.md)) `[PR-FT, LAC]` — see [climate-drivers.md §3](climate-drivers.md#3-soil-moisture-proximate-driver-not-the-best-predictor).

Modeling consequences: lithology mask + continuous texture/pH from SoilGrids in [../modeling/predictors.md](../modeling/predictors.md); taxonomy context in [taxonomy-hosts.md](taxonomy-hosts.md).
