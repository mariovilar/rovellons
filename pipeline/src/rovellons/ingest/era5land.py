"""ERA5-Land daily weather for Catalonia (ADR-0013), 0.1° native grid, UTC days.

- Precipitation: Earth Data Hub daily Zarr v3 (``tp``, daily total in m). Standard API key in
  ``~/.netrc`` for ``api.earthdatahub.destine.eu`` (the old ``data.`` host takes only classic keys).
- Tmax / Tmin: Earth Data Hub hourly Zarr v3 (``t2m`` in K), reduced to the daily max / min over
  UTC days, one year at a time. Same ``~/.netrc`` key as precipitation. Each finished year is
  saved under ``edh_t2m_parts/`` and a failed year is retried, so a dropped connection costs one
  year; rerunning with the same ``end`` resumes. The parts are removed once the file is written.

- Dryness (H11): the same hourly Zarr (``t2m``, ``d2m`` in K; ``u10``, ``v10`` in m/s), reduced
  per UTC day to the maximum hourly vapour-pressure deficit (kPa, Tetens saturation pressure
  over water, 0.6108·exp(17.27·T/(T + 237.3)) with T in °C `[INF]`) and the mean and maximum
  hourly 10 m wind speed (m/s, from the components each hour). Resumable parts in
  ``edh_dry_parts/``. Written to ``edh_dry_daily.nc``.

- Summer soil (H12): the same hourly Zarr (``stl1`` in K, ``swvl1`` in m³/m³, layer 1,
  0–7 cm), reduced to daily means over UTC days, June–August only (all H12 uses). Resumable
  parts in ``edh_soil_parts/``. Written to ``edh_soil_daily.nc``.

All are written under data/raw/era5land/ (NetCDF, zlib + shuffle: lossless, ≈8× smaller for
Tmax/Tmin and ≈4× for rain `[DATA: 2026-10-29]`) and read back as one long table by
``load_daily``.
"""

import functools
import os
import shutil
import tempfile
from collections.abc import Callable
from contextlib import contextmanager
from datetime import UTC, date, datetime, timedelta
from pathlib import Path
from time import sleep

import aiohttp
import numpy as np
import pandas as pd
import polars as pl
import xarray as xr

from rovellons import paths
from rovellons.ingest import boundary

START = date(1996, 8, 1)  # 35-day windows and Aug–Jul season of 1997-W01 (ADR-0013)
EDH_URL = "https://api.earthdatahub.destine.eu/era5/era5-land-daily-utc-v1.zarr"
EDH_HOURLY_URL = "https://api.earthdatahub.destine.eu/era5/era5-land-v0.zarr"
GRID_STEP = 0.1
NC_ENCODING = {"zlib": True, "complevel": 4, "shuffle": True}  # lossless
RETRY_WAIT = (30, 60, 120)  # seconds before each retry of a year that failed to download
EDH_HOST = "api.earthdatahub.destine.eu"
TAIL_FILE = "cds_tail.nc"
TAIL_SOURCE = "CDS reanalysis-era5-land"
TEMP_OVERLAP_MAX_K = 0.25  # EDH t2m is within 0.125 K of the CDS (docs/data/sources.md) [DATA]


_temp_netrc: Path | None = None  # set while ``edh_credentials`` owns a temporary netrc


@contextmanager
def edh_credentials():
    """Earth Data Hub credentials for the process, for the duration of the block.

    ``~/.netrc`` when present (local use). Otherwise ``EDH_API_KEY`` (cloud use) goes into a
    temporary netrc with mode 600, pointed to by ``NETRC`` for this process only, and removed on
    exit. The key is never logged. Nested blocks share the outer file. Zarr reads are lazy, so
    wrap the loading too, not only ``_open``.
    """
    global _temp_netrc
    key = os.environ.get("EDH_API_KEY", "").strip()
    if any(c.isspace() for c in key):  # would inject netrc tokens; never echo the key
        raise ValueError("EDH_API_KEY contains whitespace inside the key; check the variable")
    if _temp_netrc or not key or os.environ.get("NETRC") or (Path.home() / ".netrc").exists():
        yield
        return
    fd, name = tempfile.mkstemp(prefix="edh-netrc-")  # created with mode 600
    path = Path(name)
    try:
        with os.fdopen(fd, "w") as f:
            f.write(f"machine {EDH_HOST} login edh password {key}\n")
        path.chmod(0o600)
        _temp_netrc = path
        os.environ["NETRC"] = name
        yield
    finally:
        os.environ.pop("NETRC", None)
        _temp_netrc = None
        path.unlink(missing_ok=True)


def _with_edh[**P, R](fn: Callable[P, R]) -> Callable[P, R]:
    """Run ``fn`` inside ``edh_credentials``."""

    @functools.wraps(fn)
    def wrapper(*args: P.args, **kwargs: P.kwargs) -> R:
        with edh_credentials():
            return fn(*args, **kwargs)

    return wrapper


def bbox(margin: float = 0.2) -> tuple[float, float, float, float]:
    """(south, west, north, east) of Catalonia plus a margin, snapped outwards to the grid."""
    w, s, e, n = boundary.load().bounds
    snap_down = lambda v: np.floor((v - margin) / GRID_STEP) * GRID_STEP  # noqa: E731
    snap_up = lambda v: np.ceil((v + margin) / GRID_STEP) * GRID_STEP  # noqa: E731
    # Clamped at 0°: the westernmost cell centroids (≈0.15° E) are always nearer to the 0.1°
    # column than to 0.0°, and the Zarr uses 0–360° longitudes.
    return (
        round(float(snap_down(s)), 1),
        max(round(float(snap_down(w)), 1), 0.0),
        round(float(snap_up(n)), 1),
        round(float(snap_up(e)), 1),
    )


def _dims(ds: xr.Dataset) -> tuple[str, str, str]:
    time = next(d for d in ("valid_time", "time") if d in ds.dims)
    lat = next(d for d in ("latitude", "lat") if d in ds.dims)
    lon = next(d for d in ("longitude", "lon") if d in ds.dims)
    return time, lat, lon


@_with_edh
def fetch_precip(end: date | None = None) -> Path:
    """Subset the Earth Data Hub Zarr to Catalonia and save it as NetCDF."""
    s, w, n, e = bbox()
    if w < 0:
        raise ValueError(
            "the Zarr uses 0–360° longitudes; a western margin below 0° is unsupported"
        )
    ds = _open(EDH_URL)
    time, lat, lon = _dims(ds)
    lat_slice = slice(n, s) if ds[lat][0] > ds[lat][-1] else slice(s, n)
    tp = ds["tp"].sel(
        {time: slice(str(START), str(end) if end else None), lat: lat_slice, lon: slice(w, e)}
    )
    out = paths.raw("era5land") / "edh_tp_daily.nc"
    _write_nc(
        tp.load()
        .to_dataset()
        .assign_attrs(
            source=EDH_URL,
            retrieved=datetime.now(UTC).isoformat(timespec="seconds"),
            licence="CC-BY-4.0",
        ),
        out,
    )
    return out


def _open(url: str) -> xr.Dataset:
    with edh_credentials():
        return xr.open_dataset(
            url,
            engine="zarr",
            chunks=None,  # lazy without dask; only the Catalonia subset is read
            storage_options={"client_kwargs": {"trust_env": True}},  # reads the netrc
        )


def _open_hourly() -> xr.Dataset:
    return _open(EDH_HOURLY_URL)


def daily_extremes(t2m: xr.DataArray) -> xr.Dataset:
    """Daily max and min (K) of hourly ``t2m`` over UTC days; only days with all 24 hours."""
    time = _dims(t2m.to_dataset(name="t2m"))[0]
    steps = pd.Series(1, index=pd.DatetimeIndex(t2m[time].values))
    per_day = steps.groupby(steps.index.floor("D")).sum()
    full = per_day.index[per_day == 24]
    daily = t2m.resample({time: "1D"})
    return xr.Dataset({"tmax": daily.max(), "tmin": daily.min()}).sel({time: full})


@_with_edh
def fetch_temperature(end: date | None = None) -> Path:
    """Daily Tmax/Tmin of Catalonia from the Earth Data Hub hourly Zarr, one year at a time."""
    s, w, n, e = bbox()
    if w < 0:
        raise ValueError(
            "the Zarr uses 0–360° longitudes; a western margin below 0° is unsupported"
        )
    ds = _open_hourly()
    time, lat, lon = _dims(ds)
    lat_slice = slice(n, s) if ds[lat][0] > ds[lat][-1] else slice(s, n)
    t2m = ds["t2m"].sel({lat: lat_slice, lon: slice(w, e)})
    last = end or pd.Timestamp(ds[time].values[-1]).date()
    raw = paths.raw("era5land")
    parts_root = raw / "edh_t2m_parts"
    parts = parts_root / f"{START}_{last}"  # a run with another period never reuses these
    parts.mkdir(parents=True, exist_ok=True)
    years = []
    for y in range(START.year, last.year + 1):
        part = parts / f"{y}.nc"
        if not part.exists():
            days = slice(str(max(START, date(y, 1, 1))), str(min(last, date(y, 12, 31))))
            _write_nc(daily_extremes(_load_with_retries(t2m.sel({time: days}))), part)
        with xr.open_dataset(part, engine="h5netcdf") as ds_year:
            years.append(ds_year.load())
    out = raw / "edh_t2m_daily.nc"
    _write_nc(
        xr.concat(years, dim=time).assign_attrs(
            source=EDH_HOURLY_URL,
            retrieved=datetime.now(UTC).isoformat(timespec="seconds"),
            licence="CC-BY-4.0",
            method="daily max/min of hourly t2m over UTC days; EDH stores t2m in 0.25 K steps",
        ),
        out,
    )
    shutil.rmtree(parts_root)
    return out


def saturation_kpa(t_c: xr.DataArray) -> xr.DataArray:
    """Saturation vapour pressure over water (kPa), Tetens form, ``t_c`` in °C."""
    return 0.6108 * np.exp(17.27 * t_c / (t_c + 237.3))


def daily_dryness(hourly: xr.Dataset) -> xr.Dataset:
    """Daily max hourly VPD (kPa) and mean / max hourly wind speed (m/s); full UTC days only."""
    time = _dims(hourly)[0]
    vpd = saturation_kpa(hourly["t2m"] - 273.15) - saturation_kpa(hourly["d2m"] - 273.15)
    speed = np.hypot(hourly["u10"], hourly["v10"])
    steps = pd.Series(1, index=pd.DatetimeIndex(hourly[time].values))
    per_day = steps.groupby(steps.index.floor("D")).sum()
    full = per_day.index[per_day == 24]
    out = xr.Dataset(
        {
            "vpd_max": vpd.resample({time: "1D"}).max(),
            "ws_mean": speed.resample({time: "1D"}).mean(),
            "ws_max": speed.resample({time: "1D"}).max(),
        }
    )
    return out.sel({time: full}).astype("float32")


@_with_edh
def fetch_dryness(end: date | None = None) -> Path:
    """Daily VPD and wind of Catalonia from the Earth Data Hub hourly Zarr, one year at a time."""
    s, w, n, e = bbox()
    if w < 0:
        raise ValueError(
            "the Zarr uses 0–360° longitudes; a western margin below 0° is unsupported"
        )
    ds = _open_hourly()
    time, lat, lon = _dims(ds)
    lat_slice = slice(n, s) if ds[lat][0] > ds[lat][-1] else slice(s, n)
    hourly = ds[["t2m", "d2m", "u10", "v10"]].sel({lat: lat_slice, lon: slice(w, e)})
    last = end or pd.Timestamp(ds[time].values[-1]).date()
    raw = paths.raw("era5land")
    parts_root = raw / "edh_dry_parts"
    parts = parts_root / f"{START}_{last}"  # a run with another period never reuses these
    parts.mkdir(parents=True, exist_ok=True)
    years = []
    for y in range(START.year, last.year + 1):
        part = parts / f"{y}.nc"
        if not part.exists():
            days = slice(str(max(START, date(y, 1, 1))), str(min(last, date(y, 12, 31))))
            _write_nc(daily_dryness(_load_with_retries(hourly.sel({time: days}))), part)
            print(f"{y}: done", flush=True)
        with xr.open_dataset(part, engine="h5netcdf") as ds_year:
            years.append(ds_year.load())
    out = raw / "edh_dry_daily.nc"
    _write_nc(
        xr.concat(years, dim=time).assign_attrs(
            source=EDH_HOURLY_URL,
            retrieved=datetime.now(UTC).isoformat(timespec="seconds"),
            licence="CC-BY-4.0",
            method="per UTC day: max of hourly VPD from t2m and d2m (Tetens, kPa); mean and max "
            "of hourly 10 m wind speed from u10 and v10 (m/s)",
        ),
        out,
    )
    shutil.rmtree(parts_root)
    return out


SOIL_MONTHS = (6, 7, 8)


def daily_soil(hourly: xr.Dataset) -> xr.Dataset:
    """Daily mean ``stl1`` (K) and ``swvl1`` (m³/m³) over full UTC days."""
    time = _dims(hourly)[0]
    steps = pd.Series(1, index=pd.DatetimeIndex(hourly[time].values))
    per_day = steps.groupby(steps.index.floor("D")).sum()
    full = per_day.index[per_day == 24]
    daily = hourly[["stl1", "swvl1"]].resample({time: "1D"}).mean()
    return daily.sel({time: full}).astype("float32")


@_with_edh
def fetch_soil(end: date | None = None) -> Path:
    """Daily June–August soil temperature and moisture (layer 1) from the EDH hourly Zarr."""
    s, w, n, e = bbox()
    if w < 0:
        raise ValueError(
            "the Zarr uses 0–360° longitudes; a western margin below 0° is unsupported"
        )
    ds = _open_hourly()
    time, lat, lon = _dims(ds)
    lat_slice = slice(n, s) if ds[lat][0] > ds[lat][-1] else slice(s, n)
    hourly = ds[["stl1", "swvl1"]].sel({lat: lat_slice, lon: slice(w, e)})
    last = end or pd.Timestamp(ds[time].values[-1]).date()
    raw = paths.raw("era5land")
    parts_root = raw / "edh_soil_parts"
    parts = parts_root / f"{START}_{last}"
    parts.mkdir(parents=True, exist_ok=True)
    years = []
    for y in range(START.year, last.year + 1):
        first = max(START, date(y, SOIL_MONTHS[0], 1))
        stop = min(last, date(y, SOIL_MONTHS[-1], 31))
        if first > stop:
            continue
        part = parts / f"{y}.nc"
        if not part.exists():
            days = slice(str(first), str(stop))
            _write_nc(daily_soil(_load_with_retries(hourly.sel({time: days}))), part)
            print(f"{y}: done", flush=True)
        with xr.open_dataset(part, engine="h5netcdf") as ds_year:
            years.append(ds_year.load())
    out = raw / "edh_soil_daily.nc"
    _write_nc(
        xr.concat(years, dim=time).assign_attrs(
            source=EDH_HOURLY_URL,
            retrieved=datetime.now(UTC).isoformat(timespec="seconds"),
            licence="CC-BY-4.0",
            method="daily means over UTC days of hourly stl1 and swvl1 (layer 1, 0-7 cm), "
            "June-August only",
        ),
        out,
    )
    shutil.rmtree(parts_root)
    return out


def _load_with_retries(lazy: xr.DataArray) -> xr.DataArray:
    """Load a lazy subset; retry after a dropped connection or a timeout, waiting ``RETRY_WAIT``."""
    for wait in (*RETRY_WAIT, None):
        try:
            return lazy.compute()  # a new array each try; ``lazy`` stays lazy
        except FileNotFoundError, PermissionError:
            raise
        except OSError, aiohttp.ClientConnectionError, aiohttp.ClientPayloadError:
            # TimeoutError is an OSError; the first full run died on one after 65 min.
            if wait is None:
                raise
            sleep(wait)


def _write_part(ds: xr.Dataset, out: Path) -> Path:
    """Write ``ds`` losslessly compressed to ``out`` with a ``.part`` suffix; return that path."""
    tmp = out.with_suffix(".part")
    ds.drop_encoding().to_netcdf(
        tmp, engine="h5netcdf", encoding={v: NC_ENCODING for v in ds.data_vars}
    )
    return tmp


def _write_nc(ds: xr.Dataset, out: Path) -> None:
    """Write ``ds`` losslessly compressed; atomic through a ``.part`` file."""
    _write_part(ds, out).replace(out)


def point_id(lat: np.ndarray, lon: np.ndarray) -> np.ndarray:
    """Stable integer id of a 0.1° grid point."""
    return (np.round(lat * 10).astype(np.int64) + 900) * 10_000 + (
        np.round(lon * 10).astype(np.int64) + 1_800
    )


def _to_long(da: xr.DataArray, name: str) -> pl.DataFrame:
    time, lat, lon = _dims(da.to_dataset(name="v"))
    da = da.transpose(time, lat, lon)
    t, y, x = (da[d].values for d in (time, lat, lon))
    tt, yy, xx = np.meshgrid(t, y, x, indexing="ij")
    return pl.DataFrame(
        {
            "date": tt.ravel().astype("datetime64[D]"),
            "lat": np.round(yy.ravel().astype(float), 1),
            "lon": np.round(xx.ravel().astype(float), 1),
            name: da.values.ravel().astype(float),
        }
    ).with_columns(pl.col(name).fill_nan(None))


def _days(da: xr.DataArray) -> np.ndarray:
    """The UTC days of ``da``'s time axis (``datetime64[D]``)."""
    return da[_dims(da.to_dataset(name="v"))[0]].values.astype("datetime64[D]")


def _days_between(da: xr.DataArray, first: date | None, last: date | None) -> xr.DataArray:
    """``da`` on the days ``first`` … ``last`` (each optional, both inclusive)."""
    if first is None and last is None:
        return da
    days = _days(da)
    keep = np.ones(len(days), dtype=bool)
    if first is not None:
        keep &= days >= np.datetime64(first, "D")
    if last is not None:
        keep &= days <= np.datetime64(last, "D")
    return da.isel({_dims(da.to_dataset(name="v"))[0]: keep})


def _complete_points(arrays: dict[str, xr.DataArray]) -> tuple[pl.DataFrame, date | None]:
    """The ``lat``, ``lon`` that the whole-period join of ``load_daily`` keeps (every value present
    on every day all files share, after the same rounding of the coordinates) and the last shared
    day, computed on the gridded arrays without building the long table [INF].

    Without a shared day the whole table's join keeps no row, so no point and no last day (the
    whole path then returns an empty table); the same is returned here."""
    shared = functools.reduce(np.intersect1d, [_days(da) for da in arrays.values()])
    if not len(shared):
        return pl.DataFrame(schema={"lat": pl.Float64, "lon": pl.Float64}), None
    masks = None
    for name, da in arrays.items():
        time, lat, lon = _dims(da.to_dataset(name="v"))
        ok = da.isel({time: np.isin(_days(da), shared)}).notnull().all(time).transpose(lat, lon)
        yy, xx = np.meshgrid(ok[lat].values, ok[lon].values, indexing="ij")
        mask = pl.DataFrame(
            {
                "lat": np.round(yy.ravel().astype(float), 1),
                "lon": np.round(xx.ravel().astype(float), 1),
                name: ok.values.ravel(),
            }
        )
        masks = mask if masks is None else masks.join(mask, on=["lat", "lon"], how="inner")
    complete = masks.filter(pl.all_horizontal(list(arrays))).select("lat", "lon")
    return complete, shared[-1].astype(object)


def load_daily(first: date | None = None, last: date | None = None) -> tuple[pl.DataFrame, dict]:
    """One row per grid point and day: p_mm, tmax_c, tmin_c. Sea points are dropped.

    Days after ``edh_end()`` come from ``cds_tail.nc`` when it exists (``cds.fetch_tail``); the
    provenance then has a ``tail`` entry. Days up to ``edh_end()`` always come from the Earth
    Data Hub files. Returns the table and a provenance dict.

    With ``first`` and/or ``last`` only the days ``first`` … ``last`` (inclusive) become rows: the
    rows of the whole table on those days, with the same points (those complete over the whole
    period, found on the gridded arrays) and the same checks of the tail. The provenance's
    ``first_day`` and ``last_day`` are then those of the returned rows. A process that only loads
    the whole table peaks at 3.90 GB of resident memory [DATA] (2026-11-17, macOS arm64, 622
    points, 1996-08-01 to 2026-11-10); a forecast call needs a few hundred days (plan 4, Task 1b).
    """
    window = first is not None or last is not None
    raw = paths.raw("era5land")
    tp_ds = xr.open_dataset(raw / "edh_tp_daily.nc", engine="h5netcdf")
    p = _to_long(_days_between(tp_ds["tp"], first, last), "p_mm").with_columns(
        (pl.col("p_mm") * 1000).clip(lower_bound=0)
    )
    with xr.open_dataset(raw / "edh_t2m_daily.nc", engine="h5netcdf") as t_ds:
        t_attrs = dict(t_ds.attrs)
        if window:
            complete, edh_last = _complete_points(
                {"p_mm": tp_ds["tp"], "tmax_c": t_ds["tmax"], "tmin_c": t_ds["tmin"]}
            )
        temps = [
            _to_long(_days_between(t_ds[short], first, last).load(), f"{short}_c").with_columns(
                pl.col(f"{short}_c") - 273.15
            )
            for short in ("tmax", "tmin")
        ]
    df = p.join(temps[0], on=["date", "lat", "lon"], how="inner").join(
        temps[1], on=["date", "lat", "lon"], how="inner"
    )
    if not window:
        # Sea points have no ERA5-Land values; keep only points complete over the whole period.
        complete = (
            df.group_by("lat", "lon")
            .agg(
                pl.all_horizontal(pl.col("p_mm", "tmax_c", "tmin_c").is_not_null())
                .all()
                .alias("ok")
            )
            .filter("ok")
            .drop("ok")
        )
    df = df.join(complete, on=["lat", "lon"], how="semi")
    if not window:
        edh_last = df["date"].max()
    tail_prov = None
    if (raw / TAIL_FILE).exists():
        tail, tail_prov = _tail_rows(raw / TAIL_FILE, tp_ds, edh_last, complete)
        if tail is not None:
            if first is not None:
                tail = tail.filter(pl.col("date") >= first)
            if last is not None:
                tail = tail.filter(pl.col("date") <= last)
            df = pl.concat([df, tail.select(df.columns)])
    df = df.with_columns(
        pl.Series("point_id", point_id(df["lat"].to_numpy(), df["lon"].to_numpy()))
    ).select("point_id", "lat", "lon", "date", "p_mm", "tmax_c", "tmin_c")
    provenance = {
        "precip": dict(tp_ds.attrs),
        "temperature": t_attrs,
        "first_day": str(df["date"].min()),
        "last_day": str(df["date"].max()),
        "points": df["point_id"].n_unique(),
    }
    if tail_prov:
        provenance["tail"] = tail_prov
    return df.sort("point_id", "date"), provenance


def _on_edh_grid(tail: xr.Dataset, edh: xr.Dataset) -> xr.Dataset:
    """``tail`` with the exact coordinates of ``edh``; the 0.1° grids must match point by point."""
    t_lat, t_lon = _dims(tail)[1:]
    e_lat, e_lon = _dims(edh)[1:]
    same = all(
        np.array_equal(np.round(tail[t].values, 1), np.round(edh[e].values, 1))
        for t, e in ((t_lat, e_lat), (t_lon, e_lon))
    )
    if not same:
        raise ValueError("the CDS tail is not on the Earth Data Hub grid (latitudes or longitudes)")
    return tail.rename({t_lat: e_lat, t_lon: e_lon}).assign_coords(
        {e_lat: edh[e_lat].values, e_lon: edh[e_lon].values}
    )


def _tail_rows(
    path: Path, edh: xr.Dataset, edh_last: date, complete: pl.DataFrame
) -> tuple[pl.DataFrame | None, dict | None]:
    """Rows of the CDS tail after ``edh_last`` for the points complete in the EDH files."""
    with xr.open_dataset(path, engine="h5netcdf") as ds:
        tail = _on_edh_grid(ds.load(), edh)
    time = _dims(tail)[0]
    first = edh_last + timedelta(days=1)
    tail = tail.sel({time: slice(str(first), None)})
    if tail.sizes[time] == 0:
        return None, None
    days = pd.DatetimeIndex(tail[time].values)
    if not days.equals(pd.date_range(first, periods=len(days), freq="D")):
        raise ValueError(
            f"the CDS tail must continue the Earth Data Hub files without a gap: "
            f"expected {first}, found {days[0].date()}"
        )
    rows = (
        _to_long(tail["tp"], "p_mm")
        .with_columns((pl.col("p_mm") * 1000).clip(lower_bound=0))
        .join(
            _to_long(tail["tmax"], "tmax_c").with_columns(pl.col("tmax_c") - 273.15),
            on=["date", "lat", "lon"],
            how="inner",
        )
        .join(
            _to_long(tail["tmin"], "tmin_c").with_columns(pl.col("tmin_c") - 273.15),
            on=["date", "lat", "lon"],
            how="inner",
        )
        .join(complete, on=["lat", "lon"], how="semi")
    )
    # A point complete in the EDH files must have a tail value on every day: never drop it.
    missing = rows.filter(pl.any_horizontal(pl.col("p_mm", "tmax_c", "tmin_c").is_null()))
    if missing.height:
        n = missing.select("lat", "lon").unique().height
        raise ValueError(
            f"{n} grid point(s) complete in the Earth Data Hub files lack CDS tail values; "
            f"first day {missing['date'].min()}"
        )
    return rows, {"source": TAIL_SOURCE, "first": str(days[0].date()), "last": str(days[-1].date())}


def _last_day(path: Path) -> date:
    with xr.open_dataset(path, engine="h5netcdf") as ds:
        return pd.Timestamp(ds[_dims(ds)[0]].values[-1]).date()


def edh_end() -> date:
    """The last day of the local Earth Data Hub files (the earlier end of rain and temperature)."""
    raw = paths.raw("era5land")
    return min(_last_day(raw / "edh_tp_daily.nc"), _last_day(raw / "edh_t2m_daily.nc"))


def weather_end() -> date:
    """The last day with local weather: the later of the Earth Data Hub files' end and the CDS
    tail's last day. Reads only the time coordinates."""
    end = edh_end()
    tail = paths.raw("era5land") / TAIL_FILE
    return max(end, _last_day(tail)) if tail.exists() else end


def _remote_end(tp: xr.Dataset, hourly_ds: xr.Dataset) -> date:
    """Last day covered by both stores: daily rain, and hourly temperature with all 24 hours."""
    tp_last = pd.Timestamp(tp[_dims(tp)[0]].values[-1])
    h_last = pd.Timestamp(hourly_ds[_dims(hourly_ds)[0]].values[-1])
    h_day = h_last.date() if h_last.hour == 23 else h_last.date() - timedelta(days=1)
    return min(tp_last.date(), h_day)


@_with_edh
def edh_remote_end() -> date:
    """The last day both Earth Data Hub Zarrs cover completely (a full UTC day of 24 hours)."""
    return _remote_end(_open(EDH_URL), _open_hourly())


def _replace_from(path: Path, new: xr.Dataset, since: date, end: date) -> xr.Dataset:
    """The local file at ``path`` with its days from ``since`` replaced by ``new``."""
    with xr.open_dataset(path, engine="h5netcdf") as ds:
        old = ds.load()
    time, lat, lon = _dims(old)
    old_last = pd.Timestamp(old[time].values[-1]).date()
    if old_last > end:
        raise ValueError(f"{path.name} ends on {old_last}, after the remote end {end}")
    n_time, n_lat, n_lon = _dims(new)
    new = new.rename({n_time: time, n_lat: lat, n_lon: lon})
    if not all(
        np.array_equal(np.round(new[d].values, 1), np.round(old[d].values, 1)) for d in (lat, lon)
    ):
        raise ValueError(f"the fetched data are not on the grid of {path.name}")
    new = new.assign_coords({lat: old[lat].values, lon: old[lon].values})
    days = pd.DatetimeIndex(new[time].values)
    if not days.equals(pd.date_range(since, end, freq="D")):
        raise ValueError(f"the fetched data for {path.name} do not cover {since} to {end}")
    kept = old.isel({time: old[time].values < np.datetime64(since)})
    new = new.astype({v: old[v].dtype for v in new.data_vars})
    merged = xr.concat([kept, new[list(old.data_vars)]], dim=time)
    merged.attrs = old.attrs | {"retrieved": datetime.now(UTC).isoformat(timespec="seconds")}
    return merged


@_with_edh
def refresh_edh(since: date) -> date:
    """Re-fetch the Earth Data Hub days from ``since`` and replace them in the local files.

    Rain (daily Zarr) goes to ``edh_tp_daily.nc`` and temperature (hourly Zarr through
    ``daily_extremes``) to ``edh_t2m_daily.nc``, up to the last day both Zarrs cover
    (``edh_remote_end``). Days before ``since`` are kept as they are; both files end on the same
    day; each write is atomic. Returns the new end.
    """
    s, w, n, e = bbox()
    if w < 0:
        raise ValueError(
            "the Zarr uses 0–360° longitudes; a western margin below 0° is unsupported"
        )
    raw = paths.raw("era5land")
    local_end = edh_end()
    if since > local_end + timedelta(days=1):
        raise ValueError(f"since {since} leaves a gap: the local files end on {local_end}")
    tp_ds, hourly_ds = _open(EDH_URL), _open_hourly()
    end = _remote_end(tp_ds, hourly_ds)
    if end < local_end:
        raise ValueError(f"the remote data end on {end}, before the local files ({local_end})")

    def subset(var: xr.DataArray, stop: str) -> xr.DataArray:
        time, lat, lon = _dims(var.to_dataset(name="v"))
        lat_slice = slice(n, s) if var[lat][0] > var[lat][-1] else slice(s, n)
        return var.sel({time: slice(str(since), stop), lat: lat_slice, lon: slice(w, e)})

    tp = _load_with_retries(subset(tp_ds["tp"], str(end))).to_dataset()
    t2m = daily_extremes(_load_with_retries(subset(hourly_ds["t2m"], str(end))))
    tp_path, t_path = raw / "edh_tp_daily.nc", raw / "edh_t2m_daily.nc"
    merged_tp = _replace_from(tp_path, tp, since, end)
    merged_t = _replace_from(t_path, t2m, since, end)
    # Both files are written aside first, then swapped back to back: a failure while writing
    # leaves both on their old day.
    parts = {}
    try:
        for ds, path in ((merged_tp, tp_path), (merged_t, t_path)):
            parts[path] = _write_part(ds, path)
    except BaseException:
        for path in (tp_path, t_path):
            path.with_suffix(".part").unlink(missing_ok=True)
        raise
    for path, part in parts.items():
        part.replace(path)
    return end


def tail_overlap(max_abs_k: float = TEMP_OVERLAP_MAX_K) -> dict:
    """Compare the CDS tail with the Earth Data Hub files on the days both cover.

    ``max_abs_tmax_k`` and ``max_abs_tmin_k`` are in K, ``max_abs_tp_mm`` in mm; ``ok`` holds
    when both temperature differences are at most ``max_abs_k`` (rain does not decide it).
    With no shared day nothing is verified: ``days`` is 0, the maxima are ``None`` and ``ok`` is
    false.
    """
    raw = paths.raw("era5land")
    with (
        xr.open_dataset(raw / "edh_tp_daily.nc", engine="h5netcdf") as tp_ds,
        xr.open_dataset(raw / "edh_t2m_daily.nc", engine="h5netcdf") as t_ds,
        xr.open_dataset(raw / TAIL_FILE, engine="h5netcdf") as tail_ds,
    ):
        tail = _on_edh_grid(tail_ds.load(), t_ds)
        time = _dims(t_ds)[0]
        shared = pd.DatetimeIndex(tail[time].values)
        for ds in (tp_ds, t_ds):
            shared = shared.intersection(pd.DatetimeIndex(ds[time].values))
        if len(shared) == 0:
            return {
                "days": 0,
                "max_abs_tmax_k": None,
                "max_abs_tmin_k": None,
                "max_abs_tp_mm": None,
                "ok": False,
            }
        tail = tail.sel({time: shared})

        def worst(a: xr.DataArray, b: xr.DataArray, scale: float = 1.0) -> float:
            return float(np.nanmax(np.abs(a.values.astype(float) - b.values.astype(float)))) * scale

        tmax = worst(tail["tmax"], t_ds["tmax"].sel({time: shared}))
        tmin = worst(tail["tmin"], t_ds["tmin"].sel({time: shared}))
        tp = worst(tail["tp"], tp_ds["tp"].sel({time: shared}), 1000.0)
    return {
        "days": len(shared),
        "max_abs_tmax_k": tmax,
        "max_abs_tmin_k": tmin,
        "max_abs_tp_mm": tp,
        "ok": bool(tmax <= max_abs_k and tmin <= max_abs_k),
    }
