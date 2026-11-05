"""First model M1 (ADR-0016): binomial GAM with a gradient-boosting reference.

Both fit the binomial share of ADR-0015 as weighted Bernoulli rows: each cell-week gives a
success row (weight ``n_pres_obsdays``) and a failure row (``n_bg_obsdays - n_pres_obsdays``).
Hyperparameters are chosen by environmental-CV deviance, September–December; scores are then
reported under spatial and environmental CV, next to the baselines. The GAM has two penalties
(ADR-0016 amendment of 2026-11-05): one for the single smooths, one for the week × climate
tensor. Later steps read the chosen pair from ``m1.json`` through ``tuned_lams``.

Rain enters parametrically (ADR-0016 amendment 2, from the H3 tests): the 28-day total as
P + √P, and October rain as P + √P in weeks starting November–December only.
"""

import json
from datetime import UTC, datetime

import numpy as np
import polars as pl
from pygam import LogisticGAM, l, s, te
from sklearn.ensemble import HistGradientBoostingClassifier

from rovellons import baselines, metrics, paths

SMOOTH = ["wet_28d", "p_season", "tmax_14d", "tmin_14d"]
RAIN = ("p_28d", "sqrt_p_28d")  # H3a: hump form of the 28-day total
OCTOBER = ("oct_p", "oct_sqrt_p")  # H3b: October total, weeks starting November–December
LINEAR = (*RAIN, *OCTOBER)  # unpenalised linear terms of M1
FEATURES = [*SMOOTH, "week_phase", "clim_tmax", *LINEAR]
COLUMNS = list(dict.fromkeys([*baselines.COLUMNS, *SMOOTH]))
GAM_LAM_SMOOTH = (10.0, 100.0, 1000.0, 10000.0)
GAM_LAM_TENSOR = (0.1, 1.0, 10.0, 100.0)
BOOST_GRID = [
    {"learning_rate": lr, "max_depth": depth, "max_iter": iters}
    for lr in (0.01, 0.03, 0.1)
    for depth in (1, 2, 3)
    for iters in (50, 100, 300)
]
SEED = 0


_d = pl.col("week_start")
_late = _d.dt.month().is_in([11, 12])
# Columns built from table columns; ``features`` adds the ones a model asks for.
DERIVED = {
    # position of the week's Monday in the year, in [0, 1), for the cyclic term
    "week_phase": (_d.dt.ordinal_day() - 1)
    / pl.when(_d.dt.is_leap_year()).then(366).otherwise(365),
    "sqrt_p_28d": pl.col("p_28d").sqrt(),
    "log1p_p_28d": pl.col("p_28d").log1p(),
    "oct_p": pl.when(_late).then(pl.col("p_oct")).otherwise(0.0),
    "oct_sqrt_p": pl.when(_late).then(pl.col("p_oct").sqrt()).otherwise(0.0),
}


def with_phase(rows: pl.DataFrame) -> pl.DataFrame:
    return rows.with_columns(DERIVED["week_phase"].alias("week_phase"))


def features(
    rows: pl.DataFrame, smooth: list[str] = SMOOTH, linear: tuple[str, ...] = LINEAR
) -> np.ndarray:
    """Columns in model order: smooths, ``week_phase``, ``clim_tmax``, then linear terms."""
    cols = [*smooth, "week_phase", "clim_tmax", *linear]
    derived = [DERIVED[c].alias(c) for c in cols if c in DERIVED and c not in rows.columns]
    return rows.with_columns(derived).select(cols).to_numpy().astype(float)


def expand(
    rows: pl.DataFrame, smooth: list[str] = SMOOTH, linear: tuple[str, ...] = LINEAR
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


Lams = float | tuple[float, float]


def _pair(lam: Lams) -> tuple[float, float]:
    """(single smooths, tensor); a single number sets both."""
    return (lam, lam) if isinstance(lam, int | float) else (float(lam[0]), float(lam[1]))


def gam_terms(lam: Lams, n_smooth: int = len(SMOOTH), n_linear: int = len(LINEAR)):
    """M1-shaped terms: one smooth per column, the week × climate tensor, unpenalised linears.

    Each term carries its own ``lam``: ``lam = (smooths, tensor)``.
    """
    lam_s, lam_te = _pair(lam)
    week, clim = n_smooth, n_smooth + 1
    terms = s(0, lam=lam_s)
    for i in range(1, n_smooth):
        terms += s(i, lam=lam_s)
    terms += te(
        week, clim, basis=["cp", "ps"], edge_knots=[[0, 1], None], n_splines=[10, 6], lam=lam_te
    )
    for j in range(n_linear):
        terms += l(n_smooth + 2 + j, penalties=None)
    return terms


def gam(lam: Lams, n_smooth: int = len(SMOOTH), n_linear: int = len(LINEAR)) -> LogisticGAM:
    return LogisticGAM(gam_terms(lam, n_smooth, n_linear))


def gam_predictor(lam: Lams, smooth: list[str] = SMOOTH, linear: tuple[str, ...] = LINEAR):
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


def tuned_lams() -> tuple[float, float]:
    """The (smooths, tensor) penalties chosen by ``rovellons evaluate m1``."""
    path = paths.processed() / "m1.json"
    if not path.exists():
        raise FileNotFoundError("run `rovellons evaluate m1` first: it tunes the GAM penalties")
    lam_s, lam_te = json.loads(path.read_text())["tuning"]["gam"]["chosen_lams"]
    return float(lam_s), float(lam_te)


def run() -> dict:
    rows = baselines.training_rows(COLUMNS)
    grid = {f"gam_s{a:g}_te{b:g}": (a, b) for a in GAM_LAM_SMOOTH for b in GAM_LAM_TENSOR}
    gam_candidates = {name: gam_predictor(lams) for name, lams in grid.items()}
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
            "gam": {
                "chosen": best_gam,
                "chosen_lams": list(grid[best_gam]),
                "env_cv_sep_dec": gam_scores,
            },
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
