# ADR-0019: Basal area for H7

- **Status**: Accepted (owner, 2026-11-13)
- **Date**: 2026-11-08

## Context

- **H7:** the basal-area optimum of *Lactarius* (≈10 m²/ha) lies below that of broader groups (≈20 m²/ha) ([hypotheses](../modeling/hypotheses.md)).
    - On the same Pyrenean plots, the *Lactarius* model peaks at ≈9.6 m²/ha and the total-mushroom model at ≈19.4 m²/ha ([@bonet2008annforsci](../literature/notes/bonet2008annforsci.md) `[PR-FT]`, Eq. 11; optima `[INF]`, see [site and stand](../research/site-stand.md)).
- **Owner's decisions (2026-11-08):**
    - **Formulation.** Our response is the share of rovellons among fungal records (ADR-0015). If rovellons favour more open stands than fungi as a whole, that share falls as basal area rises. H7 is tested in that form.
    - **Edition.** Use only the 2016–2017 basal-area map, with a sensitivity on the seasons closest to it.
- **Source** (technical specification v1.1, 2023-05-02 `[INST]`):

| Item | Value |
|---|---|
| Product | ICGC–CREAF forest biophysical variables v1.1 ("variables biofísiques de l'arbrat"), layer `ab`, 2016–2017 |
| Variable | Basal area of live trees with diameter ≥ 7.5 cm, m²/ha (§2.5) |
| Method | LiDARCAT 2016–2017 metrics, models fitted on 2,708 IFN4 plots (2014–2016), applied per species or tree group from the land-cover map. Pixels with tree cover < 5% get no value (Annex D) |
| Accuracy | 95% interval per map class, e.g. −32.6% / +26.9% at 5–10 m²/ha and −14.7% / +15.2% at 15–20 m²/ha (Annex C) |
| Grid | 20 m, ETRS89 / UTM 31N (EPSG:25831); one 32-bit GeoTIFF, tiled, deflate with floating-point predictor; 0 = no data (§1.1, §1.7, §3.1.1) |
| Editions | 2005 (v1.0) and 2016–2017 (v1.1). The two are not comparable: different LiDAR flights, plots and models (Annex D.7) |
| Access | ICGC datacloud, direct download without login (178 MB); WMS layer `area_basal_2016_2017` |
| Licence | CC BY 4.0, Institut Cartogràfic i Geològic de Catalunya and CREAF (§1.9) |

## Decision

1. **Source:** the 2016–2017 basal-area GeoTIFF, downloaded by `rovellons ingest mvba` to `data/raw/mvba/`. Its length is checked against the server's; no checksum is published.
2. **Forest mask:** the CORINE 2018 class 312 and 313 polygons already used for H6 ([ADR-0018](0018-h6-previous-year-ndvi.md)), transformed to EPSG:25831. A 20 m pixel counts when its centre lies inside one.
    - Rovellons are pine associates, so the basal area of broadleaved stands is left out `[INF]`.
    - Forest pixels without a value (0) are counted, not averaged.
3. **Per cell:** for each H3 res-7 study cell (the cell holding the pixel centre), the mean and median basal area over forest pixels with a value, the number of those pixels and the number of forest pixels. Written to `data/processed/h3r7_basal_area.parquet` by `rovellons build basal-area`.
    - The H7 feature (minimum forest area, form of the term) is set in its pre-registration, not here.
4. **Time:** one static value per cell for every season. The H7 pre-registration adds a sensitivity on seasons 2012–2022.
5. **Reading GeoTIFFs:** `tifffile`, with `imagecodecs` for the floating-point predictor. No GDAL or rasterio dependency.

## Consequences

- **One new source,** listed in [sources](../data/sources.md).
- **A cell mean is not a stand.** At ≈5 km², cell means span ≈14–35 m²/ha (5th–95th percentile of the cells in the H7 rows) `[DATA]`. No cell averages 10 m²/ha, so the published optima can only be compared through the direction of the share, not its peak.
- **Stand changes are not tracked.** Fires, thinning and growth between 1996 and 2022 are ignored, except through the sensitivity on recent seasons.
- **Basal area follows site.** Across cells it correlates with elevation, distance to the coast and summer heat, as [@bonet2008annforsci](../literature/notes/bonet2008annforsci.md) warn for plots. A test must condition on these.

## Alternatives considered

- **Both editions, each season taking the nearest:** the specification says they are not comparable. A change between periods could come from the map.
- **The 2005 edition alone:** coarser models (437 plots) and LiDAR from 2008–2011 rescaled to 2005.
- **All tree-covered pixels, without the CORINE mask:** would mix holm-oak, beech and riparian stands into a pine hypothesis.
- **The land-cover map of Catalonia (MCSC) for pine species:** finer and species-level, but a further source. CORINE keeps H6 and H7 on the same mask.
- **The share of open forest per cell** (e.g. pixels ≤ 15 m²/ha) instead of the mean: closer to "open stands", but the owner chose the mean-basal-area formulation. It can be a later sensitivity.
- **rasterio or GDAL:** heavier binary dependencies for one file. `tifffile` reads it directly.
