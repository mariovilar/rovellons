"""Baselines of ADR-0015, cross-validated on the training seasons only.

Every share is shrunk towards a parent share with the weight of ``PRIOR_TRIALS`` observer-days,
so a group with no Deliciosi record never gets a share of exactly 0 `[INF: implementation
choice, not fixed by ADR-0015]`.
"""

import json
from datetime import UTC, datetime

import numpy as np
import polars as pl
from sklearn.isotonic import IsotonicRegression

from rovellons import metrics, paths, splits

PRIOR_TRIALS = 1.0
RAIN_WINDOWS = (7, 14, 21, 28, 35)
RAIN_THRESHOLDS = tuple(range(0, 205, 5))  # mm
PRIMARY_MONTHS = (9, 10, 11, 12)  # weeks starting September–December (ADR-0015)
MIN_FOLD_PRESENCES = 5  # fewer presences give a fold AUC resting on a handful of points [INF]
HEURISTIC_INPUTS = ["p_sep", "p_oct", "p_d15_21", "wet_28d", "tmax_augsep"]
COLUMNS = [
    "cell",
    "week_start",
    "iso_week",
    "pres",
    "n_pres_obsdays",
    "n_bg_obsdays",
    *[f"p_{n}d" for n in RAIN_WINDOWS],
    *HEURISTIC_INPUTS,
]
# Null by definition (weekly-table.md): before 1 August / 1 October; dry 28-day windows.
NULLABLE = {"tmax_augsep", "tmax_octnov", "p_28d_maxshare"}


def _shrunk(y: pl.Expr, n: pl.Expr, prior: pl.Expr | float) -> pl.Expr:
    return (y + PRIOR_TRIALS * prior) / (n + PRIOR_TRIALS)


def _overall(train: pl.DataFrame) -> float:
    return train["n_pres_obsdays"].sum() / train["n_bg_obsdays"].sum()


def _group_share(train: pl.DataFrame, keys: list[str], prior) -> pl.DataFrame:
    return train.group_by(keys).agg(
        _shrunk(pl.col("n_pres_obsdays").sum(), pl.col("n_bg_obsdays").sum(), prior).alias("p")
    )


def constant(train: pl.DataFrame, test: pl.DataFrame) -> np.ndarray:
    """Overall training share: the floor every model must clear."""
    return np.full(test.height, _overall(train))


def climatology(train: pl.DataFrame, test: pl.DataFrame) -> np.ndarray:
    """Training share by ISO week of year, shrunk to the overall share."""
    p0 = _overall(train)
    weeks = _group_share(train, ["iso_week"], p0)
    return test.join(weeks, on="iso_week", how="left")["p"].fill_null(p0).to_numpy()


def climatology_by_cluster(train: pl.DataFrame, test: pl.DataFrame) -> np.ndarray:
    """Share by environmental cluster × ISO week, shrunk to the pooled week share.

    Not for environmental CV, where the held-out fold is a whole cluster.
    """
    p0 = _overall(train)
    weeks = _group_share(train, ["iso_week"], p0).rename({"p": "p_week"})
    by = (
        train.join(weeks, on="iso_week")
        .group_by("env_fold", "iso_week")
        .agg(
            _shrunk(
                pl.col("n_pres_obsdays").sum(),
                pl.col("n_bg_obsdays").sum(),
                pl.col("p_week").first(),
            ).alias("p")
        )
    )
    out = test.join(weeks, on="iso_week", how="left").join(
        by, on=["env_fold", "iso_week"], how="left"
    )
    return out["p"].fill_null(out["p_week"]).fill_null(p0).to_numpy()


def fit_rain_rule(train: pl.DataFrame) -> dict:
    """Window N and threshold X of "≥ X mm in the last N days" with the lowest training deviance."""
    p0 = _overall(train)
    y, n = train["n_pres_obsdays"].to_numpy(), train["n_bg_obsdays"].to_numpy()
    best = None
    for window in RAIN_WINDOWS:
        rain = train[f"p_{window}d"].to_numpy()
        for x in RAIN_THRESHOLDS:
            wet = rain >= x
            shares = {
                side: (y[mask].sum() + PRIOR_TRIALS * p0) / (n[mask].sum() + PRIOR_TRIALS)
                for side, mask in (("wet", wet), ("dry", ~wet))
            }
            dev = metrics.binomial_deviance(y, n, np.where(wet, shares["wet"], shares["dry"]))
            if best is None or dev < best["deviance"]:
                best = {"window": window, "threshold_mm": x, **shares, "deviance": dev}
    return best


def rain_rule(train: pl.DataFrame, test: pl.DataFrame) -> np.ndarray:
    rule = fit_rain_rule(train)
    wet = test[f"p_{rule['window']}d"].to_numpy() >= rule["threshold_mm"]
    return np.where(wet, rule["wet"], rule["dry"])


def heuristic_score(rows: pl.DataFrame) -> np.ndarray:
    """Untrained score of docs/modeling/heuristic.md (approved by the owner 2026-11-05).

    Needs ``augsep_mean``: the cell's mean ``tmax_augsep`` over the training seasons.
    """
    d = pl.col("week_start")
    month_day = d.dt.month().cast(pl.Int32) * 100 + d.dt.day().cast(pl.Int32)  # Int8 overflows
    gate = (month_day >= 815) & (month_day <= 1215)
    points = (
        (pl.col("p_sep") >= 70).cast(pl.Int8)
        + (pl.col("p_d15_21") >= 20).cast(pl.Int8)
        + (pl.col("wet_28d") >= 4).cast(pl.Int8)
        + ((d.dt.month() >= 10) & pl.col("p_oct").is_between(75, 175)).cast(pl.Int8)
        - (pl.col("tmax_augsep") > pl.col("augsep_mean")).fill_null(False).cast(pl.Int8)
    )
    score = pl.when(gate).then(points).otherwise(0).alias("score")
    return rows.select(score)["score"].to_numpy().astype(float)


def heuristic(train: pl.DataFrame, test: pl.DataFrame) -> tuple[np.ndarray, np.ndarray]:
    """Shares for deviance and the raw score for rank metrics.

    The score is mapped to a share by the training share of each score level (shrunk to the
    overall share) made non-decreasing by isotonic regression: the only fitted step.
    """
    p0 = _overall(train)
    scored = train.with_columns(pl.Series("score", heuristic_score(train)))
    levels = (
        scored.group_by("score")
        .agg(
            _shrunk(pl.col("n_pres_obsdays").sum(), pl.col("n_bg_obsdays").sum(), p0).alias("p"),
            pl.col("n_bg_obsdays").sum().alias("weight"),
        )
        .sort("score")
    )
    iso = IsotonicRegression(out_of_bounds="clip").fit(
        levels["score"].to_numpy(), levels["p"].to_numpy(), sample_weight=levels["weight"]
    )
    score = heuristic_score(test)
    return iso.predict(score), score


BASELINES = {
    "constant": constant,
    "climatology": climatology,
    "climatology_by_cluster": climatology_by_cluster,
    "rain_rule": rain_rule,
    "heuristic": heuristic,
}
SCHEMES = {
    "spatial": ("spatial_fold", list(BASELINES)),
    "environmental": ("env_fold", [b for b in BASELINES if b != "climatology_by_cluster"]),
}


def out_of_fold(
    rows: pl.DataFrame, fold_col: str, names: list[str], predictors: dict | None = None
) -> pl.DataFrame:
    """Out-of-fold predictions: one column ``pred_<name>`` per predictor.

    A predictor is ``f(train, test) -> shares``, or ``(shares, rank_scores)`` when its rank
    metrics use another score (``rank_<name>``); ``predictors`` defaults to the baselines.
    """
    predictors = predictors or BASELINES
    parts = []
    for f in sorted(rows[fold_col].unique()):
        train, test = rows.filter(pl.col(fold_col) != f), rows.filter(pl.col(fold_col) == f)
        cols = {}
        for name in names:
            out = predictors[name](train, test)
            if isinstance(out, tuple):
                cols[f"pred_{name}"], cols[f"rank_{name}"] = out
            else:
                cols[f"pred_{name}"] = out
        parts.append(test.with_columns(**{k: pl.Series(v) for k, v in cols.items()}))
    return pl.concat(parts, how="diagonal")


def _mean_sd(per_fold: list[dict], key: str) -> tuple[float, float]:
    """Mean and s.d. over folds with at least ``MIN_FOLD_PRESENCES`` presence cell-weeks."""
    v = np.array(
        [
            m[key]
            for m in per_fold
            if np.isfinite(m[key]) and m["presence_cell_weeks"] >= MIN_FOLD_PRESENCES
        ]
    )
    return (float(v.mean()), float(v.std(ddof=1))) if len(v) > 1 else (float("nan"),) * 2


def evaluate(oof: pl.DataFrame, fold_col: str, names: list[str]) -> list[dict]:
    """Metrics per window (primary Sep–Dec, all weeks) and baseline.

    Deviance is pooled over the out-of-fold predictions. AUC and Boyce are computed within each
    fold and summarised by mean and s.d.: pooled across folds they would rank one fold's model
    against another's (a constant then scores far from 0.5). Folds with fewer than
    ``MIN_FOLD_PRESENCES`` presence cell-weeks are reported but left out of the mean.
    """
    windows = {
        "sep_dec": pl.col("week_start").dt.month().is_in(PRIMARY_MONTHS),
        "all_weeks": pl.lit(True),
    }
    rows = []
    for window, cond in windows.items():
        sub = oof.filter(cond)
        y, n = sub["n_pres_obsdays"].to_numpy(), sub["n_bg_obsdays"].to_numpy()
        for name in names:
            per_fold = []
            for f in sorted(sub[fold_col].unique()):
                g = sub.filter(pl.col(fold_col) == f)
                gy, gn = g["n_pres_obsdays"].to_numpy(), g["n_bg_obsdays"].to_numpy()
                m = metrics.summary(gy, gn, g[f"pred_{name}"].to_numpy())
                if f"rank_{name}" in g.columns:  # rank metrics on the predictor's own score
                    r = metrics.summary(gy, gn, g[f"rank_{name}"].to_numpy())
                    m |= {"auc": r["auc"], "boyce": r["boyce"]}
                per_fold.append({"fold": int(f), **m})
            auc_mean, auc_sd = _mean_sd(per_fold, "auc")
            boyce_mean, boyce_sd = _mean_sd(per_fold, "boyce")
            small = sum(m["presence_cell_weeks"] < MIN_FOLD_PRESENCES for m in per_fold)
            rows.append(
                {
                    "window": window,
                    "baseline": name,
                    "deviance": metrics.binomial_deviance(y, n, sub[f"pred_{name}"].to_numpy()),
                    "auc_mean": auc_mean,
                    "auc_sd": auc_sd,
                    "boyce_mean": boyce_mean,
                    "boyce_sd": boyce_sd,
                    "presence_cell_weeks": int((y > 0).sum()),
                    "folds_left_out_of_mean": small,
                    "folds": per_fold,
                }
            )
    return rows


def split_rows(columns: list[str], split: str) -> pl.DataFrame:
    """Cell-weeks with effort of one split, joined to their folds; missing values left as is.

    Only ``training_rows`` and the final evaluation (``final.test_rows``) call this.
    """
    out_dir = paths.processed()
    folds = pl.read_parquet(out_dir / "h3r7_folds.parquet")
    rows = (
        splits.effort_rows(pl.scan_parquet(out_dir / "h3r7_week.parquet"))
        .filter(pl.col("split") == split)
        .select(columns)
        .collect()
    )
    return rows.join(folds.select("cell", "spatial_fold", "env_fold", "clim_tmax"), on="cell").join(
        augsep_means(), on="cell", how="left"
    )


def missing(rows: pl.DataFrame, columns: list[str]) -> dict[str, int]:
    """Null counts of ``columns`` outside ``NULLABLE``."""
    counts = zip(columns, rows.select(columns).null_count().row(0), strict=True)
    return {c: n for c, n in counts if n and c not in NULLABLE}


def training_rows(columns: list[str] = COLUMNS) -> pl.DataFrame:
    """Training cell-weeks with effort, joined to their folds. Test seasons never load here."""
    rows = split_rows(columns, "train")
    nulls = missing(rows, columns)
    if nulls:  # a null rain window would silently count as "dry" in the rain rule
        raise ValueError(f"missing values in training rows: {nulls}")
    return rows


def augsep_means() -> pl.DataFrame:
    """Per cell: mean ``tmax_augsep`` over training-season weeks starting in October.

    By October the August–September window has closed. Weather only, no records.
    """
    table = pl.scan_parquet(paths.processed() / "h3r7_week.parquet")
    return (
        table.with_columns(splits.season())
        .filter(
            (pl.col("season") <= splits.LAST_TRAIN_SEASON) & (pl.col("week_start").dt.month() == 10)
        )
        .group_by("cell")
        .agg(pl.col("tmax_augsep").mean().alias("augsep_mean"))
        .collect()
    )


def _report(results: dict) -> str:
    lines = [
        "# Baselines (training seasons, cross-validated)",
        "",
        f"Generated {results['created']} by `rovellons evaluate baselines` (ADR-0015). "
        f"Training seasons ≤ {splits.LAST_TRAIN_SEASON}; no test-season response enters any "
        "fit or metric.",
        "",
    ]
    for scheme, res in results["schemes"].items():
        lines += [f"## {scheme.capitalize()} CV", ""]
        lines += [
            f"AUC and Boyce: mean ± s.d. over folds with ≥ {MIN_FOLD_PRESENCES} presence "
            "cell-weeks.",
            "",
            "| Window | Baseline | Deviance / obs-day (pooled) | AUC (folds) | Boyce (folds) "
            "| Presence cell-weeks | Folds left out |",
            "|---|---|---|---|---|---|---|",
        ]
        for r in res["metrics"]:
            lines.append(
                f"| {r['window']} | {r['baseline']} | {r['deviance']:.4f} "
                f"| {r['auc_mean']:.3f} ± {r['auc_sd']:.3f} "
                f"| {r['boyce_mean']:.2f} ± {r['boyce_sd']:.2f} | {r['presence_cell_weeks']} "
                f"| {r['folds_left_out_of_mean']} |"
            )
        rules = ", ".join(
            f"f{f}: ≥{r['threshold_mm']} mm/{r['window']} d" for f, r in res["rain_rules"].items()
        )
        lines += ["", f"Rain rule per held-out fold: {rules}.", ""]
    return "\n".join(lines) + "\n"


def run() -> dict:
    rows = training_rows()
    results = {"created": datetime.now(UTC).isoformat(timespec="seconds"), "schemes": {}}
    for scheme, (fold_col, names) in SCHEMES.items():
        oof = out_of_fold(rows, fold_col, names)
        rules = {
            int(f): fit_rain_rule(rows.filter(pl.col(fold_col) != f))
            for f in sorted(rows[fold_col].unique())
        }
        results["schemes"][scheme] = {
            "metrics": evaluate(oof, fold_col, names),
            "rain_rules": rules,
            "calibration_sep_dec": {
                name: metrics.calibration(
                    *(
                        oof.filter(pl.col("week_start").dt.month().is_in(PRIMARY_MONTHS))[
                            c
                        ].to_numpy()
                        for c in ("n_pres_obsdays", "n_bg_obsdays", f"pred_{name}")
                    )
                ).to_dicts()
                for name in names
            },
        }
    out_dir = paths.processed()
    (out_dir / "baselines.json").write_text(json.dumps(results, indent=2))
    (out_dir / "baselines.md").write_text(_report(results))
    return {
        scheme: [
            {k: v for k, v in r.items() if k != "folds"}
            for r in res["metrics"]
            if r["window"] == "sep_dec"
        ]
        for scheme, res in results["schemes"].items()
    }
