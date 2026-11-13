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

from rovellons import frozen, h10, interp, paths, stations, terrain, weather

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


def _interpolate(
    P: np.ndarray,
    st: pl.DataFrame,
    cxy: np.ndarray,
    cz: np.ndarray,
    prm: interp.Params,
    rows: slice | None = None,
    chunk_days: int | None = None,
) -> np.ndarray:
    """Arm-B rain (rows × cells) for ``P[rows]`` (days × stations, NaN missing).

    ``chunk_days`` interpolates the rows in pieces, each smoothed with ``prm.st`` days of
    context on both sides (the window reaches at most ``prm.st`` days), so the output is that of
    one piece [INF]; it bounds the memory of the smoothed array.
    """
    sx, sy = terrain._TO_UTM.transform(st["lon"].to_numpy(), st["lat"].to_numpy())
    sx, sy = np.asarray(sx), np.asarray(sy)
    sz = st["altitude_m"].to_numpy().astype(float)
    lo, hi, _ = (rows or slice(None)).indices(P.shape[0])
    step = hi - lo if chunk_days is None else chunk_days
    out = np.zeros((hi - lo, cxy.shape[0]), dtype="float32")
    for a in range(lo, hi, max(step, 1)):
        b = min(a + step, hi)
        c0, c1 = max(0, a - prm.st), min(P.shape[0], b + prm.st)
        smoothed = interp.smooth(P[c0:c1], prm.st, mode=prm.smoothing)
        for k0 in range(0, cxy.shape[0], CHUNK):
            sl = slice(k0, k0 + CHUNK)
            dist = np.hypot(cxy[sl, 0, None] - sx[None], cxy[sl, 1, None] - sy[None])
            for d in range(a, b):
                out[d - lo, sl] = interp.interpolate_day(
                    dist, cz[sl], sz, P[d], smoothed[d - c0], prm
                )
    return out


def interpolate_cells(
    networks: tuple[str, ...], period: tuple[date, date] = h10.PERIOD
) -> tuple[list, np.ndarray, pl.DataFrame]:
    """Daily rain (days × cells) by the arm-B method from the given networks."""
    cells, cxy, cz = _cells()
    days, P, st = _station_inputs(networks, period)
    return days, _interpolate(P, st, cxy, cz, calibrated_params()), cells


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


def _write(
    days: list,
    rain: np.ndarray,
    cells: pl.DataFrame,
    name: str,
    attrs: dict,
    params: interp.Params | None = None,
) -> str:
    import xarray as xr

    from rovellons.ingest import era5land

    ds = xr.Dataset(
        {"p_mm": (("date", "cell"), rain)},
        coords={"date": np.array(days, dtype="datetime64[D]"), "cell": cells["cell"].to_numpy()},
        attrs={**attrs, "params": json.dumps((params or calibrated_params()).__dict__)},
    )
    out = paths.processed() / name
    era5land._write_nc(ds, out)
    return str(out)


def build(arm: str) -> str:
    """Write ``data/processed/rain_arm_<arm>.nc`` (date × cell, mm, zlib)."""
    days, rain, cells = residual_cells() if arm == "C" else interpolate_cells(ARMS[arm])
    return _write(days, rain, cells, f"rain_arm_{arm}.nc", {"arm": arm, "adr": "ADR-0017"})


XEMA_FILE = "rain_xema.nc"
REVISE_DAYS = 30  # recomputed on every extension: the smoothing window and late corrections
XEMA_COMPLETE_SHARE = 0.8
FROZEN_END = date(2026, 7, 31)  # last day of the M2 build; days up to it are accepted as built
ACTIVE_DAYS = 365


def _frozen_cell_inputs() -> tuple[pl.DataFrame, np.ndarray, np.ndarray]:
    """The frozen study cells (sorted) with point coordinates and mean elevation."""
    cp = pl.read_parquet(paths.processed() / "h3r7_cell_point.parquet")
    elev = pl.read_parquet(paths.processed() / "h3r7_elevation.parquet")
    cast = pl.col("cell").cast(pl.UInt64)
    cells = (
        frozen.cells()
        .select("cell")
        .join(cp.with_columns(cast), on="cell", how="left")
        .join(elev.select(cast, "elev_mean_m"), on="cell", how="left")
        .sort("cell")
    )
    missing = cells.filter(
        pl.col("cell_lat").is_null()
        | pl.col("cell_lon").is_null()
        | pl.col("elev_mean_m").is_null()
    ).height
    if missing:
        raise ValueError(f"{missing} frozen cells lack coordinates or elevation in the data root")
    x, y = terrain._TO_UTM.transform(cells["cell_lon"].to_numpy(), cells["cell_lat"].to_numpy())
    return cells, np.c_[x, y], cells["elev_mean_m"].to_numpy().astype(float)


def _listed_inputs(
    names: list[str], period: tuple[date, date]
) -> tuple[list, np.ndarray, pl.DataFrame]:
    """Days, rain and metadata of exactly the XEMA stations ``names`` (their order of
    ``terrain.stations``), whatever their number of valid days."""
    st = terrain.stations().filter(pl.col("network") == "xema")
    st = st.filter(pl.col("station").is_in(names))
    absent = set(names) - set(st["station"])
    if absent:
        raise ValueError(f"{len(absent)} listed XEMA stations lack metadata, e.g. {min(absent)}")
    obs = stations.xema_daily().filter(
        pl.col("date").is_between(*period) & pl.col("station").is_in(names)
    )
    days, P, _ = h10.station_matrix(obs, st)
    return days, P, st


def _require_days(days: list, first: date, last: date) -> None:
    expected = (last - first).days + 1
    if len(days) != expected or days[0] != first or days[-1] != last:
        raise ValueError(f"XEMA rain has {len(days)} of {expected} days in {first} … {last}")


def build_xema(end: date, stations: list[str] | None = None, chunk_days: int | None = None) -> str:
    """M2's rain (ADR-0021): the arm-B method on XEMA alone, 1 August 1996 to ``end``, on the
    frozen cells.

    ``stations=None``: stations with ≥ ``h10.MIN_DAYS`` valid days in the span, and the
    calibration of ADR-0017 unchanged. With a list: exactly those stations and the frozen
    calibration (``frozen.armb_params``), which a rebuilt data root can read [INF].
    """
    start = h10.PERIOD[0]
    if stations is None:
        days, P, st = _station_inputs(("xema",), (start, end))
        prm = calibrated_params()
    else:
        days, P, st = _listed_inputs(stations, (start, end))
        prm = frozen.armb_params()
    _require_days(days, start, end)  # a day without any station would leave a gap
    cells, cxy, cz = _frozen_cell_inputs()
    rain = _interpolate(P, st, cxy, cz, prm, chunk_days=chunk_days)
    return _write(days, rain, cells, XEMA_FILE, {"arm": "B", "adr": "ADR-0021"}, prm)


def extend_xema(end: date, revise_days: int = REVISE_DAYS) -> dict:
    """Extend ``rain_xema.nc`` to ``end`` with the frozen stations, calibration and cells.

    Days from ``last_day − revise_days + 1`` to the new end are recomputed (with ``prm.st`` days
    of context before them) and replace the old ones; earlier days stay. The file never gets
    shorter: for an ``end`` before its last day only the revise window is recomputed. The result
    equals ``build_xema(end, frozen stations)`` on the days from the revise window on [INF].
    """
    import xarray as xr

    path = paths.processed() / XEMA_FILE
    prm = frozen.armb_params()
    cells, cxy, cz = _frozen_cell_inputs()
    with xr.open_dataset(path, engine="h5netcdf") as ds:
        file_days = ds["date"].values.astype("datetime64[D]")
        if not np.array_equal(ds["cell"].values, cells["cell"].to_numpy()):
            raise ValueError(f"{XEMA_FILE} does not have the frozen cells")
        attrs = dict(ds.attrs)
        old = ds["p_mm"].values
    start = file_days[0].astype(object)
    last_day = file_days[-1].astype(object)
    if len(file_days) != (last_day - start).days + 1:
        raise ValueError(f"{XEMA_FILE} has gaps in its days")
    new_last = max(end, last_day)
    first = max(start, last_day - timedelta(days=revise_days - 1))
    ctx_start = max(start, first - timedelta(days=prm.st))
    days, P, st = _listed_inputs(frozen.xema_stations(), (ctx_start, new_last))
    _require_days(days, ctx_start, new_last)
    fresh = _interpolate(P, st, cxy, cz, prm, rows=slice((first - ctx_start).days, None))
    n_keep = (first - start).days
    total = (new_last - start).days + 1
    rain = np.empty((total, old.shape[1]), dtype="float32")  # the one extra full copy
    rain[:n_keep] = old[:n_keep]
    del old
    rain[n_keep:] = fresh
    all_days = [start + timedelta(days=i) for i in range(total)]
    _write(all_days, rain, cells, XEMA_FILE, attrs, prm)
    return {
        "first_recomputed": first,
        "last_day": new_last,
        "days_added": total - len(file_days),
    }


def last_complete_day(min_share: float = XEMA_COMPLETE_SHARE) -> date:
    """Last day of the unbroken run of complete days that starts after ``FROZEN_END``.

    A frozen station is active on day D if it has a rain value in the ``ACTIVE_DAYS`` days before
    D; D is complete if the stations with a value on D are ≥ ``min_share`` of the active ones
    (owner, 2026-11-13). Days up to ``FROZEN_END`` are accepted as built. The share of all frozen
    stations is not used because many are closed [DATA].
    """
    names = frozen.xema_stations()
    first = FROZEN_END + timedelta(days=1) - timedelta(days=ACTIVE_DAYS)
    obs = stations.xema_daily().filter(pl.col("station").is_in(names) & (pl.col("date") >= first))
    raw_last = stations.xema_daily()["date"].max()
    if obs.height == 0 or raw_last is None or raw_last <= FROZEN_END:
        return FROZEN_END
    n = (raw_last - first).days + 1
    valid = np.zeros((n, len(names)), dtype=bool)
    row = (obs["date"] - first).dt.total_days().to_numpy()
    col = obs["station"].replace_strict(names, range(len(names)), return_dtype=pl.Int64)
    valid[row, col.to_numpy()] = True
    counts = np.vstack([np.zeros((1, len(names)), dtype=int), np.cumsum(valid, axis=0)])
    result = FROZEN_END
    for i in range(ACTIVE_DAYS, n):  # day index i is first + i
        active = int(((counts[i] - counts[i - ACTIVE_DAYS]) > 0).sum())
        if active == 0 or valid[i].sum() < min_share * active:
            break
        result = first + timedelta(days=i)
    return result
