# ADR-0007: Target taxon and temporal resolution

- **Status**: Accepted
- **Date**: 2026-10-19

## Context

- "Rovelló" names a species complex. The monograph places *L. deliciosus*, *L. sanguifluus*, *L. semisanguifluus* and *L. vinosus* on pines and on neutral to calcareous soils; only *L. quieticolor* on acid soils [@nuytinck2005mycotaxon] `[PR-FT]`. Popular names and citizen identifications are inconsistent, and the CTFC literature models "*Lactarius* group *deliciosus*".
- All published Catalan models are annual (monthly predictors) [@morera2024ecoinf], [@morera2024phd]; the thesis names weekly-scale analysis as future work (p. 217). Phenology differs by region by ≈6–7 weeks (Fig. 2, visual reading).

## Decision

- **Target**: *Lactarius* sect. *Deliciosi* on *Pinus* as one group. Species-level models only where data allow (secondary). Exclude *Abies*/*Picea* associates (*L. salmonicolor*, *L. deterrimus*). Use European/Iberian records only.
- **Temporal resolution**: ISO week for the response; daily weather aggregated into weekly features (rolling sums, rain days, lags of 7–35 days).
- **Spatial unit**: H3 grid (resolution decided in a later ADR; candidates res 7 and res 8).

## Consequences

- Hypotheses on lags and thresholds (H1, H2, H14) become testable.
- Weekly metrics are not comparable with annual benchmarks without aggregation (see ADR-0008).
- Species-specific soil effects are averaged out unless species-level data are available.

## Alternatives considered

- *L. deliciosus* s.s. only: cleaner taxonomy, far less data, and citizen IDs cannot support it.
- Monthly resolution: replicates existing work; adds little.
