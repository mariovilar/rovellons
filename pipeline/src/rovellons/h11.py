"""H11: dry wind lowers the next week's share; the moon has no effect (pre-registered 2026-11-09).

M1 refitted on training cell-weeks with effort, weeks starting September–December, plus three
unpenalised linear terms:

    logit p = [M1] + bD dwi_7d + bC cos θ + bS sin θ

- dwi_7d: the week's dry-wind index (``dryness``), the maximum over the 7 days before the week of
  daily max VPD × daily mean wind. H11a: D_a = bD (DWI₉₀ − DWI₁₀), percentiles over the rows.
- θ: the mean lunar phase angle at Thursday 12:00 UTC of the response week (0 new, π full).
  H11b: D_b = logit(full) − logit(new) = −2 bC; 2 bS (first vs last quarter) is reported.

Intervals: bootstrap over weeks (all cells of a week share its weather), M1's penalties fixed.
Rule: ``docs/modeling/hypothesis-tests.md``.
"""

import json
from datetime import date, datetime, timedelta

import numpy as np
import polars as pl

from rovellons import baselines, effects, hypothesis_tests, metrics, models, paths

MONTHS = (9, 10, 11, 12)
N_BOOT, SEED = 2000, 0
MARGIN = 0.223  # logit, odds ratio 1.25
SYNODIC_DAYS = 29.530588861  # mean synodic month [INF]
NEW_MOON_JD = 2451550.09766  # mean new moon of 2000-01-06 (Meeus, ch. 49) [INF]
_JD_UNIX = 2440587.5  # Julian day of 1970-01-01T00:00 UTC
EXTRA = ("dwi_7d", "moon_cos", "moon_sin")
H11_LINEAR = (*models.LINEAR, *EXTRA)


def moon_phase(when: list[datetime] | np.ndarray) -> np.ndarray:
    """Mean lunar phase angle in [0, 2π): 0 at new moon, π at full moon."""
    t = np.asarray(when, dtype="datetime64[s]").astype("int64") / 86400.0 + _JD_UNIX
    return 2 * np.pi * np.mod((t - NEW_MOON_JD) / SYNODIC_DAYS, 1.0)


def rows(base: pl.DataFrame | None = None, dry: pl.DataFrame | None = None) -> pl.DataFrame:
    base = base if base is not None else baselines.training_rows(models.COLUMNS)
    if dry is None:
        dry = pl.read_parquet(paths.processed() / "era5_dryness_week.parquet")
    cp = pl.read_parquet(paths.processed() / "h3r7_cell_point.parquet").select("cell", "point_id")
    df = (
        base.filter(pl.col("week_start").dt.month().is_in(MONTHS))
        .join(cp, on="cell")
        .join(
            dry.select("point_id", "week_start", "dwi_7d", "ep90_7d"), on=["point_id", "week_start"]
        )
    )
    mid = (df["week_start"].cast(pl.Datetime("ms")) + timedelta(days=3, hours=12)).to_numpy()
    theta = moon_phase(mid)
    return df.with_columns(
        pl.Series("moon_cos", np.cos(theta)), pl.Series("moon_sin", np.sin(theta))
    )


def contrasts(beta: np.ndarray, dwi_range: float) -> dict:
    """``beta``: the coefficients of ``EXTRA``."""
    b_d, b_c, b_s = beta
    return {"d_dry": b_d * dwi_range, "d_moon": -2 * b_c, "quarter": 2 * b_s}


def h11a_decision(lo: float, hi: float) -> str:
    """H11a predicts D_a < 0 (a drier, windier week before, a lower share)."""
    if lo > -MARGIN and hi < MARGIN:
        return "not-supported"
    if hi < 0:
        return "supported"
    if lo > 0:
        return "not-supported"
    return "inconclusive"


def h11b_decision(lo: float, hi: float) -> str:
    """H11b states no effect: supported when a relevant effect is excluded both ways."""
    if lo > -MARGIN and hi < MARGIN:
        return "supported"
    if lo > 0 or hi < 0:
        return "not-supported"
    return "inconclusive"


def _fit(df: pl.DataFrame, lam) -> tuple[np.ndarray, np.ndarray]:
    X, y, w = models.expand(df, models.SMOOTH, H11_LINEAR)
    gam = models.gam(lam, n_linear=len(H11_LINEAR)).fit(X, y, weights=w)
    first = len(models.SMOOTH) + 1 + len(models.LINEAR)
    idx = [gam.terms.get_coef_indices(first + j)[0] for j in range(len(EXTRA))]
    return gam.coef_[idx], gam.statistics_["cov"][np.ix_(idx, idx)]


def run(base: pl.DataFrame | None = None, out: str = "h11.json") -> dict:
    df = rows(base)
    lam = models.tuned_lams()
    q10, q90 = (float(df["dwi_7d"].quantile(q)) for q in (0.1, 0.9))
    beta, cov = _fit(df, lam)
    full = contrasts(beta, q90 - q10)
    grads = {
        "d_dry": np.array([q90 - q10, 0, 0]),
        "d_moon": np.array([0, -2.0, 0]),
        "quarter": np.array([0, 0, 2.0]),
    }
    model_based = {
        k: [
            full[k] - effects.Z95 * float(np.sqrt(g @ cov @ g)),
            full[k] + effects.Z95 * float(np.sqrt(g @ cov @ g)),
        ]
        for k, g in grads.items()
    }
    weeks = df["week_start"].to_numpy()
    ids = np.unique(weeks)
    members = {w: np.flatnonzero(weeks == w) for w in ids}
    rng = np.random.default_rng(SEED)
    boot = []
    for _ in range(N_BOOT):
        idx = np.concatenate([members[w] for w in rng.choice(ids, size=len(ids), replace=True)])
        b, _ = _fit(df[idx], lam)
        boot.append(contrasts(b, q90 - q10))
    intervals = {
        k: [float(np.quantile([b[k] for b in boot], q)) for q in (0.025, 0.975)] for k in full
    }
    oof = baselines.out_of_fold(
        df,
        "spatial_fold",
        ["m1_h11", "m1"],
        {
            "m1_h11": models.gam_predictor(lam, models.SMOOTH, H11_LINEAR),
            "m1": models.gam_predictor(lam),
        },
    )
    fold_dev = {m: hypothesis_tests._fold_deviances(oof, m, MONTHS) for m in ("m1_h11", "m1")}
    k, n = oof["n_pres_obsdays"].to_numpy(), oof["n_bg_obsdays"].to_numpy()
    results = {
        "created": date.today().isoformat(),
        "rows": df.height,
        "cells": df["cell"].n_unique(),
        "weeks": len(ids),
        "presence_cell_weeks": int(df["pres"].sum()),
        "dwi_7d_p10_p90": [q10, q90],
        "coefficients": dict(zip(EXTRA, beta.tolist(), strict=True)),
        "estimates": full,
        "intervals_95_week_bootstrap": intervals,
        "intervals_95_model_based": model_based,
        "bootstrap": {"resamples": N_BOOT, "cluster": "week_start"},
        "decision_h11a_dry_wind": h11a_decision(*intervals["d_dry"]),
        "decision_h11b_moon": h11b_decision(*intervals["d_moon"]),
        "spatial_cv_deviance_sep_dec": {
            m: metrics.binomial_deviance(k, n, oof[f"pred_{m}"]) for m in ("m1_h11", "m1")
        },
        "folds_won_by_m1_h11": sum(
            fold_dev["m1_h11"][f] < fold_dev["m1"][f] for f in fold_dev["m1"]
        ),
    }
    (paths.processed() / out).write_text(json.dumps(results, indent=2, default=str))
    return results
