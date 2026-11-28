# 03 · Decision trees — reading thresholds

**Question.** Where are the thresholds in the drivers (September rain, October Tmax, basal area), and how stable are they? Informs **H14** and **H7**.

## Concepts to review

- [ ] CART: impurity (Gini/entropy) vs squared error; greedy recursive partitioning
- [ ] Cost-complexity pruning and its CV choice of \(\alpha\)
- [ ] Instability: bootstrap the tree and look at the distribution of split points
- [ ] Trees for zero-heavy outcomes; trees as a quick interaction detector
- [ ] Conditional inference trees (unbiased variable selection) as a contrast

## Exercises

1. On simulated data with a planted September threshold at 70 mm, check whether the first split lands near 70 mm and how much it moves across bootstraps.
2. Compare the tree split with the hinge estimate of module 01 and with the step visible in Morera 2024 Fig. S2 (≈60–80 mm, `[PR-SUPP, visual reading]`, [@morera2024ecoinf-supp1](../literature/notes/morera2024ecoinf-supp1.md)).
3. Basal area: does a tree recover a hump (open stands best for *Lactarius*, optimum ≈10 m²/ha in [@bonet2008annforsci](../literature/notes/bonet2008annforsci.md)) or just a step? (**H7**)

## Deliverable

Bootstrap distribution of the September-rain split and a judgement on whether a threshold or a smooth response better describes the data.
