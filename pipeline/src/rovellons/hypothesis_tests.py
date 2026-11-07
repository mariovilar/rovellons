"""Hypothesis tests nested on M1: H1 (rain lag), H2 (spread rain), H3 (rain form), H4 (autumn
temperature × climate) and H14 (September threshold).

Specifications and decision rules are pre-registered in docs/modeling/hypothesis-tests.md; this
module implements them as written. Training seasons only.
"""

import json
from datetime import UTC, datetime

import numpy as np
import polars as pl

from rovellons import baselines, effects, metrics, models, paths, splits

LAG_BLOCKS = ["p_7d", "p_d8_14", "p_d15_21", "p_d22_28", "p_d29_35"]
H1_SMOOTH = [*LAG_BLOCKS, *models.SMOOTH]  # lag blocks replace the 28-day rain terms
H1_SUPPORT_BLOCKS = ("p_d8_14", "p_d15_21")
H14_MONTHS = (10, 11, 12)  # September has closed
H14_BREAKPOINTS = tuple(range(20, 210, 10))  # mm
H14_PRESET_MM = 70  # literature midpoint, for the untuned CV comparison
H14_LINEAR = (*models.LINEAR, "sep_step")  # M1 plus the step
CHI2_1_95 = 3.841459
H3A_FORMS = {"linear": ("p_28d",), "log": ("log1p_p_28d",), "hump": models.RAIN}
H3A_WINS = 8  # of 10 spatial folds: one-sided sign test p ≈ 0.055
H3B_MONTHS = (11, 12)  # October has closed
H3B_OPTIMUM_BAND = (75.0, 175.0)  # Karavani et al. 2018 optimum ≈125 mm ± 50 [INF]
H3B_MAX_WIDTH = 150.0  # mm, widest acceptable interval for the optimum
H3B_FAR, H3B_NEAR = 220.0, 125.0  # mm, contrast beyond the claimed optimum
H3B_MIN_PRESENCES = 30
H2_MARGIN = 0.223  # logit of an odds ratio of 1.25, the practical margin
# H4, fixed in the pre-registration of 2026-11-06 from the predictors (not the response).
H4_MONTHS = (10, 11, 12)
H4_SD = 1.3  # K, s.d. of the autumn Tmax anomaly
H4_CLIM_MID, H4_CLIM_COLD, H4_CLIM_WARM = 21.32, 17.52, 22.60  # °C, clim_tmax p50 / p10 / p90
H4_MARGIN = 0.223  # logit per s.d.
H4_LINEAR = (*models.LINEAR, "octnov_anom", "octnov_anom_x_clim")
COLUMNS = list(
    dict.fromkeys(
        [*models.COLUMNS, *LAG_BLOCKS[1:], "p_sep", "p_oct", "p_28d_maxshare", "tmax_octnov"]
    )
)


def h1_decision(contrasts: list[dict]) -> str:
    """Pre-registered H1 rule over the lag-block contrasts (in LAG_BLOCKS order)."""
    first = next(c for c in contrasts if c["term"] == LAG_BLOCKS[0])
    positive = [c for c in contrasts if c["estimate"] > 0]
    if positive:
        top = max(positive, key=lambda c: c["estimate"])
        if (
            top["term"] in H1_SUPPORT_BLOCKS
            and top["lo"] > 0
            and first["estimate"] < top["estimate"]
        ):
            return "supported"
    clear = [c for c in contrasts if c["lo"] > 0]
    if clear:
        top_clear = max(clear, key=lambda c: c["estimate"])
        if top_clear["term"] == LAG_BLOCKS[0] or top_clear["term"] in LAG_BLOCKS[3:]:
            return "not-supported"
    return "inconclusive"


def h14_decision(step: dict, interval_mm: tuple[int, int], cv_step: float, cv_m1: float) -> str:
    """Pre-registered H14 rule."""
    if step["lo"] <= 0 <= step["hi"]:
        return "not-supported"
    if step["lo"] > 0:
        if not (interval_mm[0] <= 80 and interval_mm[1] >= 60):
            return "not-supported as stated"
        if cv_step <= cv_m1:
            return "supported"
    return "inconclusive"


def _cv_deviance(rows: pl.DataFrame, predictor, months: tuple[int, ...]) -> float:
    oof = baselines.out_of_fold(rows, "spatial_fold", ["m"], {"m": predictor})
    sub = oof.filter(pl.col("week_start").dt.month().is_in(months))
    return metrics.binomial_deviance(
        sub["n_pres_obsdays"].to_numpy(), sub["n_bg_obsdays"].to_numpy(), sub["pred_m"].to_numpy()
    )


def run_h1(rows: pl.DataFrame, lam: models.Lams) -> dict:
    X, y, w = models.expand(rows, H1_SMOOTH, models.OCTOBER)
    gam = models.gam(lam, len(H1_SMOOTH), len(models.OCTOBER)).fit(X, y, weights=w)
    summary = effects.smooth_summary(
        gam, models.features(rows, H1_SMOOTH, models.OCTOBER), H1_SMOOTH
    )
    blocks = [
        {k: v for k, v in t.items() if k != "curve"} for t in summary if t["term"] in LAG_BLOCKS
    ]
    sep_dec = baselines.PRIMARY_MONTHS
    return {
        "contrasts": blocks,
        "curves": {t["term"]: t["curve"] for t in summary if t["term"] in LAG_BLOCKS},
        "decision": h1_decision(blocks),
        "spatial_cv_deviance_sep_dec": {
            "m1_h1": _cv_deviance(
                rows, models.gam_predictor(lam, H1_SMOOTH, models.OCTOBER), sep_dec
            ),
            "m1": _cv_deviance(rows, models.gam_predictor(lam), sep_dec),
        },
    }


def _with_step(rows: pl.DataFrame, b: float) -> pl.DataFrame:
    return rows.with_columns((pl.col("p_sep") >= b).cast(pl.Float64).alias("sep_step"))


def run_h14(rows: pl.DataFrame, lam: models.Lams) -> dict:
    sub = rows.filter(pl.col("week_start").dt.month().is_in(H14_MONTHS))
    profile = []
    for b in H14_BREAKPOINTS:
        data = _with_step(sub, b)
        share_above = float(data["sep_step"].mean())
        if share_above in (0.0, 1.0):  # no contrast at this breakpoint
            continue
        X, y, w = models.expand(data, models.SMOOTH, H14_LINEAR)
        gam = models.gam(lam, n_linear=len(H14_LINEAR)).fit(X, y, weights=w)
        p = gam.predict_proba(models.features(data, models.SMOOTH, H14_LINEAR))
        idx = gam.terms.get_coef_indices(len(models.SMOOTH) + 1 + len(models.LINEAR))[0]
        beta = float(gam.coef_[idx])
        se = float(np.sqrt(gam.statistics_["cov"][idx, idx]))
        profile.append(
            {
                "breakpoint_mm": b,
                "deviance": metrics.binomial_deviance(
                    data["n_pres_obsdays"].to_numpy(), data["n_bg_obsdays"].to_numpy(), p
                )
                * data["n_bg_obsdays"].sum(),  # total deviance, for the χ² profile
                "share_of_rows_above": share_above,
                "estimate": beta,
                "lo": beta - effects.Z95 * se,
                "hi": beta + effects.Z95 * se,
            }
        )
    best = min(profile, key=lambda r: r["deviance"])
    inside = [r["breakpoint_mm"] for r in profile if r["deviance"] <= best["deviance"] + CHI2_1_95]
    interval = (min(inside), max(inside))
    preset = _with_step(sub, H14_PRESET_MM)
    months = H14_MONTHS
    cv_step = _cv_deviance(preset, models.gam_predictor(lam, models.SMOOTH, H14_LINEAR), months)
    cv_m1 = _cv_deviance(sub, models.gam_predictor(lam), months)
    return {
        "rows": sub.height,
        "presence_cell_weeks": int(sub["pres"].sum()),
        "profile": profile,
        "best": best,
        "profile_interval_mm": list(interval),
        "spatial_cv_deviance_oct_dec": {"m1_h14_at_70mm": cv_step, "m1": cv_m1},
        "decision": h14_decision(best, interval, cv_step, cv_m1),
    }


def _fold_deviances(
    oof: pl.DataFrame, name: str, months: tuple[int, ...], fold_col: str = "spatial_fold"
) -> dict[int, float]:
    sub = oof.filter(pl.col("week_start").dt.month().is_in(months))
    return {
        int(f): metrics.binomial_deviance(
            g["n_pres_obsdays"].to_numpy(), g["n_bg_obsdays"].to_numpy(), g[f"pred_{name}"]
        )
        for (f,), g in sub.group_by(fold_col)
    }


def h3a_decision(fold_dev: dict[str, dict[int, float]]) -> tuple[str, dict]:
    """Pre-registered H3a rule: a form wins only if it beats both other forms in ≥ 8/10 folds."""

    def wins(a: str, b: str) -> int:
        return sum(fold_dev[a][f] < fold_dev[b][f] for f in fold_dev[a])

    forms = list(H3A_FORMS)
    beats = {f"{a}>{b}": wins(a, b) for a in fold_dev for b in fold_dev if a != b}
    winners = [a for a in forms if all(wins(a, b) >= H3A_WINS for b in forms if b != a)]
    if len(winners) == 1:
        w = winners[0]
        return f"supported: {w}", {"beats": beats, "beats_spline": wins(w, "spline") >= H3A_WINS}
    return "inconclusive", {"beats": beats}


def run_h3a(rows: pl.DataFrame, lam: models.Lams) -> dict:
    oct_ = models.OCTOBER  # M1's other linear terms stay in every form
    predictors = {
        name: models.gam_predictor(lam, models.SMOOTH, (*cols, *oct_))
        for name, cols in H3A_FORMS.items()
    } | {"spline": models.gam_predictor(lam, ["p_28d", *models.SMOOTH], oct_)}
    oof = baselines.out_of_fold(rows, "spatial_fold", list(predictors), predictors)
    fold_dev = {n: _fold_deviances(oof, n, baselines.PRIMARY_MONTHS) for n in predictors}
    decision, detail = h3a_decision(fold_dev)
    sub = oof.filter(pl.col("week_start").dt.month().is_in(baselines.PRIMARY_MONTHS))
    pooled = {
        n: metrics.binomial_deviance(
            sub["n_pres_obsdays"].to_numpy(), sub["n_bg_obsdays"].to_numpy(), sub[f"pred_{n}"]
        )
        for n in predictors
    }
    return {
        "decision": decision,
        **detail,
        "pooled_deviance_sep_dec": pooled,
        "fold_deviance_sep_dec": fold_dev,
    }


def h3b_decision(b1: dict, b2: dict, optimum: dict | None, beyond: dict, p10_p90) -> str:
    """Pre-registered H3b rule."""
    if beyond["lo"] > 0:
        return "not-supported"
    hump = b1["hi"] < 0 and b2["lo"] > 0 and optimum is not None
    if hump and p10_p90[0] <= optimum["estimate"] <= p10_p90[1]:
        lo, hi = H3B_OPTIMUM_BAND
        if optimum["hi"] < lo or optimum["lo"] > hi:
            return "not-supported as stated"
        if optimum["hi"] - optimum["lo"] <= H3B_MAX_WIDTH:
            return "supported"
    return "inconclusive"


def run_h3b(rows: pl.DataFrame, lam: models.Lams) -> dict:
    sub = rows.filter(pl.col("week_start").dt.month().is_in(H3B_MONTHS))
    p10_p90 = (float(sub["p_oct"].quantile(0.1)), float(sub["p_oct"].quantile(0.9)))
    presences = int(sub["pres"].sum())
    if presences < H3B_MIN_PRESENCES or p10_p90[1] < H3B_OPTIMUM_BAND[1]:
        return {
            "decision": "inconclusive (not testable)",
            "presence_cell_weeks": presences,
            "p_oct_p10_p90": p10_p90,
        }
    # In these weeks M1's October terms are p_oct and √p_oct; the reference drops them.
    X, y, w = models.expand(sub)
    gam = models.gam(lam).fit(X, y, weights=w)
    first = len(models.SMOOTH) + 1 + models.LINEAR.index(models.OCTOBER[0])
    idx = [gam.terms.get_coef_indices(first + j)[0] for j in range(2)]
    beta = gam.coef_[idx]
    cov = gam.statistics_["cov"][np.ix_(idx, idx)]

    def interval(est: float, var: float) -> dict:
        se = float(np.sqrt(var))
        return {"estimate": float(est), "lo": est - effects.Z95 * se, "hi": est + effects.Z95 * se}

    b1, b2 = interval(beta[0], cov[0, 0]), interval(beta[1], cov[1, 1])
    optimum = None
    if beta[0] < 0 < beta[1]:
        g = beta[1] ** 2 / (4 * beta[0] ** 2)  # P* = (β₂ / 2|β₁|)²
        jac = np.array([-(beta[1] ** 2) / (2 * beta[0] ** 3), beta[1] / (2 * beta[0] ** 2)])
        optimum = interval(g, jac @ cov @ jac)
    d = np.array([H3B_FAR - H3B_NEAR, np.sqrt(H3B_FAR) - np.sqrt(H3B_NEAR)])
    beyond = interval(d @ beta, d @ cov @ d)
    cv = {
        "h3b": _cv_deviance(sub, models.gam_predictor(lam), H3B_MONTHS),
        "m1_without_october": _cv_deviance(
            sub, models.gam_predictor(lam, models.SMOOTH, models.RAIN), H3B_MONTHS
        ),
    }
    return {
        "decision": h3b_decision(b1, b2, optimum, beyond, p10_p90),
        "rows": sub.height,
        "presence_cell_weeks": presences,
        "p_oct_p10_p90": p10_p90,
        "beta_p_oct": b1,
        "beta_sqrt_p_oct": b2,  # M1's oct_p and oct_sqrt_p in these weeks
        "optimum_mm": optimum,
        "contrast_220_minus_125": beyond,
        "spatial_cv_deviance_nov_dec": cv,
    }


def h2_decision(spread: dict) -> str:
    """Pre-registered H2 rule on the joint spread contrast."""
    if spread["lo"] > 0 and spread["estimate"] >= H2_MARGIN:
        return "supported"
    if spread["hi"] < H2_MARGIN:
        return "not-supported"
    return "inconclusive"


def run_h2(rows: pl.DataFrame, lam: models.Lams) -> dict:
    data = rows.drop_nulls("p_28d_maxshare")
    smooth = [*models.SMOOTH, "p_28d_maxshare"]
    X, y, w = models.expand(data, smooth)
    gam = models.gam(lam, len(smooth)).fit(X, y, weights=w)
    Xd = models.features(data, smooth)
    wet, share = smooth.index("wet_28d"), smooth.index("p_28d_maxshare")
    q = lambda col, p: float(np.quantile(Xd[:, col], p))  # noqa: E731
    concentrated, spread = np.median(Xd, axis=0), np.median(Xd, axis=0)
    concentrated[wet], concentrated[share] = q(wet, 0.25), q(share, 0.75)
    spread[wet], spread[share] = q(wet, 0.75), q(share, 0.25)
    joint = effects.contrast(gam, (wet, share), concentrated, spread)
    singles = {
        t["term"]: {k: t[k] for k in ("x_lo", "x_hi", "estimate", "lo", "hi")}
        for t in effects.smooth_summary(gam, Xd, smooth)
        if t["term"] in ("wet_28d", "p_28d_maxshare")
    }
    oof = baselines.out_of_fold(
        data,
        "spatial_fold",
        ["m1_h2", "m1"],
        {"m1_h2": models.gam_predictor(lam, smooth), "m1": models.gam_predictor(lam)},
    )
    months = baselines.PRIMARY_MONTHS
    fold_dev = {n: _fold_deviances(oof, n, months) for n in ("m1_h2", "m1")}
    sub = oof.filter(pl.col("week_start").dt.month().is_in(months))
    return {
        "decision": h2_decision(joint),
        "rows": data.height,
        "spread_contrast": joint
        | {
            "concentrated": {"wet_28d": concentrated[wet], "p_28d_maxshare": concentrated[share]},
            "spread": {"wet_28d": spread[wet], "p_28d_maxshare": spread[share]},
        },
        "single_contrasts": singles,
        "spatial_cv_deviance_sep_dec": {
            n: metrics.binomial_deviance(
                sub["n_pres_obsdays"].to_numpy(), sub["n_bg_obsdays"].to_numpy(), sub[f"pred_{n}"]
            )
            for n in ("m1_h2", "m1")
        },
        "folds_won_by_m1_h2": sum(fold_dev["m1_h2"][f] < fold_dev["m1"][f] for f in fold_dev["m1"]),
    }


def octnov_norms() -> pl.DataFrame:
    """Per cell and ISO week: mean ``tmax_octnov`` over the training seasons (weather only)."""
    table = pl.scan_parquet(paths.processed() / "h3r7_week.parquet")
    return (
        table.with_columns(splits.season())
        .filter(pl.col("season") <= splits.LAST_TRAIN_SEASON)
        .group_by("cell", "iso_week")
        .agg(pl.col("tmax_octnov").mean().alias("octnov_norm"))
        .collect()
    )


def h4_decision(s_cold: dict, s_warm: dict, delta: dict) -> str:
    """Pre-registered H4 rule."""
    if s_cold["lo"] > 0 and s_warm["hi"] < 0 and delta["hi"] < -H4_MARGIN:
        return "supported"
    if delta["lo"] > -H4_MARGIN:
        return "not-supported"
    return "inconclusive"


def run_h4(rows: pl.DataFrame, lam: models.Lams) -> dict:
    """Needs ``octnov_norm`` (see ``octnov_norms``) joined to the rows."""
    data = rows.filter(
        pl.col("week_start").dt.month().is_in(H4_MONTHS) & pl.col("tmax_octnov").is_not_null()
    ).with_columns((pl.col("tmax_octnov") - pl.col("octnov_norm")).alias("octnov_anom"))
    data = data.with_columns(
        (pl.col("octnov_anom") * (pl.col("clim_tmax") - H4_CLIM_MID)).alias("octnov_anom_x_clim")
    )
    X, y, w = models.expand(data, models.SMOOTH, H4_LINEAR)
    gam = models.gam(lam, n_linear=len(H4_LINEAR)).fit(X, y, weights=w)
    first = len(models.SMOOTH) + 1 + len(models.LINEAR)
    idx = [gam.terms.get_coef_indices(first + j)[0] for j in range(2)]
    beta, cov = gam.coef_[idx], gam.statistics_["cov"][np.ix_(idx, idx)]

    def linear_combo(g: np.ndarray) -> dict:
        est, se = float(g @ beta), float(np.sqrt(g @ cov @ g))
        return {"estimate": est, "lo": est - effects.Z95 * se, "hi": est + effects.Z95 * se}

    def slope(c: float) -> dict:
        return linear_combo(H4_SD * np.array([1.0, c - H4_CLIM_MID]))

    s_cold, s_warm = slope(H4_CLIM_COLD), slope(H4_CLIM_WARM)
    delta = linear_combo(H4_SD * np.array([0.0, H4_CLIM_WARM - H4_CLIM_COLD]))
    oof = baselines.out_of_fold(
        data,
        "spatial_fold",
        ["m1_h4", "m1"],
        {
            "m1_h4": models.gam_predictor(lam, models.SMOOTH, H4_LINEAR),
            "m1": models.gam_predictor(lam),
        },
    )
    fold_dev = {n: _fold_deviances(oof, n, H4_MONTHS) for n in ("m1_h4", "m1")}
    sub = oof.filter(pl.col("week_start").dt.month().is_in(H4_MONTHS))
    gradient_only = delta["hi"] < -H4_MARGIN and not (s_cold["lo"] > 0 and s_warm["hi"] < 0)
    return {
        "decision": h4_decision(s_cold, s_warm, delta),
        "gradient_without_clear_sign_switch": gradient_only,
        "rows": data.height,
        "presence_cell_weeks": int(data["pres"].sum()),
        "anomaly_sd_observed": float(data["octnov_anom"].std()),
        "slope_cold": s_cold,
        "slope_mid": slope(H4_CLIM_MID),
        "slope_warm": s_warm,
        "delta_warm_minus_cold": delta,
        "spatial_cv_deviance_oct_dec": {
            n: metrics.binomial_deviance(
                sub["n_pres_obsdays"].to_numpy(), sub["n_bg_obsdays"].to_numpy(), sub[f"pred_{n}"]
            )
            for n in ("m1_h4", "m1")
        },
        "folds_won_by_m1_h4": sum(fold_dev["m1_h4"][f] < fold_dev["m1"][f] for f in fold_dev["m1"]),
    }


def run() -> dict:
    rows = baselines.training_rows(COLUMNS).join(
        octnov_norms(), on=["cell", "iso_week"], how="left"
    )
    lam = models.tuned_lams()
    results = {
        "created": datetime.now(UTC).isoformat(timespec="seconds"),
        "lams": list(lam),
        "H1": run_h1(rows, lam),
        "H2": run_h2(rows, lam),
        "H3a": run_h3a(rows, lam),
        "H3b": run_h3b(rows, lam),
        "H4": run_h4(rows, lam),
        "H14": run_h14(rows, lam),
    }
    (paths.processed() / "hypothesis_tests.json").write_text(json.dumps(results, indent=2))
    return {
        "H1": {k: v for k, v in results["H1"].items() if k != "curves"},
        "H2": results["H2"],
        "H3a": {k: v for k, v in results["H3a"].items() if k != "fold_deviance_sep_dec"},
        "H3b": results["H3b"],
        "H4": results["H4"],
        "H14": {k: v for k, v in results["H14"].items() if k != "profile"},
    }
