"""Daily rain per H3 cell for the H10 arms B, B′ and C, and their weekly rain features (ADR-0017).

- B: arm-B interpolation of XEMA (calibrated parameters, ``h10_armb_calibration.json``).
- B′: the same with XEMA + AEMET stations (sensitivity; AEMET's 07–07 UTC days are taken as the
  UTC day they start on).
- C: ERA5-Land at the cell's point plus XEMA residuals (station − ERA5-Land at the station's
  point, same UTC day) interpolated as a weighted mean with the amount weights, floored at 0.
  The Daymet precipitation method does not apply to signed residuals [INF].

Weekly rain features follow the weekly table's definitions (``weather.daily_features``); only
the ones M1 uses are computed, on arrays: ``p_28d``, ``wet_28d``, ``p_season``, ``p_oct``.
"""

import json
from datetime import date, timedelta

import numpy as np
import polars as pl

from rovellons import h10, interp, paths, stations, terrain, weather

CHUNK = 1500  # cells per interpolation call (memory)


def rain_features(days: list[date], rain: np.ndarray, weeks: list[date]) -> dict[str, np.ndarray]:
    """``rain``: days × units (mm, complete). Features read on each week's cutoff (the Sunday
    before its Monday): weeks × units."""
    if any((b - a).days != 1 for a, b in zip(days, days[1:], strict=False)):
        raise ValueError("days must be consecutive")
    index = {d: i for i, d in enumerate(days)}
    cut = np.array([index[w - timedelta(days=1)] for w in weeks])
    cs = np.vstack([np.zeros((1, rain.shape[1])), np.cumsum(rain, axis=0)])
    wet = np.vstack([np.zeros((1, rain.shape[1])), np.cumsum(rain >= weather.WET_DAY_MM, axis=0)])
    out = {
        "p_28d": cs[cut + 1] - cs[cut + 1 - 28],
        "wet_28d": wet[cut + 1] - wet[cut + 1 - 28],
    }
    month = np.array([d.month for d in days])
    year = np.array([d.year for d in days])
    season = year - (month < weather.SEASON_START_MONTH)
    start = np.array(
        [index.get(date(int(season[c]), weather.SEASON_START_MONTH, 1), -1) for c in cut]
    )
    if (start < 0).any():
        raise ValueError("rain must start on or before 1 August of the first season")
    out["p_season"] = cs[cut + 1] - cs[start]
    october = np.where((month == 10)[:, None], rain, 0.0)
    co = np.vstack([np.zeros((1, rain.shape[1])), np.cumsum(october, axis=0)])
    out["p_oct"] = co[cut + 1] - co[start]
    if any(np.isnan(v).any() for v in out.values()):
        raise ValueError("missing rain inside a feature window")
    return out


def _cells() -> tuple[pl.DataFrame, np.ndarray, np.ndarray]:
    cp = pl.read_parquet(paths.processed() / "h3r7_cell_point.parquet")
    elev = pl.read_parquet(paths.processed() / "h3r7_elevation.parquet")
    cells = cp.join(elev.select("cell", "elev_mean_m"), on="cell").sort("cell")
    x, y = terrain._TO_UTM.transform(cells["cell_lon"].to_numpy(), cells["cell_lat"].to_numpy())
    return cells, np.c_[x, y], cells["elev_mean_m"].to_numpy().astype(float)


def _station_inputs(
    networks: tuple[str, ...], period: tuple[date, date] = h10.PERIOD
) -> tuple[list, np.ndarray, pl.DataFrame]:
    obs_x, st_x = h10.xema_stations(period)
    obs, st = obs_x, st_x
    if "aemet" in networks:
        all_st = terrain.stations().filter(pl.col("network") == "aemet")
        obs_a = stations.aemet_daily().filter(pl.col("date").is_between(*period))
        keep = obs_a.group_by("station").len().filter(pl.col("len") >= h10.MIN_DAYS)
        obs_a = obs_a.join(keep.select("station"), on="station")
        st_a = all_st.join(keep.select("station"), on="station")
        obs = pl.concat([obs_x.select(obs_a.columns), obs_a])
        st = pl.concat([st_x, st_a])
    obs = obs.with_columns((pl.col("network") + ":" + pl.col("station")).alias("station"))
    st = st.with_columns((pl.col("network") + ":" + pl.col("station")).alias("station"))
    days, P, _ = h10.station_matrix(obs, st)
    return days, P, st


def calibrated_params() -> interp.Params:
    chosen = json.loads((paths.processed() / "h10_armb_calibration.json").read_text())["chosen"]
    fields = {k: v for k, v in chosen.items() if k != "variant"}
    return interp.Params(**fields)


def interpolate_cells(
    networks: tuple[str, ...], period: tuple[date, date] = h10.PERIOD
) -> tuple[list, np.ndarray, pl.DataFrame]:
    """Daily rain (days × cells) by the arm-B method from the given networks."""
    cells, cxy, cz = _cells()
    days, P, st = _station_inputs(networks, period)
    sx, sy = terrain._TO_UTM.transform(st["lon"].to_numpy(), st["lat"].to_numpy())
    sz = st["altitude_m"].to_numpy().astype(float)
    prm = calibrated_params()
    smoothed = interp.smooth(P, prm.st, mode=prm.smoothing)
    out = np.zeros((len(days), cells.height), dtype="float32")
    for c0 in range(0, cells.height, CHUNK):
        sl = slice(c0, c0 + CHUNK)
        dist = np.hypot(
            cxy[sl, 0, None] - np.asarray(sx)[None], cxy[sl, 1, None] - np.asarray(sy)[None]
        )
        for d in range(len(days)):
            out[d, sl] = interp.interpolate_day(dist, cz[sl], sz, P[d], smoothed[d], prm)
    return days, out, cells


ARMS = {"B": ("xema",), "Bp": ("xema", "aemet")}


def era5_at(lat: np.ndarray, lon: np.ndarray, days: list[date]) -> np.ndarray:
    """ERA5-Land daily rain (days × sites) at each site's nearest land point."""
    from rovellons import grid
    from rovellons.ingest import era5land

    daily, _ = era5land.load_daily()
    points = daily.select("point_id", "lat", "lon").unique().sort("point_id")
    idx, _ = grid.nearest_point(lat, lon, points["lat"].to_numpy(), points["lon"].to_numpy())
    wide = daily.pivot(on="point_id", index="date", values="p_mm").sort("date")
    wide = wide.filter(pl.col("date").is_in(days))
    if wide["date"].to_list() != list(days):
        raise ValueError("ERA5-Land lacks some of the requested days")
    order = [str(p) for p in points["point_id"].to_numpy()]
    values = wide.select(order).to_numpy().astype(float)
    return values[:, idx]  # several sites may share a point


def residual_cells() -> tuple[list, np.ndarray, pl.DataFrame]:
    """Arm C: ERA5-Land at each cell plus the weighted mean of XEMA residuals (station − ERA5 at
    the station's point), amount weights of the calibration; floored at 0."""
    cells, cxy, _ = _cells()
    days, P, st = _station_inputs(("xema",))
    resid = P - era5_at(st["lat"].to_numpy(), st["lon"].to_numpy(), days)
    base = era5_at(cells["cell_lat"].to_numpy(), cells["cell_lon"].to_numpy(), days)
    sx, sy = terrain._TO_UTM.transform(st["lon"].to_numpy(), st["lat"].to_numpy())
    prm = calibrated_params()
    out = np.zeros((len(days), cells.height), dtype="float32")
    for c0 in range(0, cells.height, CHUNK):
        sl = slice(c0, c0 + CHUNK)
        dist = np.hypot(
            cxy[sl, 0, None] - np.asarray(sx)[None], cxy[sl, 1, None] - np.asarray(sy)[None]
        )
        for d in range(len(days)):
            ok = np.isfinite(resid[d])
            w = interp.adaptive_weights(dist[:, ok], prm.alpha_amount, prm.n_amount, prm)
            with np.errstate(invalid="ignore", divide="ignore"):
                r = (w * resid[d][ok]).sum(1) / w.sum(1)
            out[d, sl] = np.maximum(base[d, sl] + np.nan_to_num(r), 0.0)
    return days, out, cells


def _write(days: list, rain: np.ndarray, cells: pl.DataFrame, name: str, attrs: dict) -> str:
    import xarray as xr

    from rovellons.ingest import era5land

    ds = xr.Dataset(
        {"p_mm": (("date", "cell"), rain)},
        coords={"date": np.array(days, dtype="datetime64[D]"), "cell": cells["cell"].to_numpy()},
        attrs={**attrs, "params": json.dumps(calibrated_params().__dict__)},
    )
    out = paths.processed() / name
    era5land._write_nc(ds, out)
    return str(out)


def build(arm: str) -> str:
    """Write ``data/processed/rain_arm_<arm>.nc`` (date × cell, mm, zlib)."""
    days, rain, cells = residual_cells() if arm == "C" else interpolate_cells(ARMS[arm])
    return _write(days, rain, cells, f"rain_arm_{arm}.nc", {"arm": arm, "adr": "ADR-0017"})


XEMA_FILE = "rain_xema.nc"


def build_xema(end: date) -> str:
    """M2's rain (ADR-0021): the arm-B method on XEMA alone, 1 August 1996 to ``end``, with the
    calibration of ADR-0017 unchanged. Stations need ≥ ``h10.MIN_DAYS`` valid days in the span."""
    start = h10.PERIOD[0]
    _, P, _ = _station_inputs(("xema",), (start, end))
    expected = (end - start).days + 1
    if P.shape[0] != expected:  # a day without any station would leave a gap in the product
        raise ValueError(f"XEMA rain has {P.shape[0]} of {expected} days in {start} … {end}")
    days, rain, cells = interpolate_cells(("xema",), (start, end))
    return _write(days, rain, cells, XEMA_FILE, {"arm": "B", "adr": "ADR-0021"})
