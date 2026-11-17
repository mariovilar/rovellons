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

from rovellons import frozen, grid, h10, interp, paths, stations, terrain, weather

CHUNK = 1500  # cells per interpolation call of the research paths (memory is not bounded)
# Cells per call on the frozen-station path (``extend_xema``, ``build_xema(stations=[…])``): the
# lever that bounds the rain step's memory, with bit-identical output (each cell is interpolated
# alone [INF]). [DATA] 2026-11-14, macOS (Darwin 25.6.0, arm64), full build to 2026-07-31: peak RSS
# 5.85 GB at 1500 cells and 3.19 GB at 500. [DATA] 2026-11-16, same machine, the whole
# ``rovellons update`` process (``/usr/bin/time -l``): peak RSS 7.24 GB (``--full``, 922 s), 6.17 GB
# and 6.65 GB (incremental runs) at 1500 cells; 4.78 GB after the change (incremental run, status
# ``no-change``, same bundle hash as before). The ``--full`` run of 2026-11-16 (733 s, status
# ``no-change``) peaked at 7.44 GB: this constant does not bound the full run's peak.
# [DATA] 2026-11-16, same machine, ``extend_xema`` alone in its own process (``ru_maxrss``): 5.41 GB
# at 1500 cells, 2.73 GB at 500, output file byte-identical. 181 of the 236 frozen stations
# reported in October 2026 [DATA] (``data/raw/xema``, read 2026-11-13).
FROZEN_CELL_CHUNK = 500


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
    cell_chunk: int | None = None,
) -> np.ndarray:
    """Arm-B rain (rows × cells) for ``P[rows]`` (days × stations, NaN missing).

    ``chunk_days`` interpolates the rows in pieces, each smoothed with ``prm.st`` days of
    context on both sides (the window reaches at most ``prm.st`` days), so the output is that of
    one piece [INF]. It only bounds the smoothed array (a few MB); it does not bound the peak
    memory of the build: [DATA] 2026-11-13/14, macOS (Darwin 25.6.0, arm64), 1996-08-01 to
    2026-07-31 on 6,455 cells and 236 stations, peak RSS 5.85 GB at 1500 and 6.40 GB at 1000,
    with identical output.

    ``cell_chunk`` (default ``CHUNK``; the frozen-station paths pass ``FROZEN_CELL_CHUNK``) is
    the number of cells per call of
    ``interp.interpolate_day`` and is the lever that bounds the peak: [DATA] 2026-11-14, same
    machine, 2,191 days, peak RSS 6.42 GB at 1500 cells and 2.74 GB at 500, bit-identical
    output (each cell is interpolated independently of the others [INF]).
    Full build with 500 cells: peak RSS 3.19 GB, output equal to the frozen file [DATA].
    """
    sx, sy = terrain._TO_UTM.transform(st["lon"].to_numpy(), st["lat"].to_numpy())
    sx, sy = np.asarray(sx), np.asarray(sy)
    sz = st["altitude_m"].to_numpy().astype(float)
    lo, hi, _ = (rows or slice(None)).indices(P.shape[0])
    step = hi - lo if chunk_days is None else chunk_days
    cells = max(cell_chunk or CHUNK, 1)
    out = np.zeros((hi - lo, cxy.shape[0]), dtype="float32")
    for a in range(lo, hi, max(step, 1)):
        b = min(a + step, hi)
        c0, c1 = max(0, a - prm.st), min(P.shape[0], b + prm.st)
        smoothed = interp.smooth(P[c0:c1], prm.st, mode=prm.smoothing)
        for k0 in range(0, cxy.shape[0], cells):
            sl = slice(k0, k0 + cells)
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
FILL_CHECK_TOL_MM = 0.2  # sub-daily vs daily totals differ by at most 0.1 mm [DATA]
FILL_CHECK_SHARE = 0.95


class FillMismatch(ValueError):
    """The sub-daily totals of the reference day do not match the daily mirror."""


def station_rain() -> pl.DataFrame:
    """Daily rain of all XEMA stations: ``station``, ``date``, ``p_mm``, ``source``.

    The daily mirror (``stations.xema_daily``, source ``daily``) plus the sub-daily day totals
    (source ``subdaily``) for station-days the mirror lacks and whose date is after
    ``FROZEN_END``; the mirror's value wins, and days up to ``FROZEN_END`` are never filled from
    the sub-daily data. This does not keep every frozen day of ``rain_xema.nc`` as built: the
    first ``extend_xema`` from ``FROZEN_END`` recomputed the frozen build's last ``REVISE_DAYS``
    days once, with complete smoothing windows (ADR-0023, decision 2). One row per station and
    date.
    """
    from rovellons.ingest import xema

    daily = stations.xema_daily().select("station", "date", "p_mm", pl.lit("daily").alias("source"))
    extra = (
        xema.read_subdaily()
        .filter(pl.col("date") > FROZEN_END)
        .join(daily.select("station", "date"), on=["station", "date"], how="anti")
        .select("station", "date", "p_mm", pl.lit("subdaily").alias("source"))
    )
    return pl.concat([daily, extra.cast(daily.schema)])


def _frozen_cell_inputs(centres: bool = False) -> tuple[pl.DataFrame, np.ndarray, np.ndarray]:
    """The frozen study cells (sorted) with point coordinates and mean elevation.

    The coordinates come from ``h3r7_cell_point.parquet`` (``build_xema``, unchanged), or with
    ``centres`` from the cells' H3 centres (``grid.centroids``, the values ``table.build`` writes
    to that file), so ``extend_xema`` does not depend on the file holding every frozen cell
    (ADR-0023 open point 2). [DATA] 2026-11-17, data clone: the centres equal the file's
    ``cell_lat``, ``cell_lon`` bit for bit on all 6,455 frozen cells.
    """
    cast = pl.col("cell").cast(pl.UInt64)
    cells = frozen.cells().select("cell")
    if centres:
        lat, lon = grid.centroids(cells["cell"].to_numpy())
        cells = cells.with_columns(pl.Series("cell_lat", lat), pl.Series("cell_lon", lon))
    else:
        cp = pl.read_parquet(paths.processed() / "h3r7_cell_point.parquet")
        cells = cells.join(cp.with_columns(cast), on="cell", how="left")
    elev = pl.read_parquet(paths.processed() / "h3r7_elevation.parquet")
    cells = cells.join(elev.select(cast, "elev_mean_m"), on="cell", how="left").sort("cell")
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
    names: list[str], period: tuple[date, date], rain: pl.DataFrame | None = None
) -> tuple[list, np.ndarray, pl.DataFrame]:
    """Days, rain and metadata of exactly the XEMA stations ``names`` (their order of
    ``terrain.stations``), whatever their number of valid days. ``rain`` (``station``, ``date``,
    ``p_mm``) defaults to the daily mirror."""
    st = terrain.stations().filter(pl.col("network") == "xema")
    st = st.filter(pl.col("station").is_in(names))
    absent = set(names) - set(st["station"])
    if absent:
        raise ValueError(f"{len(absent)} listed XEMA stations lack metadata, e.g. {min(absent)}")
    obs = (stations.xema_daily() if rain is None else rain).filter(
        pl.col("date").is_between(*period) & pl.col("station").is_in(names)
    )
    days, P, _ = h10.station_matrix(obs, st)
    return days, P, st


def _require_days(days: list, first: date, last: date) -> None:
    expected = (last - first).days + 1
    if len(days) != expected or days[0] != first or days[-1] != last:
        raise ValueError(f"XEMA rain has {len(days)} of {expected} days in {first} … {last}")


def build_xema(
    end: date,
    stations: list[str] | None = None,
    chunk_days: int | None = None,
    cell_chunk: int | None = None,
) -> str:
    """M2's rain (ADR-0021): the arm-B method on XEMA alone, 1 August 1996 to ``end``, on the
    frozen cells.

    ``stations=None``: stations with ≥ ``h10.MIN_DAYS`` valid days in the span, and the
    calibration of ADR-0017 unchanged. With a list: exactly those stations and the frozen
    calibration (``frozen.armb_params``), which a rebuilt data root can read [INF]. ``chunk_days``
    and ``cell_chunk`` (cells per call) are passed to ``_interpolate``; only ``cell_chunk`` bounds
    the memory (see there). Its default is ``FROZEN_CELL_CHUNK`` with a station list and ``CHUNK``
    without.
    """
    start = h10.PERIOD[0]
    if stations is None:
        days, P, st = _station_inputs(("xema",), (start, end))
        prm = calibrated_params()
    else:
        days, P, st = _listed_inputs(stations, (start, end))
        prm = frozen.armb_params()
        cell_chunk = cell_chunk or FROZEN_CELL_CHUNK
    _require_days(days, start, end)  # a day without any station would leave a gap
    cells, cxy, cz = _frozen_cell_inputs()
    rain = _interpolate(P, st, cxy, cz, prm, chunk_days=chunk_days, cell_chunk=cell_chunk)
    return _write(days, rain, cells, XEMA_FILE, {"arm": "B", "adr": "ADR-0021"}, prm)


def extend_xema(end: date, revise_days: int = REVISE_DAYS) -> dict:
    """Extend ``rain_xema.nc`` to ``end`` with the frozen stations, calibration and cells.

    Days from ``last_day − revise_days + 1`` to the new end are recomputed (with ``prm.st`` days
    of context before them) and replace the old ones; earlier days stay. The file never gets
    shorter: for an ``end`` before its last day only the revise window is recomputed. The result
    equals ``build_xema(end, frozen stations)`` on the days from the revise window on [INF].

    Station rain is read through ``station_rain()``, so holes filled from the sub-daily data
    count; the file attribute ``subdaily_days`` (JSON list of ISO dates) lists the days where at
    least one frozen station's value came from it. The cells are placed at their H3 centres
    (``_frozen_cell_inputs(centres=True)``), not read from ``h3r7_cell_point.parquet``.
    """
    import xarray as xr

    path = paths.processed() / XEMA_FILE
    prm = frozen.armb_params()
    cells, cxy, cz = _frozen_cell_inputs(centres=True)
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
    names = frozen.xema_stations()
    rain_in = station_rain()
    days, P, st = _listed_inputs(names, (ctx_start, new_last), rain_in)
    _require_days(days, ctx_start, new_last)
    from_subdaily = (
        rain_in.filter(
            (pl.col("source") == "subdaily")
            & pl.col("station").is_in(names)
            & pl.col("date").is_between(start, new_last)
        )["date"]
        .unique()
        .sort()
    )
    attrs["subdaily_days"] = json.dumps([d.isoformat() for d in from_subdaily])
    fresh = _interpolate(
        P,
        st,
        cxy,
        cz,
        prm,
        rows=slice((first - ctx_start).days, None),
        cell_chunk=FROZEN_CELL_CHUNK,
    )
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


def _day_status(min_share: float) -> tuple[date, list[bool]]:
    """Completeness of each day from ``FROZEN_END + 1`` to the last day of ``station_rain()``,
    for the frozen stations: ``(first day, flags)``. Empty flags when there is nothing after
    ``FROZEN_END``."""
    names = frozen.xema_stations()
    first = FROZEN_END + timedelta(days=1) - timedelta(days=ACTIVE_DAYS)
    rain = station_rain()
    obs = rain.filter(pl.col("station").is_in(names) & (pl.col("date") >= first))
    raw_last = rain["date"].max()
    if obs.height == 0 or raw_last is None or raw_last <= FROZEN_END:
        return FROZEN_END + timedelta(days=1), []
    n = (raw_last - first).days + 1
    valid = np.zeros((n, len(names)), dtype=bool)
    row = (obs["date"] - first).dt.total_days().to_numpy()
    col = obs["station"].replace_strict(names, range(len(names)), return_dtype=pl.Int64)
    valid[row, col.to_numpy()] = True
    counts = np.vstack([np.zeros((1, len(names)), dtype=int), np.cumsum(valid, axis=0)])
    flags = []
    for i in range(ACTIVE_DAYS, n):  # day index i is first + i
        active = int(((counts[i] - counts[i - ACTIVE_DAYS]) > 0).sum())
        flags.append(active > 0 and valid[i].sum() >= min_share * active)
    return FROZEN_END + timedelta(days=1), flags


def last_complete_day(min_share: float = XEMA_COMPLETE_SHARE) -> date:
    """Last day of the unbroken run of complete days that starts after ``FROZEN_END``.

    A frozen station is active on day D if it has a rain value in the ``ACTIVE_DAYS`` days before
    D; D is complete if the stations with a value on D are ≥ ``min_share`` of the active ones
    (owner, 2026-11-13). Days up to ``FROZEN_END`` are accepted as built. The share of all frozen
    stations is not used because many are closed [DATA]. Values come from ``station_rain()``.
    """
    start, flags = _day_status(min_share)
    result = FROZEN_END
    for k, ok in enumerate(flags):
        if not ok:
            break
        result = start + timedelta(days=k)
    return result


def holes(min_share: float = XEMA_COMPLETE_SHARE) -> list[date]:
    """Days after ``FROZEN_END`` that are not complete in ``station_rain()`` and have a later
    complete day. The thin days at the end of the mirror (its normal delay) are not holes."""
    start, flags = _day_status(min_share)
    last_ok = max((k for k, ok in enumerate(flags) if ok), default=-1)
    return [start + timedelta(days=k) for k in range(last_ok) if not flags[k]]


def fill_holes() -> dict:
    """Fill the ``holes()`` of the daily mirror from the sub-daily data (ADR-0021 inputs).

    With no holes nothing is fetched: ``{"holes": [], "filled": [], "check": None}``. Otherwise
    the holes and one reference day (the last complete day before the first hole) are fetched.
    The reference day's sub-daily totals are compared with the mirror's, station by station; the
    check passes if at least ``FILL_CHECK_SHARE`` of the stations with both values differ by at
    most ``FILL_CHECK_TOL_MM`` (sub-daily and daily totals agree within 0.1 mm [DATA]).

    A failed check raises ``FillMismatch`` (day, number of stations, share within tolerance) and
    removes the holes' days from the sub-daily file; the reference day's totals stay. A failed
    fetch raises and leaves the file unchanged. ``filled`` lists the holes that are complete
    afterwards.
    """
    from rovellons.ingest import xema

    todo = holes()
    if not todo:
        return {"holes": [], "filled": [], "check": None}
    ref = last_complete_day()
    xema.fetch_subdaily_rain([*todo, ref])
    sub = xema.read_subdaily().filter(pl.col("date") == ref).select("station", "p_mm")
    daily = stations.xema_daily().filter(pl.col("date") == ref).select("station", "p_mm")
    both = sub.join(daily, on="station", suffix="_daily")
    n = both.height
    within = int(((both["p_mm"] - both["p_mm_daily"]).abs() <= FILL_CHECK_TOL_MM).sum())
    share = within / n if n else 0.0
    check = {"day": ref, "stations": n, "share_within_tol": share, "ok": share >= FILL_CHECK_SHARE}
    if not check["ok"]:
        xema.drop_subdaily_days(todo)
        raise FillMismatch(
            f"sub-daily and daily rain disagree on {ref}: {n} stations, "
            f"share within {FILL_CHECK_TOL_MM} mm = {share:.3f} (needs {FILL_CHECK_SHARE})"
        )
    remaining = set(holes())
    return {"holes": todo, "filled": [d for d in todo if d not in remaining], "check": check}
