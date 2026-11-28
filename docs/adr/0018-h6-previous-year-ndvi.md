# ADR-0018: Previous-year NDVI for H6

- **Status**: Accepted (owner, 2026-11-13)
- **Date**: 2026-11-07

## Context

- **H6:** previous-year productivity or NDVI adds predictive skill ([hypotheses](../modeling/hypotheses.md)). We have no productivity data (presence-only design), so the previous year must come from another source.
- **Owner's decisions (2026-11-07):**
    - Choose the better of ERA5-Land previous-year soil moisture and satellite NDVI; a new account and a new ADR are acceptable.
    - Score H6 under spatial CV and under leave-season-out CV ([ADR-0008 amendment](0008-validation-protocol.md#amendment-2026-11-07-leave-season-out-cv-for-year-level-covariates)).
- **Evidence for a previous-year term:**
    - *L. deliciosus* in Soria: previous-year Jul–Dec soil moisture plus the previous-year Landsat NDVI increment give \(R^2_\text{adj}\) 0.551. Sep–Oct rain plus previous-year NDVI gives 0.484 ([@olano2020agrformet](../literature/notes/olano2020agrformet.md) `[PR-FT]`, Key results).
    - Previous-year summer GNDVI and winter NDVI rank among the top predictors ([@martinezrodrigo2024sustain](../literature/notes/martinezrodrigo2024sustain.md) `[PR-FT]`).
- **Evidence against:**
    - No inter-annual autocorrelation in the series or the residuals ([@agreda2015gcb](../literature/notes/agreda2015gcb.md) `[PR-FT]`, p. 3505).
    - Further studies against are listed in [conflicts](../research/conflicts.md).
- **Why NDVI over soil moisture `[INF]`:**
    - The proposed mechanism is that host productivity in one year builds carbon reserves for the next year's fruiting ([@olano2020agrformet](../literature/notes/olano2020agrformet.md)). NDVI observes the host; soil moisture is one more weather input.
    - In the Soria model, previous-year NDVI is the term kept next to rain.
- **Cost of starting in 2000:** the training seasons before 2001 hold 22 of the 279 presence cell-weeks (1996: 1, 1997: 5, 1998: 7, 1999: 9, 2000: 0) `[DATA]`.
- **Candidate sources:**

| Source | What it is | Evidence |
|---|---|---|
| MODIS Terra MOD13Q1 v061 | NDVI, 250 m, 16-day composites, from 2000-02-18 | LP DAAC record (DOI 10.5067/MODIS/MOD13Q1.061) `[INST]` |
| End of Terra and Aqua | End of science projected for February 2027 (Terra) and September 2027 (Aqua). NASA advises moving to VIIRS | NASA Earthdata, "Transition from MODIS to VIIRS" `[INST]` |
| VIIRS VNP13A1 v002 | NDVI, 500 m, 16-day, built for continuity with the MODIS vegetation indices | LP DAAC catalogue `[INST]` |
| Landsat (Olano's source) | 30 m, from the 1980s. Sensor changes and clouds need harmonising | `[INF]` |
| CORINE Land Cover 2018 | Vector (minimum mapping unit 25 ha) and a 100 m raster derived from it; classes 312 (coniferous forest) and 313 (mixed forest). Free and open, with attribution. The raster downloads need an EU Login; the EEA MapServer answers vector queries without one (2026-11-08) | EEA catalogue; Copernicus Land Monitoring Service `[INST]` |

## Decision

1. **NDVI:** MOD13Q1 v061, layers NDVI and pixel reliability, for 2000-02 to the latest composite.
    - Composites with reliability "good" or "marginal" are kept.
    - Reliability codes are checked against the product's user guide at ingest.
2. **Access:** NASA AppEEARS area requests, one per calendar year, as NetCDF4 in geographic coordinates.
    - Area: the union of the H3 res-7 study cells, buffered by 0.006° and simplified by 0.002°. It covers every cell with more than half a pixel to spare, at about half the area of the ERA5-Land box `[INF]`.
    - The owner creates the NASA Earthdata account, and the credentials live in the owner's `~/.netrc` (`machine urs.earthdata.nasa.gov`). They are never committed, printed or copied.
    - Raw files go to `data/raw/ndvi/`.
3. **Forest mask:** CORINE Land Cover 2018, classes 312 and 313. A 250 m NDVI pixel counts when the CLC class at its centre is one of these.
    - The test is made on the CLC vector polygons (EEA MapServer, EPSG:3035), so no rasterising and no account are needed.
    - The mask is static; fires and felling after 2018, or before it, are not tracked `[INF]`.
4. **Per cell:** for each H3 res-7 cell, year and month, the mean NDVI over forest pixels with kept composites, plus the number of valid pixels. Written to `data/processed/h3r7_ndvi_month.parquet`.
    - Cells without forest pixels get no value.
    - The H6 feature (which months, anomaly or level) is defined in its pre-registration, not here.
5. **Seasons:** H6 uses training seasons from 2001 (August 2001 – July 2002). Its previous calendar year, 2000, is covered from 18 February. A feature that needs January or early February of the previous year starts with season 2002.
6. **Continuity:** MODIS covers the training and test seasons, and the previous year of every live season up to 2027. A bridge to VNP13A1, calibrated on the overlap, is needed only if NDVI enters the forecast model. That would take its own ADR.

## Consequences

- **New external account and two new sources.** They go to [sources](../data/sources.md) at ingest.
- **H6 loses seasons 1996–2000:** 22 presence cell-weeks.
- **Cell NDVI is a mean over the forest pixels of ≈5 km².** It tracks stand vigour broadly, not the plots of the literature `[INF]`.
- **If H6 is not supported,** NDVI stays a tested and rejected input, and the continuity work is never needed.

## Alternatives considered

- **ERA5-Land previous-year soil moisture:** already covered by [ADR-0013](0013-weather-base-source.md) and cheap. But it measures weather, not the host. It stays a possible sensitivity.
- **Previous season's share of rovellon records:** our own proxy for productivity. Far too sparse (279 presence cell-weeks over 27 seasons).
- **Landsat NDVI as in Olano 2020:** finer, but harmonising its sensors and clouds over 26 years is a project of its own.
- **VIIRS only:** too short for the training seasons.
- **No forest mask:** lowland cell NDVI would follow crop calendars, not pines `[INF]`.
- **MODIS land cover (MCD12Q1) as the mask:** it comes from the same account, but at 500 m it is coarser than CORINE's 100 m.
