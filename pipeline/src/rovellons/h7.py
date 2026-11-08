"""H7: rovellons favour more open stands than fungi as a whole (pre-registered 2026-11-08).

If the basal-area optimum of *Lactarius* (≈10 m²/ha) lies below that of all fungi (≈19 m²/ha,
Bonet et al. 2008, same plots), the share of rovellons among fungal records falls as basal area
rises. H5's binomial GLM of the share, weeks starting September–December, plus the cell's mean
coniferous-forest basal area G (m²/ha):

    logit p = [H5 terms] + b1 ln G + b2 G

D = logit p(G₉₀) − logit p(G₁₀) = b1 ln(G₉₀/G₁₀) + b2 (G₉₀ − G₁₀), percentiles over the distinct
cells of the rows. Interval: cluster bootstrap over H3 res-5 blocks. Rule:
``docs/modeling/hypothesis-tests.md``. Sensitivities: seasons 2012–2022 (closer to the 2016–2017
map), and ln G + G on M1 with spatial CV (model-based intervals, too narrow by design).
"""

import json
from datetime import date

import numpy as np
import polars as pl

from rovellons import baselines, effects, h5, hypothesis_tests, metrics, models, paths, splits

MONTHS = (9, 10, 11, 12)
MIN_PX = 1550  # 20 m forest pixels with a value: ≈ 62 ha, the forest area H6 required
N_BOOT, SEED = 2000, 0
MARGIN = 0.223  # logit, odds ratio 1.25
MAX_FAILED = 0.025
RECENT_FROM = 2012  # sensitivity: seasons 2012–2022
QUANTILES = (0.1, 0.25, 0.5, 0.75, 0.9)
TERMS = (*h5.TERMS, "lnG", "G")
M1_LINEAR = (*models.LINEAR, "lnG", "G")


def rows(base: pl.DataFrame | None = None, ba: pl.DataFrame | None = None) -> pl.DataFrame:
    """H5's rows, weeks starting September–December, in cells with ≥ ``MIN_PX`` pixels."""
    if ba is None:
        ba = pl.read_parquet(paths.processed() / "h3r7_basal_area.parquet")
    g = ba.filter(pl.col("n_px") >= MIN_PX).select("cell", pl.col("g_mean").alias("G"))
    return (
        h5.rows(base)
        .filter(pl.col("week_start").dt.month().is_in(MONTHS))
        .join(g, on="cell")
        .with_columns(pl.col("G").log().alias("lnG"), splits.season().cast(pl.Int32))
    )


def design(t: np.ndarray, e: np.ndarray, c: np.ndarray, g: np.ndarray) -> np.ndarray:
    """Columns in ``TERMS`` order."""
    return np.column_stack([h5.design(t, e, c), np.log(g), g])


def contrast(beta: np.ndarray, g_from: float, g_to: float) -> float:
    """Logit change of the share from basal area ``g_from`` to ``g_to``."""
    b = dict(zip(TERMS, beta, strict=True))
    return b["lnG"] * np.log(g_to / g_from) + b["G"] * (g_to - g_from)


def summary(beta: np.ndarray, gq: dict[float, float]) -> dict:
    out = {"d": contrast(beta, gq[0.1], gq[0.9])}
    out |= {f"vs_median_p{int(100 * q)}": contrast(beta, gq[0.5], gq[q]) for q in QUANTILES}
    return out


def h7_decision(lo: float, hi: float) -> str:
    """Pre-registered rule; ``lo``, ``hi``: 95% interval of D (logit). H7 predicts D < 0."""
    if lo > -MARGIN and hi < MARGIN:
        return "not-supported"  # a relevant change is excluded both ways
    if hi < 0:
        return "supported"
    if lo > 0:
        return "not-supported"  # the opposite direction
    return "inconclusive"


def bootstrap(df: pl.DataFrame, gq: dict[float, float]) -> dict:
    t, e, c, g = (df[k].to_numpy().astype(float) for k in ("t", "E", "C", "G"))
    k, n = df["n_pres_obsdays"].to_numpy(), df["n_bg_obsdays"].to_numpy()
    X = design(t, e, c, g)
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
        boot.append(summary(bb, gq))
    full = summary(beta, gq)
    intervals = {
        key: [float(np.quantile([s[key] for s in boot], q)) for q in (0.025, 0.975)] for key in full
    }
    return {
        "rows": df.height,
        "cells": df["cell"].n_unique(),
        "blocks": len(ids),
        "presence_cell_weeks": int(df["pres"].sum()),
        "converged": ok,
        "coefficients": dict(zip(TERMS, beta.tolist(), strict=True)),
        "estimates": full,
        "intervals_95": intervals,
        "bootstrap": {"resamples": N_BOOT, "not_converged": failed},
        "valid": bool(ok and failed / N_BOOT <= MAX_FAILED),
    }


def m1_sensitivity(df: pl.DataFrame, gq: dict[float, float]) -> dict:
    """D on the M1 base (model-based interval), and spatial-CV deviance against M1."""
    lam = models.tuned_lams()
    X, y, w = models.expand(df, models.SMOOTH, M1_LINEAR)
    gam = models.gam(lam, n_linear=len(M1_LINEAR)).fit(X, y, weights=w)
    first = len(models.SMOOTH) + 1 + len(models.LINEAR)
    idx = [gam.terms.get_coef_indices(first + j)[0] for j in range(2)]  # ln G, G
    beta, cov = gam.coef_[idx], gam.statistics_["cov"][np.ix_(idx, idx)]
    grad = np.array([np.log(gq[0.9] / gq[0.1]), gq[0.9] - gq[0.1]])
    est, se = float(grad @ beta), float(np.sqrt(grad @ cov @ grad))
    oof = baselines.out_of_fold(
        df,
        "spatial_fold",
        ["m1_h7", "m1"],
        {
            "m1_h7": models.gam_predictor(lam, models.SMOOTH, M1_LINEAR),
            "m1": models.gam_predictor(lam),
        },
    )
    fold_dev = {m: hypothesis_tests._fold_deviances(oof, m, MONTHS) for m in ("m1_h7", "m1")}
    k, n = oof["n_pres_obsdays"].to_numpy(), oof["n_bg_obsdays"].to_numpy()
    return {
        "note": "model-based interval treats observer-days as independent: too narrow",
        "d": {"estimate": est, "lo": est - effects.Z95 * se, "hi": est + effects.Z95 * se},
        "spatial_cv_deviance_sep_dec": {
            m: metrics.binomial_deviance(k, n, oof[f"pred_{m}"]) for m in ("m1_h7", "m1")
        },
        "folds_won_by_m1_h7": sum(fold_dev["m1_h7"][f] < fold_dev["m1"][f] for f in fold_dev["m1"]),
    }


def run(base: pl.DataFrame | None = None, out: str = "h7.json") -> dict:
    base = base if base is not None else baselines.training_rows(models.COLUMNS)
    df = rows(base)
    cells = df.unique("cell")
    gq = {q: float(cells["G"].quantile(q)) for q in QUANTILES}
    main = bootstrap(df, gq)
    lo, hi = main["intervals_95"]["d"]
    decision = h7_decision(lo, hi) if main["valid"] else "inconclusive"
    recent = bootstrap(df.filter(pl.col("season") >= RECENT_FROM), gq)
    results = {
        "created": date.today().isoformat(),
        "G_percentiles_m2_ha": {f"p{int(100 * q)}": v for q, v in gq.items()},
        "main": main,
        "decision": decision,
        "sensitivity_seasons_2012_2022": recent
        | {"decision_if_rule_applied": h7_decision(*recent["intervals_95"]["d"])},
        "m1_sensitivity": m1_sensitivity(df, gq),
    }
    (paths.processed() / out).write_text(json.dumps(results, indent=2, default=str))
    return results
