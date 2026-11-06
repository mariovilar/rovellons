---
key: peral2017aemet
title: "Serie de precipitación diaria en rejilla con fines climáticos"
authors: "Peral García C., Navascués Fernández-Victorio B., Ramos Calzado P."
year: 2017
venue: "Nota técnica 24, Agencia Estatal de Meteorología (AEMET), Madrid"
doi: ""
url: "https://repositorio.aemet.es/bitstream/20.500.11765/7573/5/NT-24_Serie%20precip%20rejilla_electro.pdf"
type: monograph
in_corpus: true
read: full-text
evidence: THESIS
scope: mixed
region: "Peninsular Spain and the Balearic Islands; methods source, scope tags do not apply"
topics: [climate, data]
access: "open (AEMET repository; reuse with attribution to AEMET per its data page)"
---
# AEMET daily precipitation grid ROCIO_IBEB, method (Peral et al. 2017)

**One-line takeaway.** Method note of AEMET's ≈5 km daily precipitation grid (ROCIO_IBEB) for peninsular Spain and the Balearics, from 1 January 1951.

## What was read
- Full text (version of 2017, describing grid v1) `[THESIS]`.

## Method
- **Analysis:** statistical (optimal) interpolation, run daily from 1 January 1951 (p. 3, p. 8).
    - The first guess is a field of zero precipitation (p. 13), so the analysis rests entirely on the stations.
    - Error covariances are tuned on the station series. Anisotropy due to orography and a seasonal dependence of the precipitation structures are modelled (pp. 3, 16).
- **Grid:** ≈5 km. The resolution of the precipitation structures is coarser than the grid spacing (p. 3).
- **Stations:** a selection from AEMET's national climate database (Banco Nacional de Datos Climatológicos) of series meeting completeness (> 19 years) and homogeneity criteria. That is about 2,300 of more than 9,000 series (p. 6).
    - Network size: from ≈700 stations in the early 1950s to more than 2,000 from the early 1980s to the mid-1990s, then fewer (p. 6).
    - Automatic stations are **not** used (p. 6).
    - The note does not say whether Meteocat (XEMA) stations are included.
- **Validation:** against 44 independent stations across peninsular Spain and the Balearics, plus 20 in Galicia, using the nearest grid point. Correlation is generally ≥ 0.8; the worst case is ≈0.7 at isolated sites such as Grazalema (pp. 21–22).

## Points relevant to this project
- **H10 arm:** a candidate external reference for the station-rain arm. It is independent of reanalysis and models, and corrected for orography.
- **Period:** AEMET's download page (checked 2026-11-06) `[DATA]` lists grid v2 precipitation files from 1951 to 2022: decades, then yearly files for 2020–2022, netCDF, ≈65–70 MB per decade compressed.
    - That covers the training seasons up to December 2022, not the test seasons.
    - The same page reports v2 as built from 3,236 rain gauges `[INST]`.
- **Version 2 differs from the note** (README in the v2 archives, read 2026-11-06) `[INST]`:
    - v2 "has been generated using all available observations" of AEMET's database, not the selected group of v1. Whether that includes automatic stations is not stated.
    - The rotated 0.05° grid is described as "High-resolution (0.05 deg)".
    - The day is an accumulation from 07 to 07, dated by its first day; the netCDF time is 06 UTC.
- **Limits for our use `[INF]`:**
    - In v1, automatic stations are excluded and the network thins after the mid-1990s, which is exactly our period. v2 uses all AEMET observations, so these limits may not apply to the files we use.
    - The structures are coarser than 5 km.
    - Whether Catalan XEMA stations are inside is unknown. XEMA is Meteocat's network, not AEMET's, so they are probably outside AEMET's database. This matters for comparing ROCIO with our own XEMA + AEMET interpolation.
