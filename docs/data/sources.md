# Data sources

Inventory of datasets for the model: what each contains, licence, resolution, access and known traps. Status as of 2026-10-19; boundary, GBIF and ERA5-Land rows updated 2026-10-24. Licences marked "not verified" must be checked before redistribution of any derived product.

## Ground truth: fruiting yields

### CTFC–UdL permanent plot network (not public)

The only Catalan ground truth in kg/ha at weekly resolution.

- **Design** [@morera2024phd] `[THESIS]`: 10 × 10 m plots, weekly sampling during the main season (July–December; June/August–December depending on chapter), 337–1,992 m a.s.l., allocated randomly and proportionally to the area of each pine forest type, including *P. uncinata*. Plot weather from daily Meteocat + AEMET interpolated to 1 km with `meteoland`.
- **Plot counts differ by subset**: 98 (1997–2019, Morera et al. 2021), 131 (Morera 2022), 130 (1997–2022, [@morera2024ecoinf]), 100 pine plots (thesis Ch. IV), 132 pine + holm oak plots 1995–2023 (CORA readme). Regional split (thesis Ch. II, Table S1): subalpine 18, montane 47, supra-Mediterranean 27, meso-Mediterranean 39.
- **Weekly data exist**: the authors aggregated to months "to reduce the number of predictors" (thesis p. 82); the thesis lists weekly-scale analysis as future work (p. 217).
- **Availability**: every data statement says "available on request from the corresponding authors… not publicly available due to legal and privacy constraints as they are owned by different institutions and affect private forest ownerships" [@morera2024phd], [@morera2024ecoinf] `[PR-FT]`. Status of our request: see [access requests](access-requests.md).
- `[INF]` Until access is granted, published figures are **validation targets, not training data** (see [validation](../modeling/validation.md)).

### Other yield datasets

| Dataset | Status | Source |
|---|---|---|
| Soria (Castilla y León) plots | Explicitly **not shareable** under agreement with the Junta | Martínez-Rodrigo et al. 2024, *Sustainability* `[PR-FT]` |
| Solsonès 23 plots, km-precision UTM coordinates, 1997–2001 medians | Published in Table 1 | [@martinezdearagon2007foreco] `[PR-FT]` |
| Meranges (*P. uncinata*) | "Available on request" | [@ponce2023foreco] `[PR-FT]` |
| Mercabarna weekly arrivals of *L. deliciosus* (2002–2007 used in the paper) | To request from Mercabarna | [@alfranca2015forests] `[PR-FT]` |

### CORA biomass dataset (open, verified)

Morera, Ponce, Martínez de Aragón, Bonet, de-Miguel (2024). *Species-specific biomass dataset of fungal fruiting bodies of Mediterranean forest ecosystems*. CORA, **CC BY 4.0**, doi:10.34810/data1293 [@morera2024cora] `[DATA]`.

- One Excel sheet, **836 taxa × 23 columns**: taxonomy (Index Fungorum), mean fresh and dry mass **per fruiting body** with SD and n, fresh/dry ratio, humidity, lifestyle. **No plot ID, date, coordinates or yields**: it is a species-trait table, not the plot × week series.
- Built from 132 pine and holm-oak plots, weekly June–December 1995–2023 (readme).
- Sect. *Deliciosi* rows:

| Species | Fresh g/fruitbody | SD | n | Dry g | n | Fresh/dry |
|---|---|---|---|---|---|---|
| *L. deliciosus* | 31.11 | 18.61 | 3,378 | 3.65 | 2,238 | 8.53 |
| *L. sanguifluus* | 23.27 | 12.72 | 3,181 | 3.29 | 2,395 | 7.06 |
| *L. semisanguifluus* | 16.82 | 14.50 | 100 | 1.99 | 97 | 8.46 |
| *L. deterrimus* | 23.42 | 9.61 | 111 | 1.36 | 4 | 17.16 |

- *L. vinosus*, *L. quieticolor*, *L. salmonicolor* absent (possibly lumped). *L. deterrimus* (spruce associate) with n = 111 in a pine/holm-oak network is suspicious.
- Uses `[INF]`: convert counts to biomass (1 kg ≈ 32 *L. deliciosus* or ≈ 43 *L. sanguifluus*); rough relative abundance in the network (deliciosus ≈ sanguifluus, semisanguifluus rare); SD ≈ 60% of mean gives the error of a count-based conversion.

## Occurrences

| Dataset | Use | Coverage | Licence | Caveats |
|---|---|---|---|---|
| GBIF, Catalonia: *L. deliciosus* 784, *L. sanguifluus* 435, *L. vinosus* 37 records (API snapshot 2026-10-18) | Presence for habitat suitability and phenology | Variable | Mixed | Typical uncertainty 700–707 m (1 km grid centroids); clusters at 15.8–27.7 km. Road/popularity bias. `gadmGid=ESP.6_1` filter not confirmed as exactly Catalonia `[DATA]`. The pipeline now queries with the ICGC polygon and DOI downloads (`rovellons ingest gbif`); numbers above will be replaced by the download's |
| FungaCAT (BDBC) | Large share of GBIF records | 1752–2024 | **CC BY-NC 4.0** | Mostly bibliographic |
| Observation.org | Citizen science | — | **CC BY-NC 4.0** | — |
| iNaturalist research grade | Verified citizen science | — | CC0 / BY / BY-NC per record | 138 records via GBIF is a lower bound |
| SIM – Joan Montón | Pyrenees, partly vouchered | 1996– | CC BY 4.0 | — |

- `[INF]` NC licences cover ≈70% of GBIF records: fine for a portfolio project, blocks commercial use without permission.
- **Target-group background**: all Fungi in the same polygon. Lichens are a large share: Lecanoromycetes 58,978 of 199,621 Fungi records with `gadmGid=ESP.6_1`; LiquenCAT alone has 46,330 (GBIF API facets, 2026-10-24) `[DATA]`. Their observers are not mushroom pickers, so lichenized classes are left out of the background and kept only as a sensitivity column ([weekly table](weekly-table.md)).

### Date precision of *Deliciosi* records

Pending: computed by `rovellons diagnose` from the GBIF DOI download (share of records with a day-level date, by dataset and by decade). Result and DOI go here.
- American "*L. deliciosus*" records are a different entity; use European/Iberian records only (Nuytinck, Verbeken & Miller 2007) `[PR-ABS]`.
- Identification noise: popular names "rovelló/pinetell" map inconsistently to species; treat the complex as the target ([ADR-0007](../adr/0007-target-and-resolution.md)).

## Boundaries

| Dataset | Use | Resolution / period | Licence | Caveats |
|---|---|---|---|---|
| ICGC administrative divisions v2r2 (2026-01-20), Catalonia layer 1:50,000, GeoJSON | Study-area polygon; GBIF spatial predicate | 389 polygons (mainland and islets); area 32,104.6 km² | CC BY 4.0 (dataset ATOM feed) | The INSPIRE OGC API Features endpoint returned a server error on paging (2026-10-24); the datacloud zip is used instead `[DATA]` |

## Forest, terrain, soil

| Dataset | Use | Resolution / period | Licence | Caveats |
|---|---|---|---|---|
| Mapa Forestal de España (máxima actualidad) | Dominant pine species | Vector 1:25,000 | CC BY 4.0 | Catalan revision dates not confirmed |
| ICGC–CREAF forest biophysical variables v1.1 (LiDAR) | Basal area (H7, [ADR-0019](../adr/0019-h7-basal-area.md)); also height, cover, density | 20 m; 2005 and 2016–17 editions, not comparable with each other; H7 uses 2016–17 | CC BY 4.0, ICGC and CREAF (specification v1.1, 2023-05-02) `[INST]` | `rovellons ingest mvba`: one GeoTIFF from the ICGC datacloud, no login, 178,178,428 bytes (2026-11-08). 20 m, EPSG:25831, 13,100 × 13,400 pixels from (260,000, 4,750,000), float32, 0 = no data; needs `imagecodecs` (floating-point predictor) `[DATA]`. `h3r7_basal_area.parquet`: 4,510 study cells with CORINE 312/313 pixels (2,990 with ≥ 1,550 pixels with a value, ≈ 62 ha); 84% of forest pixels hold a value; the 20 m mask covers 7,637 km², against 7,671 km² for the 250 m NDVI mask `[DATA]`. Static: predates later fires and dieback |
| ICGC map of lithological groups 1:250,000, 1st ed. | Siliceous vs carbonate lithology (H9, [ADR-0020](../adr/0020-h9-lithology.md)) | 1:250,000, 2006 | CC BY 4.0, ICGC (product page) `[INST]` | `rovellons ingest lithology`: zipped shapefile from the ICGC datacloud, no login, 22,067,757 bytes (2026-11-08); ETRS89 / UTM 31N; 40 groups in 8,898 parts, fields `EPI_LITO_1`, `DESCRIPCIÓ`, `LITO`, `QUIMISME` `[DATA]`. `h3r7_lithology.parquet`: 4,510 study cells; of their CORINE 312/313 forest, 20% lies over siliceous, 17% over carbonate and 63% over mixed groups `[DATA]` |
| ICGC geological map 1:50,000 (v3, 2025) | Finer lithology, if needed | 1:50,000 | CC BY 4.0 (product page) `[INST]` | Lithology only in unit acronyms and legend; not used |
| SoilGrids 2.0 (ISRIC) | pH, texture | 250 m, Homolosine (EPSG:152160) | CC BY 4.0; cite Poggio et al. 2021, doi:10.5194/soil-7-217-2021 `[INST]` | REST API paused; WCS at `maps.isric.org/mapserv?map=/map/phh2o.map` answers GetCoverage without login (2026-11-08). `phh2o` mean, 0–5 cm, over the H6 forest pixels: 1st / 50th / 90th percentiles 5.8 / 6.9 / 7.5 and none below 5.5, so it cannot test H9's pH < 5 (ADR-0020) `[DATA]`. Variance explained 30–70% (ISRIC FAQ) `[INST]`. Not ingested |
| ICGC DTM | Altitude, aspect, slope | 2 m (CC BY 4.0), 5 m, 15 m | CC BY 4.0 (2 m) | 5 or 15 m is enough |
| Fire perimeters (ICGC viewer) | Disturbance mask (0–4 yr) | 1986–2022 | — | Download not verified |
| CORINE Land Cover 2018, vector | Forest mask for NDVI (H6, [ADR-0018](../adr/0018-h6-previous-year-ndvi.md)): classes 312 (coniferous) and 313 (mixed) | Minimum mapping unit 25 ha; status 2018 | Copernicus Land Monitoring Service data policy: full, free and open; credit "Generated using European Union's Copernicus Land Monitoring Service information" `[INST]` | `rovellons ingest corine`: EEA MapServer `Corine/CLC2018_LAEA`, layer 0, queried without login (the raster downloads need an EU Login). 4,023 polygons (2,952 of class 312, 1,071 of 313) intersecting the study envelope, in EPSG:3035, 49 MB gzip (2026-11-08) `[DATA]`. Pages of 1,000 polygons fail on the server; the ingest halves a failing page. Static: later fires and felling are not tracked |
| MODIS Terra MOD13Q1 v061 | Previous-year NDVI (H6, [ADR-0018](../adr/0018-h6-previous-year-ndvi.md)) | 250 m, 16-day composites, from 2000-02-18 | NASA open data; LP DAAC reuse terms not verified. Cite DOI 10.5067/MODIS/MOD13Q1.061 | `rovellons ingest ndvi`: NASA AppEEARS, one area task per calendar year, NetCDF4 in geographic coordinates, over the study cells buffered by 0.006° (Earthdata login in the owner's `~/.netrc`). Layers NDVI and pixel reliability; reliability codes from AppEEARS' quality service: 0 good, 1 marginal, 2 snow/ice, 3 cloudy (2026-11-08) `[INST]`. Terra's end of science is projected for February 2027. Downloaded 2026-11-08: 27 tasks (2000 to the composite starting 2026-10-16), 829 MB. Each task gives one NetCDF per polygon part (4) on its own window of the 1/480° lattice, plus the composite starting in mid-December of the year before; `rovellons build ndvi` mosaics the parts and uses each composite once. Part 3 lacks the NDVI and reliability layers in 2005, 2010 and 2023 and holds no forest pixel of a study cell `[DATA]`. `h3r7_ndvi_month.parquet`: 1,396,992 cell × month rows, 4,352 cells with forest pixels (3,596 with ≥ 10), 23 composites a year (20 in 2000, 19 in 2026); 99.7% of April–October months of cells with ≥ 10 forest pixels hold a kept observation `[DATA]` |

## Weather

| Dataset | Use | Resolution | Licence | Caveats |
|---|---|---|---|---|
| Meteocat XEMA | Station data (daily rain, Tmax, Tmin used here). **Daily rain behaves as 00–24 UTC days**, like ERA5-Land: day D beats the 07–07 mix at 98% of 229 stations (`rovellons evaluate day-alignment`, 2026-11-06) `[DATA]`; times in the daily data are UT (dataset field `hora_tu`) `[INST]` | Half-hourly, updated hourly; daily series in the open-data mirror | Generalitat open data + Meteocat notice; the portal shows "See Terms of Use" `[DATA]` (as shown on 2026-10-28), not yet checked | Meteocat API: key required. Free key quota: 750 XEMA station queries and 100 forecast queries per month (Meteocat API terms, reported by the owner 2026-10-28) `[INST]`: too few for a 1997– history query by query; a backfill therefore goes through the open-data mirror on Transparència Catalunya (≈ 190 stations × 30 years × 12 months, one query each ≈ 68,400 queries ÷ 750 per month ≈ 91 months of quota) `[INF]`. The Generalitat open-data portal publishes the daily XEMA data (`7bvh-jvq2`, all stations from the start of measurements, long format station × day × variable) and the station metadata (`yqwd-vj5e`: 245 stations, coordinates, altitude, `data_inici`/`data_fi`), with no key or quota; data to 2026-10-24 on 2026-10-28 `[DATA]`. Variables: precipitation `1300` (daily, 0–24 h) and `1301` (8–8 h), Tmax `1001`, Tmin `1002`. Stations with daily precipitation: 90 in 1997, 143 in 2000, 176 in 2010, ≈188 since 2018 `[DATA]`. Ingested raw by `rovellons ingest xema` (`1300`, `1001`, `1002`); H10 stays `open` in `docs/modeling/hypotheses.md` because a raw download runs no test, so this does not start H10 `[INF]`. A missing status (`estat` empty: 558 rain rows, all on 2025-06-27…29) is kept as a valid value; only "No representatiu" drops one (fixed 2026-11-10). M2's daily rain per cell, 1996-08-01 to 2026-07-31 from 236 stations, is built by `rovellons build rain-xema` ([ADR-0021](../adr/0021-m2-station-rain.md)) `[DATA]` |
| AEMET OpenData | Station data (daily climatology). **Daily `prec` is the pluviometric day, 07–07 UTC** (AEMET; MAPA yearbook) `[INST]`, confirmed in the data: the 07–07 mix beats day D at all 79 stations `[DATA]`. `Ip` (trace) read as 0, `Acum` (multi-day totals) dropped | Daily | Attribution | Free API key, valid 3 months `[INST]` (AEMET registration message, 2026-10-28). Climatological inventory on 2026-10-28 `[DATA]`: 926 stations in Spain, 87 in the four Catalan provinces (Barcelona 26, Lleida 26, Girona 22, Tarragona 13). Daily climatology limits `[DATA]`: 6 months per station and 15 days for all stations at once; ≈ 740 all-station requests from 1996-08-01 `[INF]` (15-day windows over ≈ 30 years). Coordinates are DMS strings (`405729N`); `prec` uses a decimal comma and `Ip` (trace, < 0.1 mm) `[DATA]`. Ingested raw (Catalan provinces only, values unchanged) by `rovellons ingest aemet --end YYYY-MM-DD`; this does not start H10 `[INF]`. ROCIO_IBEB 5 km grid ends 2022 |
| ERA5-Land | Base weather source ([ADR-0013](../adr/0013-weather-base-source.md), proposed): daily rain (Earth Data Hub daily Zarr), daily Tmax/Tmin as max/min of hourly `t2m` over UTC days (Earth Data Hub hourly Zarr `era5-land-v0`; amended 2026-10-29); daily max VPD and mean / max wind from hourly `t2m`, `d2m`, `u10`, `v10` of the same hourly Zarr (H11, `rovellons ingest era5-dry`, 1996-08-01 to 2026-10-15, retrieved 2026-11-08, 66 MB) `[DATA]`; daily means of hourly layer-1 soil temperature and moisture (`stl1`, `swvl1`, 0–7 cm), June–August only (H12, `rovellons ingest era5-soil`, summers 1997–2026, retrieved 2026-11-09, 7 MB) `[DATA]` | 0.1° (~9 km), hourly, 1950–; CDS data to 2026-10-18 on 2026-10-24; Earth Data Hub Zarr to 2026-10-15 on 2026-10-28, updated monthly | CC-BY-4.0 (CDS catalogue) `[DATA]` | Free accounts and tokens (Earth Data Hub, ECMWF); Earth Data Hub moved to `api.earthdatahub.destine.eu` and Zarr v3, where standard API keys work `[DATA]`. Earth Data Hub stores hourly `t2m` in 0.25 K steps, within 0.125 K of the CDS daily statistics `[DATA]`; the CDS (one queued request at a time) stays for the live tail. Against XEMA stations, Tmax RMSE 3.4 K and Tmin 2.2 K (2000 and 1996-08–12) `[DATA]`. Coarse for storms (H10) |
| `meteoland` interpolation | Plot-level weather, same method as CTFC papers | 1 km | GPL ≥ 2 (R package) | The benchmark's weather pipeline. Used only in `reference/` ([ADR-0010](../adr/0010-r-verification.md)): to replicate the benchmark, and to check our Python reimplementation of its documented method for H10 arm B ([ADR-0017](../adr/0017-h10-station-rain.md), [@decaceres2023meteolandbook](../literature/notes/decaceres2023meteolandbook.md)). Its source code is not ported |
| AEMET ROCIO_IBEB v2 | H10 arm D ([ADR-0017](../adr/0017-h10-station-rain.md)): daily precipitation grid from optimal interpolation of AEMET stations [@peral2017aemet](../literature/notes/peral2017aemet.md) | Rotated 0.05° (≈5 km); 1951–2022 | Reuse naming AEMET as author (AEMET data page) `[INST]` | `rovellons ingest rocio`: archives 1990s–2022, subset to the ERA5-Land box, 9,649 days 1996-08-01 → 2022-12-31 with no gaps, 60 × 59 grid points (1,479 with data), 23 MB `[DATA]`. **v2 uses all AEMET observations** (archive README), not v1's selection. Day = 07–07 UTC (AEMET's pluviometric day), stamped 06 UTC, dated by its first day: against ERA5-Land, the 07–07 mix of UTC days beats day D at all 405 grid points tested (`rovellons evaluate day-alignment`) `[DATA]`. Ends December 2022: no test seasons |
| ICGC MET-15 terrain model | Elevation of H3 cells and stations for H10 ([ADR-0017](../adr/0017-h10-station-rain.md)); distance to the coast (H5); slope and north-facing balance (H8) | 15 m native; read at 90 m | CC BY 4.0 (ICGC) `[INST]` | `rovellons ingest dem`: WCS `icc_mdt`, coverage `icc:met`, nearest-neighbour 90 m samples in EPSG:25831, 12 MB. The service codes sea and outside Catalonia as −8888 without declaring it (masked). `rovellons build elevation`: all 6,455 cells, median 613 samples each, into `h3r7_elevation.parquet`. It also holds `coast_km` (to land samples ≤ 5 m next to no-data; 0.007–197.5 km), `slope_mean_deg` and `north_balance` (cell mean of cos(aspect), samples < 5° as 0; −0.83 to +0.85; one edge cell without slope) `[DATA]`. Station check: recorded altitude vs DEM, median \|diff\| 1.5 m (XEMA, 243 stations) and 1.9 m (AEMET, 86), 95th percentile 13–14 m, none > 100 m `[DATA]` |
| E-OBS v33.0e | Historical gridded | 0.1° | **Non-commercial only** | — |
| ESA CCI soil moisture v09.2 | Regional anomaly | 0.25° | Not stated | Too coarse for sites; used by Olano et al. 2020 |
