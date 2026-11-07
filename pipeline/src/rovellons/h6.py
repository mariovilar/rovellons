"""H6: previous-year forest NDVI adds predictive skill (pre-registered 2026-11-08).

Covariate A of season S: the cell's mean monthly forest-NDVI anomaly over April–October of
calendar year S − 1. A month's anomaly is its mean NDVI minus the cell's mean for that month over
the climatology years. Model M1-H6 = M1 + unpenalised β_A·A, compared with M1 on the same rows
under spatial CV and leave-one-season-out CV (ADR-0008 amendment), weeks starting
September–December. Rule: ``docs/modeling/hypothesis-tests.md``.
"""

import json
import math
from datetime import date

import numpy as np
import polars as pl

from rovellons import baselines, effects, hypothesis_tests, metrics, models, paths, splits

FEATURE_MONTHS = (4, 5, 6, 7, 8, 9, 10)
MIN_MONTHS = 5  # of the 7, for A to be defined
MIN_FOREST_PX = 10  # forest pixels per cell (≈ 62 ha)
FIRST_SEASON = 2001  # its previous year, 2000, is covered from 18 February
CLIM_YEARS = (2000, splits.LAST_TRAIN_SEASON - 1)  # previous years of the training seasons
SCORE_MONTHS = (9, 10, 11, 12)
MARGIN = 0.005  # relative deviance reduction, as in H10b
SPATIAL_WINS = 8  # of 10 folds
SEASON_WIN_SHARE = 2 / 3
H6_LINEAR = (*models.LINEAR, "A")


def anomaly(ndvi_month: pl.DataFrame) -> pl.DataFrame:
    """Per cell and season: A, the number of months it averages, and the cell's forest pixels."""
    kept = ndvi_month.filter(
        (pl.col("n_forest_px") >= MIN_FOREST_PX)
        & (pl.col("n_obs") > 0)
        & pl.col("month").is_in(FEATURE_MONTHS)
    )
    clim = (
        kept.filter(pl.col("year").is_between(*CLIM_YEARS))
        .group_by("cell", "month")
        .agg(pl.col("ndvi_mean").mean().alias("clim"))
    )
    return (
        kept.join(clim, on=["cell", "month"])
        .with_columns((pl.col("ndvi_mean") - pl.col("clim")).alias("anom"))
        .group_by("cell", "year")
        .agg(
            pl.col("anom").mean().alias("A"),
            pl.len().alias("a_months"),
            pl.col("n_forest_px").first(),
        )
        .filter(pl.col("a_months") >= MIN_MONTHS)
        .with_columns((pl.col("year") + 1).cast(pl.Int32).alias("season"))
        .drop("year")
    )


def rows(base: pl.DataFrame | None = None, ndvi_month: pl.DataFrame | None = None) -> pl.DataFrame:
    """Training cell-weeks with effort from ``FIRST_SEASON``, with A defined."""
    base = base if base is not None else baselines.training_rows(models.COLUMNS)
    if ndvi_month is None:
        ndvi_month = pl.read_parquet(paths.processed() / "h3r7_ndvi_month.parquet")
    a = anomaly(ndvi_month)
    return (
        base.with_columns(splits.season().cast(pl.Int32))
        .filter(pl.col("season") >= FIRST_SEASON)
        .join(a.select("cell", "season", "A", "a_months"), on=["cell", "season"])
    )


def cv_verdict(rel: float, wins: int, n_folds: int, need: int) -> str:
    """``beats``, ``ties`` (M1 beats or ties) or ``unclear``; ``rel`` = 1 − D(M1-H6) / D(M1)."""
    if rel >= MARGIN and wins >= need:
        return "beats"
    if rel < MARGIN and wins <= n_folds // 2:
        return "ties"
    return "unclear"


def h6_decision(spatial: str, season: str) -> str:
    if spatial == season == "beats":
        return "supported"
    if season == "ties":
        return "not-supported"
    return "inconclusive"


def season_need(n_seasons: int) -> int:
    return math.ceil(SEASON_WIN_SHARE * n_seasons)


def _score(df: pl.DataFrame, fold_col: str, lam) -> dict:
    predictors = {
        "m1_h6": models.gam_predictor(lam, models.SMOOTH, H6_LINEAR),
        "m1": models.gam_predictor(lam),
    }
    oof = baselines.out_of_fold(df, fold_col, list(predictors), predictors)
    sub = oof.filter(pl.col("week_start").dt.month().is_in(SCORE_MONTHS))
    k, n = sub["n_pres_obsdays"].to_numpy(), sub["n_bg_obsdays"].to_numpy()
    dev = {m: metrics.binomial_deviance(k, n, sub[f"pred_{m}"]) for m in predictors}
    fold_dev = {
        m: hypothesis_tests._fold_deviances(oof, m, SCORE_MONTHS, fold_col) for m in predictors
    }
    folds = sorted(fold_dev["m1"])
    wins = sum(fold_dev["m1_h6"][f] < fold_dev["m1"][f] for f in folds)
    return {
        "deviance_sep_dec": dev,
        "relative_reduction": 1 - dev["m1_h6"] / dev["m1"],
        "folds": len(folds),
        "folds_won_by_m1_h6": wins,
        "per_fold": {str(f): {m: fold_dev[m][f] for m in predictors} for f in folds},
    }


def _coefficient(df: pl.DataFrame, lam, sd: float) -> dict:
    """β_A on all rows, and the logit contrast of +1 s.d. of A (model-based interval)."""
    X, y, w = models.expand(df, models.SMOOTH, H6_LINEAR)
    gam = models.gam(lam, n_linear=len(H6_LINEAR)).fit(X, y, weights=w)
    term = len(models.SMOOTH) + 1 + len(models.LINEAR)  # smooths, tensor, M1's linears
    i = gam.terms.get_coef_indices(term)[0]
    beta, se = float(gam.coef_[i]), float(np.sqrt(gam.statistics_["cov"][i, i]))
    return {
        "beta_A": beta,
        "per_sd": {
            "estimate": beta * sd,
            "lo": (beta - effects.Z95 * se) * sd,
            "hi": (beta + effects.Z95 * se) * sd,
        },
        "note": "model-based interval treats observer-days as independent: too narrow",
    }


def run(base: pl.DataFrame | None = None, out: str = "h6.json") -> dict:
    df = rows(base)
    lam = models.tuned_lams()
    spatial = _score(df, "spatial_fold", lam)
    season = _score(df, "season", lam)
    v_spatial = cv_verdict(
        spatial["relative_reduction"], spatial["folds_won_by_m1_h6"], spatial["folds"], SPATIAL_WINS
    )
    v_season = cv_verdict(
        season["relative_reduction"],
        season["folds_won_by_m1_h6"],
        season["folds"],
        season_need(season["folds"]),
    )
    cells = df.select("cell", "season", "A").unique(["cell", "season"])
    sd = float(cells["A"].std())
    results = {
        "created": date.today().isoformat(),
        "rows": df.height,
        "cells": df["cell"].n_unique(),
        "seasons": sorted(df["season"].unique().to_list()),
        "presence_cell_weeks": int(df["pres"].sum()),
        "A_sd_over_cell_seasons": sd,
        "spatial_cv": spatial | {"verdict": v_spatial, "wins_needed": SPATIAL_WINS},
        "season_cv": season | {"verdict": v_season, "wins_needed": season_need(season["folds"])},
        "decision": h6_decision(v_spatial, v_season),
        "coefficient": _coefficient(df, lam, sd),
    }
    (paths.processed() / out).write_text(json.dumps(results, indent=2, default=str))
    return results
