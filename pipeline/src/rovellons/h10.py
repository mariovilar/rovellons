"""H10 (ADR-0017): rain arms and their accuracy at XEMA stations (pre-registered H10a).

Arms A (ERA5-Land) and D (ROCIO_IBEB) use no XEMA data, so they are scored at every XEMA
station as is. Arms B, B′ and C (interpolations) will be scored leave-one-station-out.

- Daily scores only for arms on 00–24 UTC days (A, B, C); D is on 07–07 UTC days.
- Weekly scores for all arms: totals over Monday–Sunday weeks with 7 valid days in both series.
"""

import dataclasses
import json
from datetime import date

import numpy as np
import polars as pl

from rovellons import grid, interp, metrics, paths, stations, terrain

PERIOD = (date(1996, 8, 1), date(2022, 12, 31))  # ROCIO_IBEB ends 2022-12-31
MIN_DAYS = 1000
WET_MM = 1.0
PERIODS = {"1997–2004": (1997, 2004), "2005–2013": (2005, 2013), "2014–2022": (2014, 2022)}


def xema_stations(period: tuple[date, date] = PERIOD) -> tuple[pl.DataFrame, pl.DataFrame]:
    """XEMA daily rain in the period, and the stations with ≥ ``MIN_DAYS`` valid days."""
    obs = stations.xema_daily().filter(pl.col("date").is_between(*period))
    keep = obs.group_by("station").len().filter(pl.col("len") >= MIN_DAYS).select("station")
    st = terrain.stations().filter(pl.col("network") == "xema").join(keep, on="station")
    return obs.join(keep, on="station"), st


def arm_a(st: pl.DataFrame) -> pl.DataFrame:
    """ERA5-Land daily rain at each station's nearest land point."""
    from rovellons.ingest import era5land

    daily, _ = era5land.load_daily()
    points = daily.select("point_id", "lat", "lon").unique().sort("point_id")
    idx, _ = grid.nearest_point(
        st["lat"].to_numpy(),
        st["lon"].to_numpy(),
        points["lat"].to_numpy(),
        points["lon"].to_numpy(),
    )
    link = st.select("station").with_columns(
        pl.Series("point_id", points["point_id"].to_numpy()[idx])
    )
    return link.join(daily.select("point_id", "date", "p_mm"), on="point_id").select(
        "station", "date", pl.col("p_mm").alias("pred")
    )


def arm_d(st: pl.DataFrame) -> pl.DataFrame:
    """ROCIO_IBEB daily rain (07–07 UTC days) at each station's nearest valid grid point."""
    from rovellons.ingest import rocio

    r = rocio.load()
    valid = np.isfinite(r.precipitation.isel(time=0).values.ravel())
    lat, lon = r.lat.values.ravel()[valid], r.lon.values.ravel()[valid]
    idx, _ = grid.nearest_point(st["lat"].to_numpy(), st["lon"].to_numpy(), lat, lon)
    flat = np.flatnonzero(valid)[idx]
    values = r.precipitation.values.reshape(r.sizes["time"], -1)[:, flat]
    dates = r.time.values.astype("datetime64[D]")
    return pl.DataFrame(
        {
            "station": np.tile(st["station"].to_numpy(), len(dates)),
            "date": np.repeat(dates, st.height),
            "pred": values.ravel().astype(float),
        }
    )


def _summary(d: pl.DataFrame, wet: bool) -> dict:
    if d.height == 0:
        return {"n": 0}
    err = d["pred"] - d["p_mm"]
    out = {"n": d.height, "mae_mm": float(err.abs().mean()), "bias_mm": float(err.mean())}
    if wet:
        agree = (d["pred"] >= WET_MM) == (d["p_mm"] >= WET_MM)
        out["wet_day_agreement"] = float(agree.mean())
    return out


def daily_scores(obs: pl.DataFrame, pred: pl.DataFrame) -> dict:
    d = obs.join(pred, on=["station", "date"]).drop_nulls()
    out = {"all": _summary(d, wet=True)}
    for name, (y0, y1) in PERIODS.items():
        out[name] = _summary(d.filter(pl.col("date").dt.year().is_between(y0, y1)), wet=True)
    return out


def weekly_totals(df: pl.DataFrame, value: str) -> pl.DataFrame:
    """Monday–Sunday totals with all 7 days present."""
    return (
        df.with_columns(pl.col("date").dt.truncate("1w").alias("week"))
        .group_by("station", "week")
        .agg(pl.col(value).sum(), pl.len().alias("days"))
        .filter(pl.col("days") == 7)
        .drop("days")
    )


def weekly_scores(obs: pl.DataFrame, pred: pl.DataFrame) -> dict:
    both = obs.join(pred, on=["station", "date"]).drop_nulls()
    d = weekly_totals(both.select("station", "date", "p_mm"), "p_mm").join(
        weekly_totals(both.select("station", "date", "pred"), "pred"), on=["station", "week"]
    )
    d = d.rename({"week": "date"})
    out = {"all": _summary(d, wet=False)}
    for name, (y0, y1) in PERIODS.items():
        out[name] = _summary(d.filter(pl.col("date").dt.year().is_between(y0, y1)), wet=False)
    return out


def run_accuracy() -> dict:
    obs, st = xema_stations()
    a = arm_a(st)
    results = {
        "stations": st.height,
        "A": {"daily": daily_scores(obs, a), "weekly": weekly_scores(obs, a)},
        "D": {"weekly": weekly_scores(obs, arm_d(st))},
        "D_independence": rocio_independence(),
    }
    if (paths.processed() / "h10_armb_calibration.json").exists():
        for arm in ("B", "Bp", "C"):
            pred = loo_predictions(arm)
            daily = arm in ("B", "C")  # B′ mixes 07–07 UTC days
            results[arm] = {"weekly": weekly_scores(obs, pred)}
            if daily:
                results[arm]["daily"] = daily_scores(obs, pred)
    (paths.processed() / "h10_accuracy.json").write_text(json.dumps(results, indent=2))
    return results


def rocio_independence() -> dict:
    """Is ROCIO_IBEB built without XEMA? Compare its error at AEMET stations (certainly inputs)
    with its error at XEMA stations, and at XEMA stations near vs far from any AEMET station.

    If ROCIO used only AEMET data, its error should be clearly lower at AEMET stations, and grow
    at XEMA stations with the distance to the nearest AEMET station [INF].
    """
    obs_x, st_x = xema_stations()
    st_all = terrain.stations()
    st_a = st_all.filter(pl.col("network") == "aemet")
    obs_a = stations.aemet_daily().filter(pl.col("date").is_between(*PERIOD))
    keep_a = obs_a.group_by("station").len().filter(pl.col("len") >= MIN_DAYS).select("station")
    st_a, obs_a = st_a.join(keep_a, on="station"), obs_a.join(keep_a, on="station")
    _, dist = grid.nearest_point(
        st_x["lat"].to_numpy(),
        st_x["lon"].to_numpy(),
        st_a["lat"].to_numpy(),
        st_a["lon"].to_numpy(),
    )
    st_x = st_x.with_columns(pl.Series("km_to_aemet", dist))
    out = {
        "aemet_stations": {"stations": st_a.height, **weekly_scores(obs_a, arm_d(st_a))["all"]},
        "xema_stations": {"stations": st_x.height, **weekly_scores(obs_x, arm_d(st_x))["all"]},
    }
    for name, (lo, hi) in {
        "xema_<3km": (0, 3),
        "xema_3-10km": (3, 10),
        "xema_>10km": (10, 1e9),
    }.items():
        sub = st_x.filter(pl.col("km_to_aemet").is_between(lo, hi, closed="left"))
        obs = obs_x.join(sub.select("station"), on="station")
        out[name] = {"stations": sub.height, **weekly_scores(obs, arm_d(sub))["all"]}
        out[name + "_era5"] = weekly_scores(obs, arm_a(sub))["all"]
    return out


# ---------------------------------------------------------------- arm B calibration (ADR-0017)

CAL_SEED = 0
CAL_PER_STRATUM = 50
SEASON = {12: "DJF", 1: "DJF", 2: "DJF", 3: "MAM", 4: "MAM", 5: "MAM",
          6: "JJA", 7: "JJA", 8: "JJA", 9: "SON", 10: "SON", 11: "SON"}  # fmt: skip
CAL_PERIODS = {"1996–2004": (1996, 2004), "2005–2013": (2005, 2013), "2014–2022": (2014, 2022)}
GRID = {
    "n_event": [3, 5, 10, 20],
    "alpha_event": [2.0, 5.0, 8.0],
    "n_amount": [10, 20, 30],
    "alpha_amount": [2.0, 5.0, 8.0],
    "f_max": [0.6, 0.95],
}
# Values added when a choice sits on a grid edge (ADR-0017 deviation of 2026-11-06), in order.
EXTENSIONS = {
    "n_event": [[30, 40], [60, 80]],
    "alpha_event": [[1.0, 10.0], [0.5, 15.0]],
    "n_amount": [[40, 60], [90, 120]],
    "alpha_amount": [[0.5, 1.0], [0.25]],
    "f_max": [[], []],
}
VARIANTS = {
    "documented, unique pairs": {},
    "documented, ordered pairs": {"pairs": "ordered"},
    "meteoland code": {
        "amount_weights": "amount",
        "smoothing": "uniform",
        "regression_pairs": "all",
        "regression": "meteoland",
    },
    "meteoland code, WLS, ordered pairs": {
        "amount_weights": "amount",
        "smoothing": "uniform",
        "regression_pairs": "all",
        "pairs": "ordered",
    },
}


def calibration_days(days: list[date], seed: int = CAL_SEED) -> list[date]:
    """``CAL_PER_STRATUM`` days per season × period stratum, drawn without replacement."""
    rng = np.random.default_rng(seed)
    picked = []
    for y0, y1 in CAL_PERIODS.values():
        for season in ("DJF", "MAM", "JJA", "SON"):
            pool = [d for d in days if y0 <= d.year <= y1 and SEASON[d.month] == season]
            take = rng.choice(len(pool), size=min(CAL_PER_STRATUM, len(pool)), replace=False)
            picked += [pool[i] for i in sorted(take)]
    return sorted(picked)


def station_matrix(obs: pl.DataFrame, st: pl.DataFrame) -> tuple[list, np.ndarray, np.ndarray]:
    """Days, rain (days × stations, NaN missing) and station order matching ``st``."""
    ids = st["station"].to_list()
    wide = obs.pivot(on="station", index="date", values="p_mm").sort("date")
    for s in ids:
        if s not in wide.columns:
            wide = wide.with_columns(pl.lit(None, dtype=pl.Float64).alias(s))
    return wide["date"].to_list(), wide.select(ids).to_numpy().astype(float), np.array(ids)


def utm_distances(st: pl.DataFrame) -> tuple[np.ndarray, np.ndarray]:
    """Planar distances between stations in ETRS89 / UTM 31N (m), with an infinite diagonal so
    that each station drops out of its own prediction (leave-one-out)."""
    x, y = terrain._TO_UTM.transform(st["lon"].to_numpy(), st["lat"].to_numpy())
    x, y = np.asarray(x), np.asarray(y)
    d = np.hypot(x[:, None] - x[None, :], y[:, None] - y[None, :])
    np.fill_diagonal(d, np.inf)
    return d, np.c_[x, y]


def _loo_occurrence(dist, P, days_idx, n, alpha, prm) -> float:
    right, total = 0, 0
    for d in days_idx:
        ok = np.isfinite(P[d])
        if ok.sum() < 3:
            continue
        w = interp.adaptive_weights(dist[np.ix_(ok, ok)], alpha, n, prm)
        wet = P[d][ok] > 0
        with np.errstate(invalid="ignore", divide="ignore"):
            pop = (w * wet).sum(1) / w.sum(1)
        right += int(((np.nan_to_num(pop) >= prm.pop_crit) == wet).sum())
        total += int(ok.sum())
    return right / total


def _loo_mae(dist, z, P, smoothed, days_idx, prm) -> float:
    err, total = 0.0, 0
    for d in days_idx:
        ok = np.isfinite(P[d])
        if ok.sum() < 3:
            continue
        pred = interp.interpolate_day(
            dist[np.ix_(ok, ok)], z[ok], z[ok], P[d][ok], smoothed[d][ok], prm
        )
        err += float(np.abs(pred - P[d][ok]).sum())
        total += int(ok.sum())
    return err / total


def _on_edge(value, values) -> bool:
    return len(values) > 1 and value in (min(values), max(values))


def _extend(grid: dict, chosen: dict, round_: int) -> list[str]:
    """Add the next extension to every parameter whose choice sits on an edge."""
    grown = []
    for k, values in grid.items():
        if k in chosen and _on_edge(chosen[k], values) and EXTENSIONS[k][round_]:
            lo, hi = min(values), max(values)
            add = [
                v
                for v in EXTENSIONS[k][round_]
                if (chosen[k] == hi and v > hi) or (chosen[k] == lo and v < lo)
            ]
            if add:
                grid[k] = sorted(set(values) | set(add))
                grown.append(k)
    return grown


def calibrate_arm_b() -> dict:
    """Leave-one-out calibration of arm B on XEMA, rules of ADR-0017 (fixed 2026-11-06)."""
    obs, st = xema_stations()
    days, P, _ = station_matrix(obs, st)
    z = st["altitude_m"].to_numpy().astype(float)
    dist, _ = utm_distances(st)
    sample = set(calibration_days(days))
    days_idx = [i for i, d in enumerate(days) if d in sample]
    base = interp.Params()
    smoothed = {m: interp.smooth(P, base.st, mode=m) for m in ("taper", "uniform")}
    grid = {k: list(v) for k, v in GRID.items()}
    cache1, cache2, rounds = {}, {}, []

    for round_ in range(len(EXTENSIONS["n_event"]) + 1):
        for n in grid["n_event"]:
            for a in grid["alpha_event"]:
                if (n, a) not in cache1:
                    cache1[(n, a)] = _loo_occurrence(dist, P, days_idx, n, a, base)
        stage1 = [
            {"n_event": n, "alpha_event": a, "occurrence_right": cache1[(n, a)]}
            for n in grid["n_event"]
            for a in grid["alpha_event"]
        ]
        best1 = max(stage1, key=lambda r: (round(r["occurrence_right"], 6), -r["n_event"]))
        stage2 = []
        for vname, opts in VARIANTS.items():
            for n in grid["n_amount"]:
                for a in grid["alpha_amount"]:
                    for f in grid["f_max"]:
                        key = (best1["n_event"], best1["alpha_event"], vname, n, a, f)
                        if key not in cache2:
                            prm = dataclasses.replace(
                                base,
                                n_event=best1["n_event"],
                                alpha_event=best1["alpha_event"],
                                n_amount=n,
                                alpha_amount=a,
                                f_max=f,
                                **opts,
                            )
                            cache2[key] = _loo_mae(
                                dist, z, P, smoothed[prm.smoothing], days_idx, prm
                            )
                        stage2.append(
                            {"variant": vname, "n_amount": n, "alpha_amount": a, "f_max": f,
                             "mae_mm": cache2[key]}
                        )  # fmt: skip
        best_mae = min(r["mae_mm"] for r in stage2)
        near = [r for r in stage2 if r["mae_mm"] <= best_mae * 1.005]  # ties within 0.5%
        order = list(VARIANTS)
        defaults = (base.n_amount, base.alpha_amount, base.f_max)
        best2 = min(
            near,
            key=lambda r: (
                order.index(r["variant"]),
                (r["n_amount"], r["alpha_amount"], r["f_max"]) != defaults,
                r["mae_mm"],
            ),
        )
        chosen = {
            "n_event": best1["n_event"],
            "alpha_event": best1["alpha_event"],
            **{k: best2[k] for k in ("n_amount", "alpha_amount", "f_max")},
        }
        rounds.append({"grid": {k: list(v) for k, v in grid.items()}, "chosen": dict(chosen),
                       "occurrence_right": best1["occurrence_right"], "mae_mm": best2["mae_mm"],
                       "best_mae_mm": best_mae, "variant": best2["variant"]})  # fmt: skip
        if round_ == len(EXTENSIONS["n_event"]) or not _extend(grid, chosen, round_):
            break
    chosen |= VARIANTS[best2["variant"]] | {"variant": best2["variant"]}
    edges = [k for k in GRID if k in chosen and _on_edge(chosen[k], grid[k])]
    results = {
        "stations": st.height,
        "days": len(days_idx),
        "rounds": rounds,
        "stage1": stage1,
        "stage2": stage2,
        "chosen": chosen,
        "still_on_edge": edges,
        "best_mae_mm": best_mae,
        "chosen_mae_mm": best2["mae_mm"],
    }
    (paths.processed() / "h10_armb_calibration.json").write_text(json.dumps(results, indent=2))
    return results


def loo_predictions(arm: str) -> pl.DataFrame:
    """Leave-one-out predictions of arm B, B′ or C at every XEMA station, all days.

    The held-out station's distance to itself is infinite, so it drops out of the weights, the
    regression and (arm C) the residual mean.
    """
    from rovellons import rain_arms

    days, P, st = rain_arms._station_inputs(rain_arms.ARMS.get(arm, ("xema",)))
    is_xema = st["network"] == "xema"
    target = np.flatnonzero(is_xema.to_numpy())
    x, y = terrain._TO_UTM.transform(st["lon"].to_numpy(), st["lat"].to_numpy())
    x, y = np.asarray(x), np.asarray(y)
    dist = np.hypot(x[target, None] - x[None, :], y[target, None] - y[None, :])
    dist[np.arange(len(target)), target] = np.inf
    z = st["altitude_m"].to_numpy().astype(float)
    prm = rain_arms.calibrated_params()
    out = np.full((len(days), len(target)), np.nan)
    if arm == "C":
        lat, lon = st["lat"].to_numpy(), st["lon"].to_numpy()
        era = rain_arms.era5_at(lat, lon, days)
        resid = P - era
        for d in range(len(days)):
            ok = np.isfinite(resid[d])
            w = interp.adaptive_weights(dist[:, ok], prm.alpha_amount, prm.n_amount, prm)
            with np.errstate(invalid="ignore", divide="ignore"):
                r = (w * resid[d][ok]).sum(1) / w.sum(1)
            out[d] = np.maximum(era[d, target] + np.nan_to_num(r), 0.0)
    else:
        smoothed = interp.smooth(P, prm.st, mode=prm.smoothing)
        for d in range(len(days)):
            out[d] = interp.interpolate_day(dist, z[target], z, P[d], smoothed[d], prm)
    names = [s.split(":", 1)[1] for s in st["station"].to_numpy()[target]]
    return pl.DataFrame(
        {
            "station": np.tile(names, len(days)),
            "date": np.repeat(np.array(days, dtype="datetime64[D]"), len(target)),
            "pred": out.ravel(),
        }
    ).with_columns(pl.col("date").cast(pl.Date))


# ---------------------------------------------------------------- H10b (pre-registered)

RAIN_COLUMNS = ("p_28d", "wet_28d", "p_season", "p_oct")
H10B_WINS, H10B_MARGIN = 8, 0.005  # ≥ 8 of 10 folds and ≥ 0.5% lower pooled deviance
STATION_ARMS = ("B", "C", "D")


def arm_daily_cells(arm: str) -> tuple[list, np.ndarray, np.ndarray]:
    """Daily rain per cell (days × cells) and the cell ids, for arms B, B′, C (built) and D."""
    import xarray as xr

    if arm == "D":
        from rovellons import rain_arms
        from rovellons.ingest import rocio

        cells, _, _ = rain_arms._cells()
        r = rocio.load()
        valid = np.isfinite(r.precipitation.isel(time=0).values.ravel())
        idx, _ = grid.nearest_point(
            cells["cell_lat"].to_numpy(),
            cells["cell_lon"].to_numpy(),
            r.lat.values.ravel()[valid],
            r.lon.values.ravel()[valid],
        )
        flat = np.flatnonzero(valid)[idx]
        values = r.precipitation.values.reshape(r.sizes["time"], -1)[:, flat]
        days = [d.astype("datetime64[D]").item() for d in r.time.values]
        return days, values.astype(float), cells["cell"].to_numpy()
    with xr.open_dataset(paths.processed() / f"rain_arm_{arm}.nc", engine="h5netcdf") as ds:
        days = [d.astype("datetime64[D]").item() for d in ds.date.values]
        return days, ds.p_mm.values.astype(float), ds.cell.values


def h10b_rows(columns: list[str]) -> pl.DataFrame:
    """Training cell-weeks with effort whose weather windows end by 2022-12-31."""
    from rovellons import baselines

    rows = baselines.training_rows(columns)
    return rows.filter(pl.col("week_start") <= date(2023, 1, 1))  # cutoff ≤ 2022-12-31


def with_arm_rain(rows: pl.DataFrame, arm: str) -> pl.DataFrame:
    """``rows`` with the M1 rain inputs recomputed from the arm's daily rain per cell."""
    if arm == "A":
        return rows
    return with_rain(rows, *arm_daily_cells(arm))


def with_rain(rows: pl.DataFrame, days: list, rain: np.ndarray, cells: np.ndarray) -> pl.DataFrame:
    """``rows`` with the M1 rain inputs recomputed from daily rain per cell (days × cells)."""
    from rovellons import rain_arms

    weeks = sorted(rows["week_start"].unique().to_list())
    feats = rain_arms.rain_features(days, rain, weeks)
    col = {int(c): j for j, c in enumerate(cells)}
    wk = {w: i for i, w in enumerate(weeks)}
    ci = np.array([col[int(c)] for c in rows["cell"].to_numpy()])
    wi = np.array([wk[w] for w in rows["week_start"].to_list()])
    return rows.with_columns(*[pl.Series(k, feats[k][wi, ci]) for k in RAIN_COLUMNS])


def h10b_decision(beats: dict[str, bool], ties: dict[str, bool]) -> str:
    """Pre-registered H10 rule over the station arms B, C, D."""
    if any(beats[a] for a in STATION_ARMS):
        return "supported"
    if all(ties[a] for a in STATION_ARMS):
        return "not-supported"
    return "inconclusive"


def run_h10b() -> dict:
    from rovellons import baselines, effects, hypothesis_tests, models

    lam = models.tuned_lams()
    base_rows = h10b_rows(models.COLUMNS)
    months = baselines.PRIMARY_MONTHS
    fold_dev, pooled, contrast = {}, {}, {}
    for arm in ("A", "B", "Bp", "C", "D"):
        rows = with_arm_rain(base_rows, arm)
        oof = baselines.out_of_fold(rows, "spatial_fold", ["m"], {"m": models.gam_predictor(lam)})
        fold_dev[arm] = hypothesis_tests._fold_deviances(oof, "m", months)
        sub = oof.filter(pl.col("week_start").dt.month().is_in(months))
        pooled[arm] = metrics.binomial_deviance(
            sub["n_pres_obsdays"].to_numpy(), sub["n_bg_obsdays"].to_numpy(), sub["pred_m"]
        )
        X, y, w = models.expand(rows)
        gam = models.gam(lam).fit(X, y, weights=w)
        c = effects.linear_contrast(gam, models.features(rows), "28-day rain", models.RAIN)
        contrast[arm] = {k: c[k] for k in ("x_lo", "x_hi", "estimate", "lo", "hi")}
    beats, ties, compare = {}, {}, {}
    for arm in ("B", "Bp", "C", "D"):
        wins = sum(fold_dev[arm][f] < fold_dev["A"][f] for f in fold_dev["A"])
        gain = (pooled["A"] - pooled[arm]) / pooled["A"]
        beats[arm] = wins >= H10B_WINS and gain >= H10B_MARGIN
        ties[arm] = gain < H10B_MARGIN and wins <= 5
        compare[arm] = {"folds_won": wins, "pooled_gain": gain, "beats_A": beats[arm],
                        "A_beats_or_ties": ties[arm]}  # fmt: skip
    results = {
        "rows": base_rows.height,
        "presence_cell_weeks": int(base_rows["pres"].sum()),
        "pooled_deviance_sep_dec": pooled,
        "fold_deviance_sep_dec": fold_dev,
        "versus_A": compare,
        "rain_contrast_28d": contrast,
        "decision": h10b_decision(beats, ties),
        "sensitivity_Bp_beats_A": beats["Bp"],
    }
    (paths.processed() / "h10b.json").write_text(json.dumps(results, indent=2, default=str))
    return {k: v for k, v in results.items() if k != "fold_deviance_sep_dec"}
