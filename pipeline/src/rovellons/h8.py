"""H8: the north-facing effect depends on altitude or month (pre-registered 2026-11-06).

H5's binomial GLM of the share, on weeks starting September–December, plus the cell's
``north_balance`` N and its interactions with elevation E (km) and season week t:

    logit p = [H5 terms] + bN N + bNE N·E + bNt N·(t − T0)

The north contrast ν(E, t) = ΔN·(bN + bNE·E + bNt·(t − T0)) is the logit change from the 10th to
the 90th percentile of N. H8a: D_E = ν(E₉₀) − ν(E₁₀); H8b: D_t = ν(t_late) − ν(t_early).
Intervals: cluster bootstrap over H3 res-5 blocks. Rule: ``docs/modeling/hypothesis-tests.md``.
A sensitivity refits the interactions on M1 (model-based intervals, too narrow by design).
"""

import json
from datetime import date

import numpy as np
import polars as pl

from rovellons import baselines, effects, h5, hypothesis_tests, metrics, models, paths

MONTHS = (9, 10, 11, 12)
N_BOOT, SEED = 2000, 0
MARGIN = 0.223  # logit, odds ratio 1.25
MAX_FAILED = 0.025  # share of non-converged resamples above which both parts are inconclusive
T_EARLY, T_LATE = 45 / 7, 106 / 7  # Mondays ≈ 15 September and ≈ 15 November
T_MID = (T_EARLY + T_LATE) / 2  # ≈ 15 October
TERMS = (*h5.TERMS, "N", "NE", "Nt")
M1_LINEAR = (*models.LINEAR, "E", "N", "N_x_E", "N_x_t")


def rows(base: pl.DataFrame | None = None) -> pl.DataFrame:
    """H5's rows restricted to weeks starting September–December, with N."""
    elev = pl.read_parquet(paths.processed() / "h3r7_elevation.parquet")
    return (
        h5.rows(base)
        .filter(pl.col("week_start").dt.month().is_in(MONTHS))
        .join(elev.select("cell", pl.col("north_balance").alias("N")), on="cell")
        .with_columns(
            (pl.col("N") * pl.col("E")).alias("N_x_E"),
            (pl.col("N") * (pl.col("t") - h5.T0)).alias("N_x_t"),
        )
    )


def design(t: np.ndarray, e: np.ndarray, c: np.ndarray, n: np.ndarray) -> np.ndarray:
    """Columns in ``TERMS`` order."""
    return np.column_stack([h5.design(t, e, c), n, n * e, n * (t - h5.T0)])


def north_contrast(beta: np.ndarray, dn: float, e: float, t: float) -> float:
    """ν(E, t): logit change from the 10th to the 90th percentile of N (``dn`` apart)."""
    b = dict(zip(TERMS, beta, strict=True))
    return dn * (b["N"] + b["NE"] * e + b["Nt"] * (t - h5.T0))


def summary(beta: np.ndarray, dn: float, e_lo: float, e_hi: float, e_mid: float) -> dict:
    def nu(e: float, t: float) -> float:
        return north_contrast(beta, dn, e, t)

    return {
        "d_elevation": nu(e_hi, T_MID) - nu(e_lo, T_MID),
        "d_season": nu(e_mid, T_LATE) - nu(e_mid, T_EARLY),
        "nu_mid": nu(e_mid, T_MID),
        "nu_low_early": nu(e_lo, T_EARLY),
        "nu_low_late": nu(e_lo, T_LATE),
        "nu_high_early": nu(e_hi, T_EARLY),
        "nu_high_late": nu(e_hi, T_LATE),
    }


def part_decision(lo: float, hi: float) -> str:
    """Pre-registered rule for H8a or H8b; ``lo``, ``hi``: 95% interval of D (logit)."""
    if lo > -MARGIN and hi < MARGIN:
        return "not-supported"
    if lo > 0 or hi < 0:
        return "supported"
    return "inconclusive"


def h8_decision(a: str, b: str) -> str:
    if "supported" in (a, b):
        return "supported"
    if a == b == "not-supported":
        return "not-supported"
    return "inconclusive"


def m1_sensitivity(df: pl.DataFrame, dn: float, e_lo: float, e_hi: float) -> dict:
    """D_E and D_t on the M1 base (model-based intervals), and spatial-CV deviance vs M1."""
    lam = models.tuned_lams()
    X, y, w = models.expand(df, models.SMOOTH, M1_LINEAR)
    gam = models.gam(lam, n_linear=len(M1_LINEAR)).fit(X, y, weights=w)
    first = len(models.SMOOTH) + 1 + len(models.LINEAR) + 1  # skip E
    idx = [gam.terms.get_coef_indices(first + j)[0] for j in range(3)]  # N, N·E, N·t
    beta, cov = gam.coef_[idx], gam.statistics_["cov"][np.ix_(idx, idx)]

    def combo(g: np.ndarray) -> dict:
        est, se = float(g @ beta), float(np.sqrt(g @ cov @ g))
        return {"estimate": est, "lo": est - effects.Z95 * se, "hi": est + effects.Z95 * se}

    oof = baselines.out_of_fold(
        df,
        "spatial_fold",
        ["m1_h8", "m1"],
        {
            "m1_h8": models.gam_predictor(lam, models.SMOOTH, M1_LINEAR),
            "m1": models.gam_predictor(lam),
        },
    )
    fold_dev = {n: hypothesis_tests._fold_deviances(oof, n, MONTHS) for n in ("m1_h8", "m1")}
    k, n = oof["n_pres_obsdays"].to_numpy(), oof["n_bg_obsdays"].to_numpy()
    return {
        "note": "model-based intervals treat observer-days as independent: too narrow",
        "d_elevation": combo(dn * np.array([0.0, e_hi - e_lo, 0.0])),
        "d_season": combo(dn * np.array([0.0, 0.0, T_LATE - T_EARLY])),
        "spatial_cv_deviance_sep_dec": {
            name: metrics.binomial_deviance(k, n, oof[f"pred_{name}"]) for name in ("m1_h8", "m1")
        },
        "folds_won_by_m1_h8": sum(fold_dev["m1_h8"][f] < fold_dev["m1"][f] for f in fold_dev["m1"]),
    }


def run(base: pl.DataFrame | None = None, out: str = "h8.json") -> dict:
    base = base if base is not None else baselines.training_rows(models.COLUMNS)
    df = rows(base)
    t, e, c, nb = (df[k].to_numpy().astype(float) for k in ("t", "E", "C", "N"))
    k, n = df["n_pres_obsdays"].to_numpy(), df["n_bg_obsdays"].to_numpy()
    X = design(t, e, c, nb)
    beta, ok = h5.fit_binomial(X, k, n)
    cells = df.select("cell", "E", "N").unique("cell")
    n_lo, n_hi = float(cells["N"].quantile(0.1)), float(cells["N"].quantile(0.9))
    e_lo, e_mid, e_hi = (float(cells["E"].quantile(q)) for q in (0.1, 0.5, 0.9))
    dn = n_hi - n_lo
    full = summary(beta, dn, e_lo, e_hi, e_mid)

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
        boot.append(summary(bb, dn, e_lo, e_hi, e_mid))

    def ci(key: str) -> list[float]:
        vals = np.array([s[key] for s in boot])
        return [float(np.quantile(vals, 0.025)), float(np.quantile(vals, 0.975))]

    intervals = {key: ci(key) for key in full}
    if failed / N_BOOT > MAX_FAILED or not ok:
        part_a = part_b = "inconclusive"
    else:
        part_a = part_decision(*intervals["d_elevation"])
        part_b = part_decision(*intervals["d_season"])
    results = {
        "created": date.today().isoformat(),
        "rows": df.height,
        "cells": cells.height,
        "blocks": len(ids),
        "presence_cell_weeks": int(df["pres"].sum()),
        "converged": ok,
        "coefficients": dict(zip(TERMS, beta.tolist(), strict=True)),
        "percentiles": {
            "N_p10": n_lo,
            "N_p90": n_hi,
            "E_km_p10": e_lo,
            "E_km_p50": e_mid,
            "E_km_p90": e_hi,
        },
        "estimates": full,
        "intervals_95": intervals,
        "bootstrap": {"resamples": N_BOOT, "not_converged": failed},
        "decision_h8a_elevation": part_a,
        "decision_h8b_season": part_b,
        "decision": h8_decision(part_a, part_b),
        "m1_sensitivity": m1_sensitivity(df, dn, e_lo, e_hi),
    }
    (paths.processed() / out).write_text(json.dumps(results, indent=2, default=str))
    return results
