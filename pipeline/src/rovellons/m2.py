"""M2 (ADR-0021): M1 with XEMA rain, without the ``wet_28d`` and ``p_season`` smooths if no worse.

All of M1's rain inputs come from ``rain_xema.nc`` (``rain_arms.build_xema``). There are two
candidates, each with its own penalties from M1's grid, tuned by environmental CV:

- ``full``: M1's terms;
- ``lean``: M1's terms without the smooths of ``wet_28d`` and ``p_season``.

M2 is ``lean`` if its pooled September–December deviance is at most 0.5% above ``full``'s under
spatial, environmental and leave-one-season-out CV. M1 (ERA5-Land rain, penalties of ``m1.json``)
is scored on the same folds for reference. The output goes to ``data/processed/m2.json``; later
steps read M2's smooths and penalties through ``spec``.
"""

import json
from datetime import UTC, date, datetime

import numpy as np
import polars as pl
import xarray as xr

from rovellons import baselines, effects, h10, metrics, models, paths, rain_arms, splits

MARGIN = 0.005  # ADR-0021: lean may be at most 0.5% worse, in every scheme
VARIANTS = {"full": list(models.SMOOTH), "lean": ["tmax_14d", "tmin_14d"]}
SCHEMES = {"spatial": "spatial_fold", "environmental": "env_fold", "season": "season"}
MONTHS = baselines.PRIMARY_MONTHS


def xema_daily(
    first: date | None = None, last: date | None = None
) -> tuple[list, np.ndarray, np.ndarray]:
    """Daily XEMA rain per cell (days × cells) and the cell ids; with ``first`` and/or ``last``
    only the days ``first`` … ``last`` (inclusive) of the file are read."""
    with xr.open_dataset(paths.processed() / rain_arms.XEMA_FILE, engine="h5netcdf") as ds:
        if first is not None or last is not None:
            ds = ds.sel(date=slice(first and str(first), last and str(last)))
        days = [d.astype("datetime64[D]").item() for d in ds.date.values]
        return days, ds.p_mm.values.astype(float), ds.cell.values


def with_xema_rain(rows: pl.DataFrame) -> pl.DataFrame:
    return h10.with_rain(rows, *xema_daily())


def lean_decision(full: dict[str, float], lean: dict[str, float]) -> str:
    """ADR-0021: ``lean`` unless its pooled deviance exceeds ``full``'s by > 0.5% in a scheme."""
    return "lean" if all(lean[s] <= full[s] * (1 + MARGIN) for s in SCHEMES) else "full"


def _sep_dec(oof: pl.DataFrame) -> pl.DataFrame:
    return oof.filter(pl.col("week_start").dt.month().is_in(MONTHS))


def _pooled(oof: pl.DataFrame, name: str) -> float:
    sub = _sep_dec(oof)
    return metrics.binomial_deviance(
        sub["n_pres_obsdays"].to_numpy(), sub["n_bg_obsdays"].to_numpy(), sub[f"pred_{name}"]
    )


def _wins(oof: pl.DataFrame, col: str, a: str, b: str) -> dict:
    """Folds where ``a`` has the lower Sep–Dec deviance than ``b``, among folds with presences."""
    won = n = 0
    for _, g in _sep_dec(oof).group_by(col):
        if g["pres"].sum() == 0:
            continue
        k, t = g["n_pres_obsdays"].to_numpy(), g["n_bg_obsdays"].to_numpy()
        n += 1
        won += metrics.binomial_deviance(k, t, g[f"pred_{a}"]) < metrics.binomial_deviance(
            k, t, g[f"pred_{b}"]
        )
    return {"won": won, "folds_with_presences": n}


def _tune(rows: pl.DataFrame, smooth: list[str]) -> dict:
    grid = {f"s{a:g}_te{b:g}": (a, b) for a in models.GAM_LAM_SMOOTH for b in models.GAM_LAM_TENSOR}
    best, scores = models.tune(
        rows, {name: models.gam_predictor(lam, smooth) for name, lam in grid.items()}
    )
    return {"chosen": best, "chosen_lams": list(grid[best]), "env_cv_sep_dec": scores}


def run() -> dict:
    base = baselines.training_rows(models.COLUMNS).with_columns(splits.season().cast(pl.Int32))
    rows = with_xema_rain(base)
    tuning = {v: _tune(rows, smooth) for v, smooth in VARIANTS.items()}
    m2 = {
        v: models.gam_predictor(tuple(tuning[v]["chosen_lams"]), smooth)
        for v, smooth in VARIANTS.items()
    }
    m1 = {"m1": models.gam_predictor(models.tuned_lams())}
    pooled, wins = {}, {}
    for scheme, col in SCHEMES.items():
        oof = baselines.out_of_fold(rows, col, list(VARIANTS), m2)
        oof = oof.join(
            baselines.out_of_fold(base, col, ["m1"], m1).select("cell", "week_start", "pred_m1"),
            on=["cell", "week_start"],
        )
        pooled[scheme] = {name: _pooled(oof, name) for name in [*VARIANTS, "m1"]}
        wins[scheme] = {
            "lean_vs_full": _wins(oof, col, "lean", "full"),
            "full_vs_m1": _wins(oof, col, "full", "m1"),
            "lean_vs_m1": _wins(oof, col, "lean", "m1"),
        }
    chosen = lean_decision(
        {s: pooled[s]["full"] for s in SCHEMES}, {s: pooled[s]["lean"] for s in SCHEMES}
    )
    smooth = VARIANTS[chosen]
    X, y, w = models.expand(rows, smooth)
    gam = models.gam(tuple(tuning[chosen]["chosen_lams"]), len(smooth)).fit(X, y, weights=w)
    c = effects.linear_contrast(
        gam, models.features(rows, smooth), "28-day rain", models.RAIN, n_smooth=len(smooth)
    )
    results = {
        "created": datetime.now(UTC).isoformat(timespec="seconds"),
        "rows": rows.height,
        "presence_cell_weeks": int(rows["pres"].sum()),
        "rain": rain_arms.XEMA_FILE,
        "tuning": tuning,
        "pooled_deviance_sep_dec": pooled,
        "lean_excess": {
            s: (pooled[s]["lean"] - pooled[s]["full"]) / pooled[s]["full"] for s in SCHEMES
        },
        "folds_won": wins,
        "chosen": chosen,
        "smooth": smooth,
        "rain_contrast_28d": {k: c[k] for k in ("x_lo", "x_hi", "estimate", "lo", "hi")},
    }
    (paths.processed() / "m2.json").write_text(json.dumps(results, indent=2))
    return {k: v for k, v in results.items() if k != "tuning"} | {
        "lams": {v: t["chosen_lams"] for v, t in tuning.items()}
    }


def spec() -> tuple[list[str], tuple[float, float]]:
    """M2's single smooths and (smooths, tensor) penalties, as chosen by ``run``."""
    path = paths.processed() / "m2.json"
    if not path.exists():
        raise FileNotFoundError("run `rovellons evaluate m2` first: it selects M2")
    r = json.loads(path.read_text())
    lam_s, lam_te = r["tuning"][r["chosen"]]["chosen_lams"]
    return VARIANTS[r["chosen"]], (float(lam_s), float(lam_te))
