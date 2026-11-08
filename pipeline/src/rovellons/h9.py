"""H9: rovellons are rarer over siliceous than over carbonate rock (pre-registered 2026-11-08).

The complex is described as calcicolous. H5's binomial GLM of the share, weeks starting
September–December, plus the fractions of the cell's coniferous forest over siliceous (S) and
over carbonate (K) lithological groups; mixed and other groups are the reference:

    logit p = [H5 terms] + bS S + bK K

D = bS − bK: the logit difference between a cell whose forest lies wholly over siliceous rock and
one wholly over carbonate rock. Interval: cluster bootstrap over H3 res-5 blocks. Rule:
``docs/modeling/hypothesis-tests.md``. Sensitivity: S and K on M1 with spatial CV
(model-based intervals, too narrow by design).
"""

import json
from datetime import date

import numpy as np
import polars as pl

from rovellons import baselines, effects, h5, hypothesis_tests, metrics, models, paths

MONTHS = (9, 10, 11, 12)
MIN_PX = 1550  # 20 m forest pixels: ≈ 62 ha, as in H6 and H7
N_BOOT, SEED = 2000, 0
MARGIN = 0.223  # logit, odds ratio 1.25
MAX_FAILED = 0.025
TERMS = (*h5.TERMS, "S", "K")
M1_LINEAR = (*models.LINEAR, "S", "K")


def rows(base: pl.DataFrame | None = None, lith: pl.DataFrame | None = None) -> pl.DataFrame:
    """H5's rows, weeks starting September–December, in cells with ≥ ``MIN_PX`` forest pixels."""
    if lith is None:
        lith = pl.read_parquet(paths.processed() / "h3r7_lithology.parquet")
    frac = lith.filter(pl.col("n_px") >= MIN_PX).select(
        "cell", pl.col("frac_siliceous").alias("S"), pl.col("frac_carbonate").alias("K")
    )
    return h5.rows(base).filter(pl.col("week_start").dt.month().is_in(MONTHS)).join(frac, on="cell")


def design(t: np.ndarray, e: np.ndarray, c: np.ndarray, s: np.ndarray, k: np.ndarray) -> np.ndarray:
    """Columns in ``TERMS`` order."""
    return np.column_stack([h5.design(t, e, c), s, k])


def summary(beta: np.ndarray) -> dict:
    b = dict(zip(TERMS, beta, strict=True))
    return {"d": b["S"] - b["K"], "siliceous_vs_mixed": b["S"], "carbonate_vs_mixed": b["K"]}


def h9_decision(lo: float, hi: float) -> str:
    """Pre-registered rule; ``lo``, ``hi``: 95% interval of D (logit). H9 predicts D < 0."""
    if lo > -MARGIN and hi < MARGIN:
        return "not-supported"  # a relevant difference is excluded both ways
    if hi < 0:
        return "supported"
    if lo > 0:
        return "not-supported"  # the opposite direction
    return "inconclusive"


def m1_sensitivity(df: pl.DataFrame) -> dict:
    """D on the M1 base (model-based interval), and spatial-CV deviance against M1."""
    lam = models.tuned_lams()
    X, y, w = models.expand(df, models.SMOOTH, M1_LINEAR)
    gam = models.gam(lam, n_linear=len(M1_LINEAR)).fit(X, y, weights=w)
    first = len(models.SMOOTH) + 1 + len(models.LINEAR)
    idx = [gam.terms.get_coef_indices(first + j)[0] for j in range(2)]  # S, K
    beta, cov = gam.coef_[idx], gam.statistics_["cov"][np.ix_(idx, idx)]
    grad = np.array([1.0, -1.0])
    est, se = float(grad @ beta), float(np.sqrt(grad @ cov @ grad))
    oof = baselines.out_of_fold(
        df,
        "spatial_fold",
        ["m1_h9", "m1"],
        {
            "m1_h9": models.gam_predictor(lam, models.SMOOTH, M1_LINEAR),
            "m1": models.gam_predictor(lam),
        },
    )
    fold_dev = {m: hypothesis_tests._fold_deviances(oof, m, MONTHS) for m in ("m1_h9", "m1")}
    k, n = oof["n_pres_obsdays"].to_numpy(), oof["n_bg_obsdays"].to_numpy()
    return {
        "note": "model-based interval treats observer-days as independent: too narrow",
        "d": {"estimate": est, "lo": est - effects.Z95 * se, "hi": est + effects.Z95 * se},
        "spatial_cv_deviance_sep_dec": {
            m: metrics.binomial_deviance(k, n, oof[f"pred_{m}"]) for m in ("m1_h9", "m1")
        },
        "folds_won_by_m1_h9": sum(fold_dev["m1_h9"][f] < fold_dev["m1"][f] for f in fold_dev["m1"]),
    }


def run(base: pl.DataFrame | None = None, out: str = "h9.json") -> dict:
    base = base if base is not None else baselines.training_rows(models.COLUMNS)
    df = rows(base)
    t, e, c, s, kk = (df[col].to_numpy().astype(float) for col in ("t", "E", "C", "S", "K"))
    k, n = df["n_pres_obsdays"].to_numpy(), df["n_bg_obsdays"].to_numpy()
    X = design(t, e, c, s, kk)
    beta, ok = h5.fit_binomial(X, k, n)
    blocks = df["block"].to_numpy()
    ids = np.unique(blocks)
    members = {b: np.flatnonzero(blocks == b) for b in ids}
    rng = np.random.default_rng(SEED)
    boot, failed = [], 0
    for _ in range(N_BOOT):
        idx = np.concatenate([members[b] for b in rng.choice(ids, size=len(ids), replace=True)])
        bb, conv = h5.fit_binomial(X[idx], k[idx], n[idx], beta0=beta)
        if not conv:
            failed += 1
            continue
        boot.append(summary(bb))
    full = summary(beta)
    intervals = {
        key: [float(np.quantile([b[key] for b in boot], q)) for q in (0.025, 0.975)] for key in full
    }
    valid = bool(ok and failed / N_BOOT <= MAX_FAILED)
    results = {
        "created": date.today().isoformat(),
        "rows": df.height,
        "cells": df["cell"].n_unique(),
        "blocks": len(ids),
        "presence_cell_weeks": int(df["pres"].sum()),
        "converged": ok,
        "coefficients": dict(zip(TERMS, beta.tolist(), strict=True)),
        "estimates": full,
        "intervals_95": intervals,
        "bootstrap": {"resamples": N_BOOT, "not_converged": failed},
        "decision": h9_decision(*intervals["d"]) if valid else "inconclusive",
        "m1_sensitivity": m1_sensitivity(df),
    }
    (paths.processed() / out).write_text(json.dumps(results, indent=2, default=str))
    return results
