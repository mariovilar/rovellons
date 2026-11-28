# 05 · Clustering — strata and phenology types

**Questions.** (a) Are Morera's four bioclimatic regions (subalpine, montane, supra- and meso-Mediterranean) the right strata for a weekly model, or does a data-driven regionalisation of H3 cells separate fruiting regimes better? (b) Are there distinct phenology types (shapes of the weekly curve)? Informs **H4**, **H5** and the regional calendar in [phenology](../research/phenology.md).

## Concepts to review

- [ ] Feature scaling and distance choice; why climate variables need standardisation and decorrelation (PCA first?)
- [ ] k-means (and k-means++), Gaussian mixtures (soft assignment, BIC), hierarchical clustering (Ward), DBSCAN
- [ ] Choosing \(k\): silhouette, gap statistic, BIC — and their disagreements
- [ ] Spatially constrained clustering (regions should be contiguous?)
- [ ] Clustering curves: functional data (B-spline coefficients) and dynamic time warping
- [ ] External validation: does the clustering predict something it was not trained on?

## Exercises

1. Cluster H3 cells on climate normals (Aug–Nov \(P\) and Tmax, elevation, continentality); compare with the four bioclimatic regions (adjusted Rand index).
2. External validation: do the new strata explain more variance in simulated (later real) weekly fruiting than Morera's regions?
3. Cluster simulated weekly fruiting curves; check you recover the planted regional calendars (onset/peak/end from Morera 2024 Fig. 2).

## Deliverable

Recommendation on the stratification variable used by the weekly model (region × week-of-year interaction) and a map of the chosen strata.
