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

import shutil
from datetime import UTC, date, datetime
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
    return xr.open_dataset(
        url,
        engine="zarr",
        chunks=None,  # lazy without dask; only the Catalonia subset is read
        storage_options={"client_kwargs": {"trust_env": True}},  # reads ~/.netrc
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


def _write_nc(ds: xr.Dataset, out: Path) -> None:
    """Write ``ds`` losslessly compressed; atomic through a ``.part`` file."""
    tmp = out.with_suffix(".part")
    ds.drop_encoding().to_netcdf(
        tmp, engine="h5netcdf", encoding={v: NC_ENCODING for v in ds.data_vars}
    )
    tmp.replace(out)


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


def load_daily() -> tuple[pl.DataFrame, dict]:
    """One row per grid point and day: p_mm, tmax_c, tmin_c. Sea points are dropped.

    Returns the table and a provenance dict.
    """
    raw = paths.raw("era5land")
    tp_ds = xr.open_dataset(raw / "edh_tp_daily.nc", engine="h5netcdf")
    p = _to_long(tp_ds["tp"], "p_mm").with_columns((pl.col("p_mm") * 1000).clip(lower_bound=0))
    with xr.open_dataset(raw / "edh_t2m_daily.nc", engine="h5netcdf") as t_ds:
        t_attrs = dict(t_ds.attrs)
        temps = [
            _to_long(t_ds[short].load(), f"{short}_c").with_columns(pl.col(f"{short}_c") - 273.15)
            for short in ("tmax", "tmin")
        ]
    df = p.join(temps[0], on=["date", "lat", "lon"], how="inner").join(
        temps[1], on=["date", "lat", "lon"], how="inner"
    )
    # Sea points have no ERA5-Land values; keep only points complete over the whole period.
    complete = (
        df.group_by("lat", "lon")
        .agg(pl.all_horizontal(pl.col("p_mm", "tmax_c", "tmin_c").is_not_null()).all().alias("ok"))
        .filter("ok")
        .drop("ok")
    )
    df = df.join(complete, on=["lat", "lon"], how="semi")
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
    return df.sort("point_id", "date"), provenance
