# Model card

!!! note "Status"
    Released. Two models, M1 and M2, were evaluated on held-out seasons on 2026-11-11. M2 has been the live model on <https://rovellons.vercel.app> since its first production deploy on 2026-11-27 `[DATA]` (update run 46038032856, [ADR-0022](adr/0022-cloud-hosting.md)). M1 is not published `[DATA]`. The caveats section is still **TBD**.

## Model details

- **Name / version**: M2 ([ADR-0021](adr/0021-m2-station-rain.md)), the live model by the owner's decision of 2026-11-11; frozen in `m2.json`. Released on <https://rovellons.vercel.app>.
- **Date**: 2026-11-27 (first production deploy, update run 46038032856 `[DATA]`)
- **Type**: binomial GAM of the weekly share of rovellon records among fungal records, per H3 cell over Catalan pine forests ([ADR-0015](adr/0015-presence-only-validation.md), [ADR-0016](adr/0016-first-model.md), [ADR-0021](adr/0021-m2-station-rain.md)). The two-part yield model of [ADR-0007](adr/0007-target-and-resolution.md) needs plot data, which this project does not use.
- **Authors**: the project owner. Contact: <mario@vilar.dev>.
- **Licence**: code MIT; documentation CC BY 4.0. Training data licences: see [data sources](data/sources.md).

## Intended use

- **Primary**: a public, transparent weekly indicator of where and when fruiting of *Lactarius* sect. *Deliciosi* ("rovellons", "pinetells") is more likely in Catalonia, with uncertainty and an explicit area of applicability.
- **Secondary**: a testbed for hypotheses H1–H14 on weather–fruiting relationships at weekly and daily scales.
- **Users**: curious foragers, students, researchers.

## Out-of-scope uses

- **Species identification or edibility advice.** The model says nothing about whether a mushroom is safe to eat.
- Access or harvesting rights: most Catalan forest is privately owned (78%, DAAM 2013, see [site and stand](research/site-stand.md#5-where-you-may-pick)) `[INST]` and local regulations exist; the model does not tell you where you may pick.
- Commercial decisions, yield guarantees, or any use requiring calibrated kg/ha before plot-level training data are available.
- Areas outside the area-of-applicability mask, and forest types outside the training data (e.g. fir/spruce stands, non-pine forests).

## Target definition

- **Taxon**: *Lactarius* sect. *Deliciosi* on pines as a group (*L. deliciosus*, *L. sanguifluus*, *L. semisanguifluus*, *L. vinosus*; *L. quieticolor* and *L. cyanopus* minor). Fir/spruce associates (*L. salmonicolor*, *L. deterrimus*) excluded.
- **Temporal unit**: ISO week; features built from daily weather.
- **Response**: the share of rovellon observer-days among fungal observer-days in a cell-week ([ADR-0015](adr/0015-presence-only-validation.md)). Fresh mass (kg/ha/week) would need plot data.

## Training data

Seasons 1996–2022, as cell-weeks with fungal effort.

- **Records:** GBIF *Deliciosi* and fungal records.
- **Weather:** ERA5-Land for temperature, and for rain in M1. M2 takes its rain from Meteocat XEMA stations, interpolated.
- **Details:** [M1](modeling/m1.md), [M2](modeling/m2.md), [data sources](data/sources.md).

## Evaluation

Held-out seasons 2023–2025, scored once on 2026-11-11 by a pre-registered protocol ([final evaluation](modeling/final-evaluation.md)) `[DATA]`. Window: weeks starting September–December, 1,486 cell-weeks, 61 of them with a presence.

| Model | Deviance per observer-day | vs climatology (95% CI) | AUC | Calibration slope |
|---|---|---|---|---|
| Climatology | 0.314 | — | 0.51 | 0.68 |
| M1 | 0.289 | −8.0% (−11.5%, −4.3%) | 0.73 | 1.36 |
| M2 | 0.290 | −7.5% (−12.1%, −2.7%) | 0.73 | 1.07 |

- **Baselines:** both models beat all three mandatory baselines: climatology, rain rule and heuristic.
- **M2 vs M1:** inconclusive.
- **No kg-scale benchmark:** the RMSE of 30.03 kg/ha/yr for *L. deliciosus* [@morera2024ecoinf] (Table S3) `[PR-SUPP]` needs annual per-plot yields, so these scores are not comparable with it.

## Known limitations (from the literature review)

- **Weather explains little on its own**: climate-only models for *Lactarius* reach \(R^2\) ≈ 0.12–0.3 in Soria (Olano et al. 2020; Martínez-Rodrigo et al. 2022) `[PR-FT]`; interannual CV ≈ 142% (Olano et al. 2020) `[PR-FT]`.
- **No production data on calcareous soils**, although the taxonomic monograph places all pine species of the complex except *L. quieticolor* on neutral to calcareous soils [@nuytinck2005mycotaxon] `[PR-FT]`.
- **Presence-only training is biased** toward roads and popular areas, and identification is noisy (popular names map inconsistently to species) `[INF]`.
- **Phenology varies by region**: peak shifts ≈6–7 weeks from montane to meso-Mediterranean [@morera2024ecoinf] (Fig. 2, visual reading) `[PR-FT]`.
- **Thinning effects are transient** (1–2 years) [@bonet2012foreco], [@collado2021ecolind] `[PR-FT]`, and stand data (LiDAR 2016–17, [ADR-0019](adr/0019-h7-basal-area.md)) predate later fires and dieback `[INF]`.
- **Reanalysis rain** (ERA5-Land ~9 km) may miss local storms (H10) `[INF]`.
- Without plot data the model **cannot be calibrated in kg/ha**.

## Ethical considerations

- Plot locations of the CTFC network lie partly on private land: never published (see [ADR-0006](adr/0006-restricted-data.md)).
- Publishing hotspot maps may concentrate pickers; the map shows probabilities at cell level, not individual spots.

## Caveats and recommendations

TBD after evaluation.
