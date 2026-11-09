"""H12: summer soil-stress days lower the following autumn's share (pre-registered 2026-11-09).

M1 refitted on training cell-weeks with effort, weeks starting September–December, plus one
unpenalised linear term, the stress days of the summer just before (``soil``):

    logit p = [M1] + bD stress_days

D = bD (SD₉₀ − SD₁₀), percentiles over the rows. Interval: bootstrap over seasons (all cells of a
season share its summer), M1's penalties fixed. Rule: ``docs/modeling/hypothesis-tests.md``.
"""

import json
from datetime import date

import numpy as np
import polars as pl

from rovellons import baselines, effects, hypothesis_tests, metrics, models, paths, splits

MONTHS = (9, 10, 11, 12)
N_BOOT, SEED = 2000, 0
MARGIN = 0.223  # logit, odds ratio 1.25
H12_LINEAR = (*models.LINEAR, "stress_days")


def rows(base: pl.DataFrame | None = None, stress: pl.DataFrame | None = None) -> pl.DataFrame:
    base = base if base is not None else baselines.training_rows(models.COLUMNS)
    if stress is None:
        stress = pl.read_parquet(paths.processed() / "era5_soil_stress.parquet")
    cp = pl.read_parquet(paths.processed() / "h3r7_cell_point.parquet").select("cell", "point_id")
    return (
        base.filter(pl.col("week_start").dt.month().is_in(MONTHS))
        .with_columns(splits.season().cast(pl.Int32))
        .join(cp, on="cell")
        .join(
            stress.select("point_id", "season", pl.col("stress_days").cast(pl.Float64)),
            on=["point_id", "season"],
        )
    )


def h12_decision(lo: float, hi: float) -> str:
    """H12 predicts D < 0 (more stress days, a lower autumn share)."""
    if lo > -MARGIN and hi < MARGIN:
        return "not-supported"
    if hi < 0:
        return "supported"
    if lo > 0:
        return "not-supported"
    return "inconclusive"


def _fit(df: pl.DataFrame, lam) -> tuple[float, float]:
    X, y, w = models.expand(df, models.SMOOTH, H12_LINEAR)
    gam = models.gam(lam, n_linear=len(H12_LINEAR)).fit(X, y, weights=w)
    i = gam.terms.get_coef_indices(len(models.SMOOTH) + 1 + len(models.LINEAR))[0]
    return float(gam.coef_[i]), float(gam.statistics_["cov"][i, i])


def run(base: pl.DataFrame | None = None, out: str = "h12.json") -> dict:
    df = rows(base)
    lam = models.tuned_lams()
    q10, q90 = (float(df["stress_days"].quantile(q)) for q in (0.1, 0.9))
    span = q90 - q10
    beta, var = _fit(df, lam)
    d = beta * span
    se = float(np.sqrt(var)) * span
    seasons = df["season"].to_numpy()
    ids = np.unique(seasons)
    members = {s: np.flatnonzero(seasons == s) for s in ids}
    rng = np.random.default_rng(SEED)
    boot = []
    for _ in range(N_BOOT):
        idx = np.concatenate([members[s] for s in rng.choice(ids, size=len(ids), replace=True)])
        boot.append(_fit(df[idx], lam)[0] * span)
    lo, hi = (float(np.quantile(boot, q)) for q in (0.025, 0.975))
    oof = baselines.out_of_fold(
        df,
        "spatial_fold",
        ["m1_h12", "m1"],
        {
            "m1_h12": models.gam_predictor(lam, models.SMOOTH, H12_LINEAR),
            "m1": models.gam_predictor(lam),
        },
    )
    fold_dev = {m: hypothesis_tests._fold_deviances(oof, m, MONTHS) for m in ("m1_h12", "m1")}
    k, n = oof["n_pres_obsdays"].to_numpy(), oof["n_bg_obsdays"].to_numpy()
    results = {
        "created": date.today().isoformat(),
        "rows": df.height,
        "cells": df["cell"].n_unique(),
        "seasons": sorted(ids.tolist()),
        "presence_cell_weeks": int(df["pres"].sum()),
        "stress_days_p10_p90": [q10, q90],
        "beta_per_day": beta,
        "d": d,
        "interval_95_season_bootstrap": [lo, hi],
        "interval_95_model_based": [d - effects.Z95 * se, d + effects.Z95 * se],
        "bootstrap": {"resamples": N_BOOT, "cluster": "season"},
        "decision": h12_decision(lo, hi),
        "spatial_cv_deviance_sep_dec": {
            m: metrics.binomial_deviance(k, n, oof[f"pred_{m}"]) for m in ("m1_h12", "m1")
        },
        "folds_won_by_m1_h12": sum(
            fold_dev["m1_h12"][f] < fold_dev["m1"][f] for f in fold_dev["m1"]
        ),
    }
    (paths.processed() / out).write_text(json.dumps(results, indent=2, default=str))
    return results
