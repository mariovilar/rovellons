# Model card

!!! note "Status"
    Template. No model has been trained yet. Sections marked **TBD** are filled when a model is released; pre-filled sections reflect decisions already taken and limitations already known from the literature.

## Model details

- **Name / version**: TBD
- **Date**: TBD
- **Type**: two-part model — weekly probability of fruiting × conditional yield — on an H3 grid over Catalan pine forests (planned; see [ADR-0007](adr/0007-target-and-resolution.md)).
- **Authors**: Mario (project owner).
- **Licence**: code MIT; documentation CC BY 4.0. Training data licences: see [data sources](data/sources.md).

## Intended use

- **Primary**: a public, transparent weekly indicator of where and when fruiting of *Lactarius* sect. *Deliciosi* ("rovellons", "pinetells") is more likely in Catalonia, with uncertainty and an explicit area of applicability.
- **Secondary**: a testbed for hypotheses H1–H14 on weather–fruiting relationships at weekly and daily scales.
- **Users**: curious foragers, students, researchers.

## Out-of-scope uses

- **Species identification or edibility advice.** The model says nothing about whether a mushroom is safe to eat.
- Access or harvesting rights: most Catalan forest is privately owned and local regulations exist; the model does not tell you where you may pick.
- Commercial decisions, yield guarantees, or any use requiring calibrated kg/ha before plot-level training data are available.
- Areas outside the area-of-applicability mask, and forest types outside the training data (e.g. fir/spruce stands, non-pine forests).

## Target definition

- **Taxon**: *Lactarius* sect. *Deliciosi* on pines as a group (*L. deliciosus*, *L. sanguifluus*, *L. semisanguifluus*, *L. vinosus*; *L. quieticolor* and *L. cyanopus* minor). Fir/spruce associates (*L. salmonicolor*, *L. deterrimus*) excluded.
- **Temporal unit**: ISO week; features built from daily weather.
- **Response**: occurrence (presence/absence or presence vs background) and, when plot data are available, fresh mass (kg/ha/week).

## Training data

TBD. Planned: GBIF presences (filtered by coordinate uncertainty), weather (Meteocat, AEMET, ERA5-Land), forest/terrain/soil layers; CTFC–UdL plot data if access is granted (see [access requests](data/access-requests.md)).

## Evaluation

TBD. Protocol fixed in [validation](modeling/validation.md): environmental and spatial block CV, held-out seasons, calibration, baselines (climatology, rain rule, heuristic score). Benchmark for kg-scale models: RMSE 30.03 kg/ha/yr for *L. deliciosus* [@morera2024ecoinf], only comparable at annual-per-plot scale with environmental CV.

## Known limitations (from the literature review)

- **Weather explains little on its own**: climate-only models for *Lactarius* reach R² ≈ 0.12–0.3 in Soria (Olano et al. 2020; Martínez-Rodrigo et al. 2022) `[PR-FT]`; interannual CV ≈ 142%.
- **No production data on calcareous soils**, although the taxonomic monograph places all pine species of the complex except *L. quieticolor* on neutral to calcareous soils [@nuytinck2005mycotaxon] `[PR-FT]`.
- **Presence-only training is biased** toward roads and popular areas, and identification is noisy (popular names map inconsistently to species).
- **Phenology varies by region**: peak shifts ≈6–7 weeks from montane to meso-Mediterranean [@morera2024ecoinf] (Fig. 2, visual reading).
- **Thinning effects are transient** (1–2 years) and stand data (LiDAR 2016–17) predate later fires and dieback.
- **Reanalysis rain** (ERA5-Land ~9 km) may miss local storms (H10).
- Without plot data the model **cannot be calibrated in kg/ha**.

## Ethical considerations

- Plot locations of the CTFC network lie partly on private land: never published (see [ADR-0006](adr/0006-restricted-data.md)).
- Publishing hotspot maps may concentrate pickers; the map shows probabilities at cell level, not individual spots.

## Caveats and recommendations

TBD after evaluation.
