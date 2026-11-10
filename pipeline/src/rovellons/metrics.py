"""Evaluation metrics of ADR-0015 for the binomial share of fungal observer-days.

``y`` = observer-days with a Deliciosi record, ``n`` = fungal observer-days, ``p`` = predicted
share, all per cell-week. Presence (for AUC and Boyce) is ``y > 0``.
"""

import numpy as np
import polars as pl

EPS = 1e-12


def deviance_terms(y: np.ndarray, n: np.ndarray, p: np.ndarray) -> np.ndarray:
    """Binomial deviance of each cell-week (not divided by observer-days)."""
    y, n = np.asarray(y, dtype=float), np.asarray(n, dtype=float)
    p = np.clip(np.asarray(p, dtype=float), EPS, 1 - EPS)
    with np.errstate(divide="ignore", invalid="ignore"):
        hit = np.where(y > 0, y * np.log(y / (n * p)), 0.0)
        miss = np.where(n > y, (n - y) * np.log((n - y) / (n * (1 - p))), 0.0)
    return 2 * (hit + miss)


def binomial_deviance(y: np.ndarray, n: np.ndarray, p: np.ndarray) -> float:
    """Binomial deviance per observer-day (lower is better; 0 for a perfect fit)."""
    return float(deviance_terms(y, n, p).sum() / np.asarray(n, dtype=float).sum())


def _ranks(x: np.ndarray) -> np.ndarray:
    return pl.Series(x).rank("average").to_numpy()


def auc(score: np.ndarray, label: np.ndarray) -> float:
    """Probability that a presence cell-week scores above one without presence (ties count ½)."""
    label = np.asarray(label, dtype=bool)
    n_pos, n_neg = label.sum(), (~label).sum()
    if n_pos == 0 or n_neg == 0:
        return float("nan")
    r = _ranks(np.asarray(score, dtype=float))
    return float((r[label].sum() - n_pos * (n_pos + 1) / 2) / (n_pos * n_neg))


def spearman(a: np.ndarray, b: np.ndarray) -> float:
    ra, rb = _ranks(a), _ranks(b)
    if ra.std() == 0 or rb.std() == 0:
        return float("nan")
    return float(np.corrcoef(ra, rb)[0, 1])


def boyce(
    score_pres: np.ndarray, score_all: np.ndarray, n_windows: int = 101, width: float = 0.1
) -> float:
    """Continuous Boyce index: Spearman correlation between score and predicted/expected ratio.

    Moving windows of ``width`` × score range, centred on ``n_windows`` evenly spaced values.
    Expected = share of all effort cell-weeks in the window; predicted = share of presence
    cell-weeks. Windows without effort cell-weeks are skipped. Undefined (NaN) for fewer than
    three distinct scores: a two-valued rule always correlates ±1.
    """
    score_pres, score_all = np.asarray(score_pres), np.asarray(score_all)
    if np.unique(score_all).size < 3 or len(score_pres) == 0:
        return float("nan")
    lo, hi = score_all.min(), score_all.max()
    half = width * (hi - lo) / 2
    centres = np.linspace(lo + half, hi - half, n_windows)
    pe, kept = [], []
    for c in centres:
        expected = np.mean(np.abs(score_all - c) <= half)
        if expected > 0:
            pe.append(np.mean(np.abs(score_pres - c) <= half) / expected)
            kept.append(c)
    return spearman(np.array(kept), np.array(pe))


def calibration(y: np.ndarray, n: np.ndarray, p: np.ndarray, bins: int = 10) -> pl.DataFrame:
    """Observed vs mean predicted share in ``bins`` groups of ≈equal observer-days, by ``p``.

    Rows with the same ``p`` always share a bin, so bins can be unequal (a constant: one bin).
    """
    df = (
        pl.DataFrame({"y": y, "n": n, "p": p})
        .group_by("p")
        .agg(pl.col("y").sum(), pl.col("n").sum(), pl.len().alias("cell_weeks"))
        .sort("p")
    )
    mid = (df["n"].cum_sum() - df["n"] / 2) / df["n"].sum()  # each group by its midpoint
    bin_of = (mid * bins).floor().clip(0, bins - 1).cast(pl.Int32)
    return (
        df.with_columns(bin_of.alias("bin"))
        .group_by("bin")
        .agg(
            ((pl.col("p") * pl.col("n")).sum() / pl.col("n").sum()).alias("predicted"),
            (pl.col("y").sum() / pl.col("n").sum()).alias("observed"),
            pl.col("n").sum().alias("observer_days"),
            pl.col("cell_weeks").sum(),
        )
        .sort("bin")
    )


def summary(y: np.ndarray, n: np.ndarray, p: np.ndarray) -> dict:
    """All scalar metrics of ADR-0015 for one set of predictions."""
    pres = np.asarray(y) > 0
    return {
        "deviance": binomial_deviance(y, n, p),
        "auc": auc(p, pres),
        "boyce": boyce(np.asarray(p)[pres], p),
        "cell_weeks": int(len(y)),
        "presence_cell_weeks": int(pres.sum()),
    }
