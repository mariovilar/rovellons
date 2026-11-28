# 04 · Random forests and boosting — the benchmark

**Question.** Can an ensemble model match or beat the published *L. deliciosus* benchmark (RMSE 30.03 kg ha⁻¹ yr⁻¹, environmental block CV; [@morera2024ecoinf-supp1](../literature/notes/morera2024ecoinf-supp1.md)) *under the same evaluation rules*? Informs **H13** and [ADR-0008](../adr/0008-validation-protocol.md).

## Concepts to review

- [ ] Bagging, random feature subsets, out-of-bag error; `mtry`, `min.node.size`, number of trees
- [ ] Gradient boosting: shrinkage, depth, early stopping; XGBoost/LightGBM specifics
- [ ] Variable importance (impurity vs permutation) and why it misleads with correlated weather predictors (Morera's Ch. I discussion, [@morera2024phd](../literature/notes/morera2024phd.md))
- [ ] PDP vs ALE vs SHAP; extrapolation at the edges of the predictor space
- [ ] **Validation design**: random k-fold vs spatial vs environmental blocks — the same RF gave MSE 12,148 / 18,356 / 19,875 (RMSE ≈110 / 135 / 141 kg/ha/yr) for total productivity ([validation](../modeling/validation.md))
- [ ] Area of applicability (Meyer & Pebesma 2021)
- [ ] Bayesian hyperparameter optimisation (Morera used `mlr3mbo` in R; here `optuna`)

The study work is in Python: `scikit-learn` instead of `ranger`, `optuna` instead of `mlr3mbo`, and our own AOA code instead of `CAST`. When the CTFC data arrive, `reference/` replicates the benchmark with its original R tools ([ADR-0010](../adr/0010-r-verification.md)).

## Exercises

1. Reproduce the benchmark setup on simulated annual plot data: RF on monthly \(P\) and Tmax Aug–Nov, environmental 10-fold CV.
2. Show how much k-fold CV flatters the error on the same data.
3. Weekly model → aggregate to annual per plot → compare with 30.03 only under identical scale and CV (**H13**).
4. Boosting vs RF; then add stand and soil covariates that Morera's model did not use.
5. Compute an AOA mask for Catalonia and report error inside vs outside it. Check your index against `CAST` in `reference/`.
6. (With CTFC data) Replicate the benchmark in `reference/` (`ranger` + `mlr3mbo` + `meteoland`). Then report your model's error against both 30.03 and your replication.

## Deliverable

A table of models × CV schemes × error, with the one comparable number against 30.03 clearly marked, and the AOA map.
