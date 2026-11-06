"""H5: the season peaks later at low, coastal sites (pre-registered 2026-11-06).

Binomial GLM of the share (``n_pres_obsdays`` of ``n_bg_obsdays``) with a hump in season week t
whose peak moves with elevation E (km) and distance to the coast C (100 km):

    logit p = b0 + b1 t + b2 t² + bE E + bC C + bEE E² + bCC C² + bEC E·C + gE t·E + gC t·C

Peak μ(E, C) = −(b1 + gE·E + gC·C) / (2·b2) when b2 < 0. Δ = μ(low coastal) − μ(high inland), the
profiles being the 10th and 90th percentiles of E and C over the distinct cells. Interval: cluster
bootstrap over H3 res-5 blocks. Rule and cautions: ``docs/modeling/hypothesis-tests.md``.
"""

import json
from datetime import date

import numpy as np
import polars as pl

from rovellons import baselines, paths

SEASON_MONTHS = (8, 9, 10, 11, 12, 1)  # weeks whose Monday falls 1 August – 31 January
N_BOOT, SEED = 2000, 0
MARGIN_WEEKS = 1.0
MAX_NO_HUMP = 0.025  # share of resamples with b2 ≥ 0 above which the peak is not placed
T0 = 10.0  # centring of t inside the fit, for conditioning only
TERMS = ("1", "t", "t2", "E", "C", "E2", "C2", "EC", "tE", "tC")
COLUMNS = ["cell", "week_start", "pres", "n_pres_obsdays", "n_bg_obsdays"]


def season_week(week_start: pl.Expr) -> pl.Expr:
    """Weeks from 1 August of the week's season to its Monday."""
    year = week_start.dt.year() - (week_start.dt.month() < 8).cast(pl.Int32)
    start = pl.date(year, 8, 1)
    return (week_start - start).dt.total_days() / 7


def rows(base: pl.DataFrame | None = None) -> pl.DataFrame:
    """Training cell-weeks with effort, weeks of 1 August – 31 January, with t, E, C, block."""
    base = base if base is not None else baselines.training_rows(COLUMNS)
    elev = pl.read_parquet(paths.processed() / "h3r7_elevation.parquet")
    folds = pl.read_parquet(paths.processed() / "h3r7_folds.parquet").select("cell", "block")
    return (
        base.filter(pl.col("week_start").dt.month().is_in(SEASON_MONTHS))
        .join(elev.select("cell", "elev_mean_m", "coast_km"), on="cell")
        .join(folds.unique("cell"), on="cell", how="left")
        .with_columns(
            season_week(pl.col("week_start")).alias("t"),
            (pl.col("elev_mean_m") / 1000).alias("E"),
            (pl.col("coast_km") / 100).alias("C"),
        )
    )


def design(t: np.ndarray, e: np.ndarray, c: np.ndarray) -> np.ndarray:
    """Columns in ``TERMS`` order; t is centred at ``T0``."""
    tc = t - T0
    return np.column_stack([np.ones_like(t), tc, tc**2, e, c, e**2, c**2, e * c, tc * e, tc * c])


def fit_binomial(
    X: np.ndarray, k: np.ndarray, n: np.ndarray, beta0: np.ndarray | None = None, iters: int = 50
) -> tuple[np.ndarray, bool]:
    """Unpenalised binomial GLM (logit) by IRLS; ``k`` successes of ``n``. Returns β, converged."""
    keep = n > 0
    X, k, n = X[keep], k[keep].astype(float), n[keep].astype(float)
    beta = np.zeros(X.shape[1]) if beta0 is None else beta0.copy()
    for _ in range(iters):
        eta = np.clip(X @ beta, -30, 30)
        p = 1 / (1 + np.exp(-eta))
        w = n * p * (1 - p)
        z = eta + (k - n * p) / np.maximum(w, 1e-12)
        xtw = X.T * w
        try:
            new = np.linalg.solve(xtw @ X, xtw @ z)
        except np.linalg.LinAlgError:
            return beta, False
        if np.max(np.abs(new - beta)) < 1e-8:
            return new, True
        beta = new
    return beta, False


def peak(beta: np.ndarray, e: float, c: float) -> float:
    """Peak week μ(E, C), in weeks from 1 August."""
    b = dict(zip(TERMS, beta, strict=True))
    return T0 - (b["t"] + b["tE"] * e + b["tC"] * c) / (2 * b["t2"])


def summary(beta: np.ndarray, lo: tuple[float, float], hi: tuple[float, float]) -> dict:
    b = dict(zip(TERMS, beta, strict=True))
    return {
        "b2": b["t2"],
        "peak_low_coastal": peak(beta, *lo),
        "peak_high_inland": peak(beta, *hi),
        "delta": peak(beta, *lo) - peak(beta, *hi),
        "shift_per_km_elevation": -b["tE"] / (2 * b["t2"]),
        "shift_per_100km_from_coast": -b["tC"] / (2 * b["t2"]),
    }


def h5_decision(b2: float, share_no_hump: float, lo: float, hi: float) -> str:
    """Pre-registered H5 rule; ``lo``, ``hi``: 95% bootstrap interval of Δ (weeks)."""
    if b2 >= 0 or share_no_hump > MAX_NO_HUMP:
        return "inconclusive"
    if hi < MARGIN_WEEKS:
        return "not-supported"
    if lo > 0:
        return "supported"
    return "inconclusive"


def by_elevation_tercile(df: pl.DataFrame) -> list[dict]:
    """Weighted mean season week of presences and of fungal effort, by elevation tercile."""
    cells = df.select("cell", "E").unique("cell")
    q1, q2 = cells["E"].quantile(1 / 3), cells["E"].quantile(2 / 3)
    tercile = pl.when(pl.col("E") <= q1).then(1).when(pl.col("E") <= q2).then(2).otherwise(3)
    w_p, w_b = pl.col("n_pres_obsdays"), pl.col("n_bg_obsdays")
    return (
        df.with_columns(tercile.alias("tercile"))
        .group_by("tercile")
        .agg(
            pl.col("E").max().alias("E_max_km"),
            ((pl.col("t") * w_p).sum() / w_p.sum()).alias("presence_week"),
            ((pl.col("t") * w_b).sum() / w_b.sum()).alias("effort_week"),
            pl.col("pres").sum().alias("presence_cell_weeks"),
            pl.len().alias("effort_cell_weeks"),
        )
        .sort("tercile")
        .to_dicts()
    )


def run(base: pl.DataFrame | None = None, out: str = "h5.json") -> dict:
    df = rows(base)
    t, e, c = (df[k].to_numpy().astype(float) for k in ("t", "E", "C"))
    k, n = df["n_pres_obsdays"].to_numpy(), df["n_bg_obsdays"].to_numpy()
    X = design(t, e, c)
    beta, ok = fit_binomial(X, k, n)
    cells = df.select("cell", "E", "C").unique("cell")
    lo = (float(cells["E"].quantile(0.1)), float(cells["C"].quantile(0.1)))
    hi = (float(cells["E"].quantile(0.9)), float(cells["C"].quantile(0.9)))
    full = summary(beta, lo, hi)

    blocks = df["block"].to_numpy()
    ids = np.unique(blocks)
    members = {b: np.flatnonzero(blocks == b) for b in ids}
    rng = np.random.default_rng(SEED)
    boot, no_hump, failed = [], 0, 0
    for _ in range(N_BOOT):
        idx = np.concatenate([members[b] for b in rng.choice(ids, size=len(ids), replace=True)])
        bb, conv = fit_binomial(X[idx], k[idx], n[idx], beta0=beta)
        if not conv:
            failed += 1
            continue
        s = summary(bb, lo, hi)
        if s["b2"] >= 0:
            no_hump += 1
            continue
        boot.append(s)
    share_no_hump = no_hump / (N_BOOT - failed) if failed < N_BOOT else 1.0

    def ci(key: str) -> list[float]:
        vals = np.array([s[key] for s in boot])
        return [float(np.quantile(vals, 0.025)), float(np.quantile(vals, 0.975))]

    keys = ("delta", "peak_low_coastal", "peak_high_inland")
    intervals = {key: ci(key) for key in (*keys, "shift_per_km_elevation",
                                          "shift_per_100km_from_coast")}  # fmt: skip
    d_lo, d_hi = intervals["delta"]
    results = {
        "created": date.today().isoformat(),
        "rows": df.height,
        "cells": cells.height,
        "blocks": len(ids),
        "presence_cell_weeks": int(df["pres"].sum()),
        "converged": ok,
        "coefficients": dict(zip(TERMS, beta.tolist(), strict=True)),
        "profiles": {
            "low_coastal": {"E_km": lo[0], "C_100km": lo[1]},
            "high_inland": {"E_km": hi[0], "C_100km": hi[1]},
        },  # fmt: skip
        "estimates": full,
        "intervals_95": intervals,
        "bootstrap": {
            "resamples": N_BOOT,
            "not_converged": failed,
            "no_hump": no_hump,
            "share_no_hump": share_no_hump,
        },  # fmt: skip
        "by_elevation_tercile": by_elevation_tercile(df),
        "decision": h5_decision(full["b2"], share_no_hump, d_lo, d_hi),
    }
    (paths.processed() / out).write_text(json.dumps(results, indent=2, default=str))
    return results
