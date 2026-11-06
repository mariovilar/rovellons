"""H10 (ADR-0017): rain arms and their accuracy at XEMA stations (pre-registered H10a).

Arms A (ERA5-Land) and D (ROCIO_IBEB) use no XEMA data, so they are scored at every XEMA
station as is. Arms B, B′ and C (interpolations) will be scored leave-one-station-out.

- Daily scores only for arms on 00–24 UTC days (A, B, C); D is on 07–07 UTC days.
- Weekly scores for all arms: totals over Monday–Sunday weeks with 7 valid days in both series.
"""

import json
from datetime import date

import numpy as np
import polars as pl

from rovellons import grid, paths, stations, terrain

PERIOD = (date(1996, 8, 1), date(2022, 12, 31))  # ROCIO_IBEB ends 2022-12-31
MIN_DAYS = 1000
WET_MM = 1.0
PERIODS = {"1997–2004": (1997, 2004), "2005–2013": (2005, 2013), "2014–2022": (2014, 2022)}


def xema_stations() -> tuple[pl.DataFrame, pl.DataFrame]:
    """XEMA daily rain in the period, and the stations with ≥ ``MIN_DAYS`` valid days."""
    obs = stations.xema_daily().filter(pl.col("date").is_between(*PERIOD))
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
