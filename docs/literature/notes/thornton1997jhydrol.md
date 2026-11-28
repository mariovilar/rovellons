---
key: thornton1997jhydrol
title: "Generating surfaces of daily meteorological variables over large regions of complex terrain"
authors: "Thornton P.E., Running S.W., White M.A."
year: 1997
venue: "Journal of Hydrology 190:214–251"
doi: "10.1016/S0022-1694(96)03128-9"
url: "https://scholarworks.umt.edu/ntsg_pubs/67"
type: article
in_corpus: true
read: full-text
evidence: PR-FT
scope: mixed
region: "Northwestern USA (≈400,000 km², one year); methods source, scope tags do not apply"
topics: [climate, data]
access: "subscription (Elsevier); PDF supplied by the owner"
---
# Daymet interpolation method (Thornton, Running & White 1997)

**One-line takeaway.** The Daymet method: daily surfaces of temperature, precipitation, humidity and radiation from station data and a DEM, with a truncated Gaussian filter whose radius adapts to station density.

## What was read
- Full text, §3 (methods), §4 (parameterization, validation), Tables 1–4 `[PR-FT]`. Equations were checked on the page images, because the text extraction garbles them.

## Method (§3, pp. 219–223)
- **Weights:** a truncated Gaussian filter, Eq. 1 (p. 219). \(W(r) = \exp(-(r/R_p)^2\cdot\alpha) - e^{-\alpha}\) for \(r \le R_p\), and 0 beyond. \(R_p\) is the truncation radius and \(\alpha\) a shape parameter.
- **Adaptive radius:** \(R_p\) adapts to station density by iteration (pp. 219–220):
    1. Start with \(R_p = R\).
    2. Compute the weights and the local density \(D_p = \sum(W_i / \bar{W}) / (\pi R_p^2)\), where \(\bar{W} = (1 - e^{-\alpha})/\alpha - e^{-\alpha}\) is the mean weight over the untruncated kernel.
    3. Set \(R_p = \sqrt{N^* / (D_p\cdot\pi)}\), with \(N^* = 2N\) for the first \(I - 1\) iterations and \(N^* = N\) for the last.
    4. Repeat \(I\) times. The final \(R_p\) gives the weights used for **all days** at that point.
- **Basic interpolation:** a weighted mean, Eq. 2 (p. 220).
- **Elevation regressions:** daily weighted least squares over **all unique station pairs**, each pair weighted by the product of the two stations' weights. The regression is of the difference in the variable on the difference in elevation (pp. 220–221).
    - **Temperature:** \((t_1 - t_2) = \beta_0 + \beta_1(z_1 - z_2)\). Then \(T_p = \sum W_i[T_i + \beta_0 + \beta_1(z_p - z_i)] / \sum W_i\) (Eq. 3, p. 221).
- **Precipitation occurrence** (p. 221):
    - \(\text{POP}_p = \sum W_i \text{PO}_i / \sum W_i\), with \(\text{PO}_i = 1\) if \(P_i > 0\).
    - The point is wet if \(\text{POP}_p \ge \text{POP}_\text{crit}\), a constant over the whole domain and period.
- **Precipitation amount** (p. 222):
    - Regression of the normalised difference \((p_1 - p_2)/(p_1 + p_2) = \beta_0 + \beta_1(z_1 - z_2)\), over wet stations only (\(\text{weights} \times \text{PO}_i\)).
    - Prediction (Eq. 4): \(P_p = \sum W_i \text{PO}_i\cdot P_i\cdot(1 + f)/(1 - f) / \sum W_i \text{PO}_i\), with \(f = \beta_0 + \beta_1(z_p - z_i)\), and \(|f|\) capped at \(f_\text{max} < 1\).
    - **As printed, Eq. 4 omits \(P_i\) in the numerator.** The regression form implies that the factor \((1 + f)/(1 - f)\) is a ratio of two stations' precipitation. The `meteoland` book writes the equation with \(P_i\) ([@decaceres2023meteolandbook](decaceres2023meteolandbook.md) `[INST]`), so the omission is a misprint.
- **Extrapolation smoothing** (§3.4, pp. 222–223):
    - **Spatial:** Ss (km) smooths elevations for the regressions only, as a square window on the terrain grid.
    - **Temporal:** ST (days) is a two-sided, linearly tapered running window applied to the series used in the regressions. For precipitation, dry days get zero weight, which avoids a "constant drizzle" bias.
    - The raw daily observations, not the smoothed ones, enter the predictions.

## Parameters used (Table 2, p. 232)

| Parameter | TMAX | TMIN | PRCP |
|---|---|---|---|
| \(I\) (iterations) | 3 | 3 | 3 |
| \(R\) (initial truncation radius, km) | 140 | 140 | 140 |
| \(\alpha\) (shape) | 3.0 | 3.0 | 6.25 |
| \(N\) (mean stations with non-zero weight) | 30 | 30 | 20 |
| Ss (km) | 0 | 0 | 3.5 |
| ST (days) | 1 | 1 | 5 |
| \(\text{POP}_\text{crit}\) | — | — | 0.52 |
| \(f_\text{max}\) | — | — | 0.95 |

- **\(\text{POP}_\text{crit}\):** 0.50 minimised the annual-total error in cm, 0.55 the error in %; 0.52 was the compromise (p. 230).
- **\(f_\text{max}\):** the MAE fell slowly up to 0.95 and rose sharply nearer 1 (Fig. 3, p. 231).

## Validation (§4.2, Tables 3–4, pp. 232–237)
- **Setting:** 1989; ≈400,000 km² in the inland northwestern USA; 365 precipitation stations inside the region and 498 used, including the border area (Table 1, p. 226). Cross-validation.
- **Temperature:** daily MAE 1.76 °C (TMAX) and 1.95 °C (TMIN); annual MAE 0.72 and 1.24 °C (Table 3).
- **Precipitation annual totals:** MAE 13.4 cm (19.3%), bias −2.2 cm (+3.0%) (Table 3; p. 236).
- **Daily occurrence:** 83.3% correct (91.4% of dry days, 63.0% of wet days). Predicted 28.5% wet against 24.2% observed (p. 237).
- **Spatial wet fraction:** the frequency of dry stations is underestimated on widespread-rain days and overestimated on scattered-rain days (Fig. 6, p. 237).
- **Station positions:** recorded station coordinates (±1 arc-min) gave elevation mismatches with the 500 m DEM averaging ≈90 m. Moving each station within a 4.5 km × 4.5 km neighbourhood to the DEM cell matching its recorded elevation cut the mismatch to 11 m (p. 226).

## Use here
- Basis of arm B of [ADR-0017](../../adr/0017-h10-station-rain.md), together with [@decaceres2018envsoft](decaceres2018envsoft.md) (`meteoland`).
- **Daily, not per-point, regressions:** the elevation regressions are refit every day. Only the radius is fixed per point. That costs \(O(n^2)\) station pairs per day: for ≈280 Catalan stations, ≈39,000 pairs `[INF]`.
- **Parameters are not portable:** Table 2's values were tuned for the northwestern USA. They must be re-tuned by cross-validation on Catalan stations. `meteoland`'s defaults differ: for precipitation, \(\alpha\) 5, \(N\) 5 for occurrence and 20 for amount, \(\text{POP}_\text{crit}\) 0.50, \(f_\text{max}\) 0.6 ([@decaceres2023meteolandbook](decaceres2023meteolandbook.md)) `[INF]`.
- **Wet days are hard:** the occurrence rule misclassifies 37% of wet days, which matters for spread-rain features such as `wet_28d` (H2) `[INF]`.
