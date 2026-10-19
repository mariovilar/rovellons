# ADR-0009: The repository doubles as a study track, kept separate from production

- **Status**: Accepted
- **Date**: 2026-10-19

## Context

The owner wants the project to serve as a structured refresher of logistic regression, GLMs, trees, random forests, clustering and time series (plus causal inference, his thesis area). A collection of generic tutorials would dilute the portfolio narrative and compete with the forecast for time. The project, however, needs each of these methods for a concrete question (occurrence, yield, thresholds, benchmark, strata, lags, thinning effects).

## Decision

- A **study track** with eight modules (00–07), each answering one project question tied to a hypothesis or ADR.
- **Syllabus and conclusions** live in `docs/study/` (published with the documentation site). **Notebooks** live in `study/NN_name/` at the repository root.
- Notebooks are **plain `.py` files in percent format** (`# %%` cells), runnable in VS Code/Jupyter (via Jupytext) and diff-friendly. `.ipynb` files are not committed (pre-commit blocks them), so outputs never reach git.
- **Simulate first**: module 00 builds a data generator from published equations; every method is checked on known truth before real data.
- Conclusions from simulated data are labelled `[INF]` about methods, never findings about mushrooms.
- Code that the forecast reuses moves to `pipeline/` with tests; `study/` may stay exploratory.
- Restricted data (ADR-0006) may be used in local notebook runs, but no rows, plot IDs or coordinates may appear in committed files.

## Consequences

- Each module produces a written verdict, which keeps the study honest and gives recruiters a readable trail of methodological judgement.
- Some duplication between `study/` and `pipeline/` is accepted.
- Without the CTFC data, modules 06–07 remain partly method checks.

## Alternatives considered

- Separate study repository: loses the motivating questions and the shared simulator.
- `.ipynb` with `nbstripout`: workable, but percent-format `.py` is simpler to review and impossible to commit with outputs by accident.
- Marimo notebooks: attractive (reactive, pure Python), but a less common format for reviewers; can be revisited.
