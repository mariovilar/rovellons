# Data access requests

Log of requests for non-public data. Each entry records whom we asked, what we asked for, the constraints stated by the data owners, and the outcome. Terms of any agreement go to [ADR-0006](../adr/0006-restricted-data.md) once known.

## 1. CTFC–UdL permanent plot network

| Field | Value |
|---|---|
| Status | **Draft — not yet sent** (as of 2026-10-19) |
| Addressees | Sergio de-Miguel (UdL / Joint Research Unit CTFC–AGROTECNIO–CERCA; co-corresponding author, thesis supervisor) and Albert Morera (UdL; corresponding author of all thesis chapters). CC: Juan Martínez de Aragón (CTFC, Solsona). José Antonio Bonet (UdL) also installed the plots and collected the data. Contact addresses are the ones published in the papers and in the CORA readme. |
| Basis for the request | Every data statement says the data are "available on request from the corresponding authors" [@morera2024phd], [@morera2024ecoinf] `[PR-FT]`. The thesis lists weekly-scale analysis as future research (p. 217) and states that weekly data were aggregated to months (p. 82). |
| Stated constraints | "Not publicly available due to legal and privacy constraints": the data belong to several institutions and involve private forest land (thesis Ch. II–IV) `[THESIS]`. |

### What we ask for

1. Weekly fresh-mass records of *Lactarius* sect. *Deliciosi* species per plot and sampling date.
2. Sampled area and plot covariates: forest type, basal area, altitude, aspect, slope.

### What we offer, given the constraints `[INF]`

- **Degraded locations**: 1 km grid cell or bioclimatic region only — or no coordinates at all if site covariates are provided.
- Fallback: weekly aggregates by bioclimatic region.
- No redistribution; use for this project only; data kept in `data/restricted/` and never committed.
- Citation of their papers and of the CORA dataset; code and results shared with them before anything is made public; willingness to sign a data-use agreement.

### Log

| Date | Event |
|---|---|
| 2026-10-19 | Draft email prepared (formal version to the team; informal alternative to A. Morera first). |

## 2. Mercabarna weekly arrivals

| Field | Value |
|---|---|
| Status | Not requested |
| What | Weekly arrivals of *L. deliciosus* at Mercabarna, as used for 2002–2007 by [@alfranca2015forests] |
| Why | Independent weekly phenology signal for validation (contaminated by imports and prices) |
