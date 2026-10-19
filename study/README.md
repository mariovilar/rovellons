# study/

Notebooks for the study track. The syllabus, rules and each module's verdict are in [`docs/study/`](../docs/study/index.md); decision record: [ADR-0009](../docs/adr/0009-study-track.md).

```
study/
├── 00_simulation/        # data generator from published equations (reused by all modules)
├── 01_logistic/
├── 02_glm_glmm_gam/
├── 03_trees/
├── 04_ensembles/
├── 05_clustering/
├── 06_time_series/
└── 07_causal/
```

Conventions

- Notebooks are `.py` files in percent format (`# %%` cells); open them in VS Code or as Jupyter notebooks via Jupytext. `.ipynb` files are blocked by pre-commit.
- Each notebook starts with a header cell: module, question, hypothesis (H#), data used (simulated / public / restricted).
- Write the conclusion in the module's page under `docs/study/`, with evidence labels. Simulation results are `[INF]` about methods.
- Never print rows, plot IDs or coordinates of restricted data in committed files.
- Anything the forecast reuses moves to `pipeline/` with tests.
