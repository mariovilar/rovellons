---
key: decaceres2018envsoft
title: "Estimating daily meteorological data and downscaling climate models over landscapes"
authors: "De Cáceres M., Martin-StPaul N., Turco M., Cabon A., Granda V."
year: 2018
venue: "Environmental Modelling & Software 108:186–196"
doi: "10.1016/j.envsoft.2018.08.003"
url: "https://hal.inrae.fr/hal-02627732"
type: article
in_corpus: false
read: metadata
evidence: PR-ABS
scope: mixed
region: "Catalonia (station validation); methods source, scope tags do not apply"
topics: [climate, data]
access: "HAL record (automatic PDF download blocked on 2026-11-06); full text to be obtained by the owner"
---
# The `meteoland` R package (De Cáceres et al. 2018)

**One-line takeaway.** Describes `meteoland`, the R package that interpolates daily weather over landscapes with topographic effects and corrects biases in weather series; validated with Catalan station data. The weather source of [@morera2024ecoinf](morera2024ecoinf.md) and [@ponce2023foreco](ponce2023foreco.md).

## What was read
- Bibliographic record and abstract-level description only (search result, 2026-11-06) `[PR-ABS]`. Method details (filter, elevation regression for precipitation, parameter defaults) must come from the full text before anything is ported; nothing below is from memory.

## Points relevant to this project
- One function interpolates daily weather accounting for topography; another corrects biases of a weather series (e.g. climate-model output) `[PR-ABS]`.
- Validated with Catalan weather stations, reanalysis data and climate-model output for one county `[PR-ABS]`.
- Builds on the Daymet approach of [@thornton1997jhydrol](thornton1997jhydrol.md) `[PR-ABS]`.

## Use here
- H10 station-rain arm: the interpolation will be implemented in Python from the published method (not by translating the GPL source) and checked against the R package in `reference/` (ADR-0010).
