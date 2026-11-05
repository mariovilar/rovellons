---
key: thornton1997jhydrol
title: "Generating surfaces of daily meteorological variables over large regions of complex terrain"
authors: "Thornton P.E., Running S.W., White M.A."
year: 1997
venue: "Journal of Hydrology 190:214–251"
doi: "10.1016/S0022-1694(96)03128-9"
url: "https://scholarworks.umt.edu/ntsg_pubs/67"
type: article
in_corpus: false
read: metadata
evidence: PR-ABS
scope: mixed
region: "Northwestern USA (≈400,000 km², one year); methods source, scope tags do not apply"
topics: [climate, data]
access: "ScholarWorks record (automatic PDF download blocked on 2026-11-06); full text to be obtained by the owner"
---
# Daymet interpolation method (Thornton, Running & White 1997)

**One-line takeaway.** The Daymet method: daily surfaces of temperature, precipitation, humidity and radiation from station data and a DEM, with a truncated Gaussian filter whose radius adapts to station density.

## What was read
- Bibliographic record and abstract (search result, 2026-11-06) `[PR-ABS]`. The algorithm (filter shape, radius iteration, precipitation occurrence and amount, elevation regression) must be taken from the full text before implementation.

## Points relevant to this project
- Inputs: a digital elevation model and daily Tmax, Tmin and precipitation from stations `[PR-ABS]`.
- Interpolation by a truncated Gaussian filter; radius varies with local station density; shape and size set by cross-validation `[PR-ABS]`.
- Demonstration: ≈400,000 km² in the northwestern USA for one year; MAE of annual mean Tmax 0.7 °C and Tmin 1.2 °C `[PR-ABS]`.

## Use here
- Basis of [@decaceres2018envsoft](decaceres2018envsoft.md) (`meteoland`), and therefore of the H10 station-rain arm.
