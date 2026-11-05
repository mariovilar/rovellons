"""Hypothesis tests nested on M1: H1 (rain lag) and H14 (September threshold).

Specifications and decision rules are pre-registered in docs/modeling/hypothesis-tests.md; this
module implements them as written. Training seasons only.
"""

import json
from datetime import UTC, datetime

import numpy as np
import polars as pl

from rovellons import baselines, effects, metrics, models, paths

LAG_BLOCKS = ["p_7d", "p_d8_14", "p_d15_21", "p_d22_28", "p_d29_35"]
H1_SMOOTH = [*LAG_BLOCKS, *models.SMOOTH[1:]]  # lag blocks replace p_28d
H1_SUPPORT_BLOCKS = ("p_d8_14", "p_d15_21")
H14_MONTHS = (10, 11, 12)  # September has closed
H14_BREAKPOINTS = tuple(range(20, 210, 10))  # mm
H14_PRESET_MM = 70  # literature midpoint, for the untuned CV comparison
CHI2_1_95 = 3.841459
COLUMNS = list(dict.fromkeys([*models.COLUMNS, *LAG_BLOCKS[1:], "p_sep"]))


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
    X, y, w = models.expand(rows, H1_SMOOTH)
    gam = models.gam(lam, len(H1_SMOOTH)).fit(X, y, weights=w)
    summary = effects.smooth_summary(gam, models.features(rows, H1_SMOOTH), H1_SMOOTH)
    blocks = [
        {k: v for k, v in t.items() if k != "curve"} for t in summary if t["term"] in LAG_BLOCKS
    ]
    sep_dec = baselines.PRIMARY_MONTHS
    return {
        "contrasts": blocks,
        "curves": {t["term"]: t["curve"] for t in summary if t["term"] in LAG_BLOCKS},
        "decision": h1_decision(blocks),
        "spatial_cv_deviance_sep_dec": {
            "m1_h1": _cv_deviance(rows, models.gam_predictor(lam, H1_SMOOTH), sep_dec),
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
        X, y, w = models.expand(data, models.SMOOTH, ("sep_step",))
        gam = models.gam(lam, n_linear=1).fit(X, y, weights=w)
        p = gam.predict_proba(models.features(data, models.SMOOTH, ("sep_step",)))
        idx = gam.terms.get_coef_indices(len(models.SMOOTH) + 1)[0]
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
    cv_step = _cv_deviance(preset, models.gam_predictor(lam, models.SMOOTH, ("sep_step",)), months)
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


def run() -> dict:
    rows = baselines.training_rows(COLUMNS)
    lam = models.tuned_lams()
    results = {
        "created": datetime.now(UTC).isoformat(timespec="seconds"),
        "lams": list(lam),
        "H1": run_h1(rows, lam),
        "H14": run_h14(rows, lam),
    }
    (paths.processed() / "hypothesis_tests.json").write_text(json.dumps(results, indent=2))
    return {
        "H1": {k: v for k, v in results["H1"].items() if k != "curves"},
        "H14": {k: v for k, v in results["H14"].items() if k != "profile"},
    }
