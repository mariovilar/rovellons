---
key: decaceres2023meteolandbook
title: "meteoland reference book (version 2.0.1) and package documentation (meteoland 2.2.8)"
authors: "EMF-CREAF (De Cáceres M., maintainer)"
year: 2023
venue: "Online book https://emf-creaf.github.io/meteolandbook/ and pkgdown site https://emf-creaf.github.io/meteoland/"
doi: ""
url: "https://emf-creaf.github.io/meteolandbook/spatialinterpolation.html"
type: monograph
in_corpus: false
read: full-text
evidence: INST
scope: mixed
region: "Catalonia (example data); methods source, scope tags do not apply"
topics: [climate, data]
access: "open (web documentation; package licence GPL >= 2)"
---
# `meteoland` documentation: interpolation method and defaults (EMF-CREAF)

**One-line takeaway.** `meteoland` implements the Daymet method of [@thornton1997jhydrol](thornton1997jhydrol.md) with three documented changes: the radius is iterated per point *and day*, precipitation occurrence and amount have separate weights, and its default parameters differ.

## What was read (2026-11-06)
- Book chapter "Spatial interpolation" (§3.2–3.5) and the package reference pages `defaultInterpolationParams`, `create_meteo_interpolator` and `interpolator_calibration`. Also the article "tidy meteoland" `[INST]`.
- Documentation only, not the GPL source code.

## Method as documented (book §3.2–3.5)
- **Weights:** the same truncated Gaussian kernel as Thornton.
- **Radius per day:** the adaptive radius is iterated **per target point and day**, not once per point as Thornton suggested, because missing values vary by day (§3.2).
- **Initial radius:** \(R = 140{,}000\) **metres**, with \(I = 3\) iterations (§3.2). Building an interpolator replaces `initial_Rp` by the mean distance between stations (tidy article).
- **Precipitation occurrence:** \(\text{POP}_p\) from weights \(W_o\) (shape `alpha_PrecipitationEvent`, `N_PrecipitationEvent`).
    - The book writes "\(\text{PO}_p = 1\) if \(\text{POP}_p < \text{POP}_\text{crit}\)", the reverse of Thornton (\(\ge\)). The package behaves as Thornton: on its example data, the rule \(\ge\) matches its occurrence on 88.8% of point-days, and \(<\) on 11.2% (`rovellons evaluate interp-check`, 2026-11-06) `[DATA]`. The book has a misprint.
- **Precipitation amount:**
    - Regression of \((P_1 - P_2)/(P_1 + P_2)\) on elevation difference, using a second weight set \(W_r\) (`alpha_PrecipitationAmount`, `N_PrecipitationAmount`) and a 5-day temporal window.
    - Prediction: \(P_p = \sum W_{o,i}\cdot\mathbf{P_i}\cdot \text{PO}_i\cdot(1 + f)/(1 - f) / \sum W_{o,i}\cdot \text{PO}_i\), with \(\vert f\vert\) capped at \(f_\text{max}\) (§3.5). This confirms the \(P_i\) missing from Thornton's printed Eq. 4.
- **Topography:** precipitation uses elevation only; slope and aspect enter only the radiation calculation.

## Default parameters (`defaultInterpolationParams`, version 2.2.8)

| Parameter | Default |
|---|---|
| `initial_Rp` (m) | 140000 |
| `iterations` | 3 |
| `alpha_PrecipitationEvent`, `alpha_PrecipitationAmount` | 5.0, 5.0 |
| `N_PrecipitationEvent`, `N_PrecipitationAmount` | 5, 20 |
| `St_Precipitation` (days) | 5 |
| `pop_crit` | 0.50 |
| `f_max` | **0.6** ("equals to a maximum of 4 times extrapolation") |
| `alpha_MinTemperature`, `alpha_MaxTemperature`; `N_` of both | 3.0; 30 |

- **\(f_\text{max}\) discrepancy:** the book (v2.0.1) gives a default \(f_\text{max}\) of 0.95, as in Thornton. The package (v2.2.8) uses 0.6. The package value is the current one.

## Calibration and validation tools (reference pages)
- **`interpolator_calibration()`:** a leave-one-out grid search over \(N\) (default 10–30 by 5) and \(\alpha\) (0.25–10 by 0.25) that minimises MAE. It covers temperatures, `PrecipitationEvent` and `PrecipitationAmount`. Calibrating "Precipitation" as a whole is documented as not recommended.
- **`interpolation_cross_validation()`:** returns errors by station and date, and \(r^2\).
- **No Catalan defaults:** none are documented. The documentation recommends calibrating for each study area.

## Code vs documentation (meteoland 2.2.8, read 2026-11-06) `[DATA]`
- **Where the code differs from this documentation:** the amount mean uses \(W_r\), not \(W_o\); the regression uses every station pair; temporal smoothing is ±St days with equal weights on wet days; the regression formula is not standard least squares. Details in [ADR-0017](../../adr/0017-h10-station-rain.md).
- **Data in degrees:** distances are planar in the coordinates' units, but `initial_Rp` is set in metres. Station data in degrees, as in the package's own example, therefore give near-uniform weights. Leave-one-out daily MAE is 1.76 mm in WGS 84 and 0.70 mm in UTM 31N.

## Use here
- **Arm B of [ADR-0017](../../adr/0017-h10-station-rain.md):** our Python implementation follows this documented method.
- **Verification:** `interpolator_calibration` and `interpolation_cross_validation` in `reference/` give the R reference for the same stations and parameters.
