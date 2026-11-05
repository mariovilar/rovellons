"""First model M1 (ADR-0016): binomial GAM with a gradient-boosting reference.

Both fit the binomial share of ADR-0015 as weighted Bernoulli rows: each cell-week gives a
success row (weight ``n_pres_obsdays``) and a failure row (``n_bg_obsdays - n_pres_obsdays``).
Hyperparameters are chosen by environmental-CV deviance, September–December; scores are then
reported under spatial and environmental CV, next to the baselines.
"""

import json
from datetime import UTC, datetime

import numpy as np
import polars as pl
from pygam import LogisticGAM, l, s, te
from sklearn.ensemble import HistGradientBoostingClassifier

from rovellons import baselines, metrics, paths

SMOOTH = ["p_28d", "wet_28d", "p_season", "tmax_14d", "tmin_14d"]
FEATURES = [*SMOOTH, "week_phase", "clim_tmax"]
COLUMNS = [*baselines.COLUMNS, "wet_28d", "p_season", "tmax_14d", "tmin_14d"]
GAM_LAMBDAS = (0.1, 1.0, 10.0, 100.0, 1000.0)
BOOST_GRID = [
    {"learning_rate": lr, "max_depth": depth, "max_iter": iters}
    for lr in (0.01, 0.03, 0.1)
    for depth in (1, 2, 3)
    for iters in (50, 100, 300)
]
SEED = 0


def with_phase(rows: pl.DataFrame) -> pl.DataFrame:
    """``week_phase``: position of the week's Monday in the year, in [0, 1), for a cyclic term."""
    d = pl.col("week_start")
    days = pl.when(d.dt.is_leap_year()).then(366).otherwise(365)
    return rows.with_columns(((d.dt.ordinal_day() - 1) / days).alias("week_phase"))


def features(
    rows: pl.DataFrame, smooth: list[str] = SMOOTH, linear: tuple[str, ...] = ()
) -> np.ndarray:
    """Columns in model order: smooths, ``week_phase``, ``clim_tmax``, then linear terms."""
    cols = [*smooth, "week_phase", "clim_tmax", *linear]
    return with_phase(rows).select(cols).to_numpy().astype(float)


def expand(
    rows: pl.DataFrame, smooth: list[str] = SMOOTH, linear: tuple[str, ...] = ()
) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Weighted Bernoulli rows (X, y, weight) of the binomial share; zero weights dropped."""
    x = features(rows, smooth, linear)
    hits = rows["n_pres_obsdays"].to_numpy().astype(float)
    misses = rows["n_bg_obsdays"].to_numpy().astype(float) - hits
    X = np.vstack([x, x])
    y = np.r_[np.ones(len(x)), np.zeros(len(x))]
    w = np.r_[hits, misses]
    keep = w > 0
    return X[keep], y[keep], w[keep]


def gam_terms(lam: float, n_smooth: int = len(SMOOTH), n_linear: int = 0):
    """M1-shaped terms: one smooth per column, the week × climate tensor, unpenalised linears.

    Each term carries its own ``lam``, so extra terms can have a different penalty.
    """
    week, clim = n_smooth, n_smooth + 1
    terms = s(0, lam=lam)
    for i in range(1, n_smooth):
        terms += s(i, lam=lam)
    terms += te(
        week, clim, basis=["cp", "ps"], edge_knots=[[0, 1], None], n_splines=[10, 6], lam=lam
    )
    for j in range(n_linear):
        terms += l(n_smooth + 2 + j, penalties=None)
    return terms


def gam(lam: float, n_smooth: int = len(SMOOTH), n_linear: int = 0) -> LogisticGAM:
    return LogisticGAM(gam_terms(lam, n_smooth, n_linear))


def gam_predictor(lam: float, smooth: list[str] = SMOOTH, linear: tuple[str, ...] = ()):
    def predict(train: pl.DataFrame, test: pl.DataFrame) -> np.ndarray:
        X, y, w = expand(train, smooth, linear)
        model = gam(lam, len(smooth), len(linear)).fit(X, y, weights=w)
        return model.predict_proba(features(test, smooth, linear))

    return predict


def boost_predictor(params: dict):
    def predict(train: pl.DataFrame, test: pl.DataFrame) -> np.ndarray:
        X, y, w = expand(train)
        model = HistGradientBoostingClassifier(**params, early_stopping=False, random_state=SEED)
        return model.fit(X, y, sample_weight=w).predict_proba(features(test))[:, 1]

    return predict


def _sep_dec_deviance(oof: pl.DataFrame, name: str) -> float:
    sub = oof.filter(pl.col("week_start").dt.month().is_in(baselines.PRIMARY_MONTHS))
    return metrics.binomial_deviance(
        sub["n_pres_obsdays"].to_numpy(),
        sub["n_bg_obsdays"].to_numpy(),
        sub[f"pred_{name}"].to_numpy(),
    )


def tune(rows: pl.DataFrame, candidates: dict) -> tuple[str, list[dict]]:
    """Candidate with the lowest environmental-CV deviance, September–December."""
    oof = baselines.out_of_fold(rows, "env_fold", list(candidates), candidates)
    scores = [{"candidate": n, "deviance": _sep_dec_deviance(oof, n)} for n in candidates]
    return min(scores, key=lambda r: r["deviance"])["candidate"], scores


def run() -> dict:
    rows = baselines.training_rows(COLUMNS)
    gam_candidates = {f"gam_lam{lam:g}": gam_predictor(lam) for lam in GAM_LAMBDAS}
    boost_candidates = {
        "boost_lr{learning_rate}_d{max_depth}_n{max_iter}".format(**p): boost_predictor(p)
        for p in BOOST_GRID
    }
    best_gam, gam_scores = tune(rows, gam_candidates)
    best_boost, boost_scores = tune(rows, boost_candidates)
    predictors = {
        **baselines.BASELINES,
        "gam": gam_candidates[best_gam],
        "boost": boost_candidates[best_boost],
    }
    results = {
        "created": datetime.now(UTC).isoformat(timespec="seconds"),
        "tuning": {
            "gam": {"chosen": best_gam, "env_cv_sep_dec": gam_scores},
            "boost": {"chosen": best_boost, "env_cv_sep_dec": boost_scores},
        },
        "schemes": {},
    }
    for scheme, (fold_col, names) in baselines.SCHEMES.items():
        names = [*names, "gam", "boost"]
        oof = baselines.out_of_fold(rows, fold_col, names, predictors)
        results["schemes"][scheme] = {"metrics": baselines.evaluate(oof, fold_col, names)}
    out_dir = paths.processed()
    (out_dir / "m1.json").write_text(json.dumps(results, indent=2))
    return {
        "tuning": {k: v["chosen"] for k, v in results["tuning"].items()},
        **{
            scheme: [
                {k: v for k, v in r.items() if k != "folds"}
                for r in res["metrics"]
                if r["window"] == "sep_dec"
            ]
            for scheme, res in results["schemes"].items()
        },
    }
