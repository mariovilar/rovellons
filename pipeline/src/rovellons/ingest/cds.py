"""ERA5-Land live tail from the Climate Data Store (CDS), for the days Earth Data Hub lacks.

Earth Data Hub updates its Zarrs about once a month (ADR-0013, ``docs/data/sources.md``), so the
newest days come from the CDS ``reanalysis-era5-land`` hourly product and are saved in
``data/raw/era5land/cds_tail.nc``. ``era5land.load_daily`` appends them after the last Earth Data
Hub day, and ``era5land.refresh_edh`` replaces them with Earth Data Hub values once those exist.

Day definitions follow Earth Data Hub (UTC days): Tmax/Tmin are the max/min of the 24 hourly
``t2m`` values of the day; the rain of day D is ``tp`` at 00 UTC of D + 1, because ERA5-Land
accumulates from 00 UTC `[INF]` (the Earth Data Hub daily Zarr is the reference, and
``era5land.tail_overlap`` checks the temperature difference against it).

Requests go month by month, one per variable: ``2m_temperature`` at all 24 hours and
``total_precipitation`` at 00 UTC. Credentials: ``cdsapi.Client()`` with no arguments reads
``CDSAPI_URL`` / ``CDSAPI_KEY`` from the environment or ``~/.cdsapirc`` by itself; nothing here
reads, prints or logs them.

The CDS publishes ERA5-Land about 5 to 7 days late. A request that includes hours not published
yet fails (HTTP 400, "None of the data you have requested is available yet ... The latest date
available for this dataset is: 2026-11-08 18:00" on 2026-11-13) `[DATA: 2026-11-13]`, so
``fetch_tail`` steps the end back day by day, at most ``MAX_STEPS_BACK`` times.

Answer of the service on 2026-11-13 `[DATA: 2026-11-13]`: an HDF5 NetCDF4 file (``unarchived``,
not zipped), variables ``t2m`` (K) and ``tp`` (m) named by their short names, dimensions
``valid_time`` (hourly, ascending), ``latitude`` (descending) and ``longitude`` (-180 to 180
degrees), plus a string coordinate ``expver`` along ``valid_time`` and a scalar ``number``
(both dropped here), and GRIB attributes.

The grid is exactly the requested area, but the local Earth Data Hub files can be one row north
and one column east smaller: the Zarr coordinates carry float noise (43.10000000000118 N,
3.600000000000002 E on 2026-11-13) `[DATA: 2026-11-13]`, so the bbox slice of 43.1 / 3.6 left
those out. ``fetch_tail`` therefore crops its result to the grid of the local files when they
exist, and fails if the CDS lacks one of their points.
"""

import hashlib
import json
import tempfile
from datetime import UTC, date, datetime, timedelta
from pathlib import Path

import cdsapi
import numpy as np
import pandas as pd
import xarray as xr

from rovellons import paths
from rovellons.ingest import era5land

DATASET = "reanalysis-era5-land"
MAX_STEPS_BACK = 10  # days to step back from ``end`` when the newest days are not published
HOURS = [f"{h:02d}:00" for h in range(24)]


def _client():
    """A CDS client; the library finds the URL and key itself (never passed or printed here)."""
    return cdsapi.Client()


def daily_tp(tp_00utc: xr.DataArray) -> xr.DataArray:
    """Daily rain (m) from ``tp`` at 00 UTC: day D's total is the value at 00 UTC of D + 1.

    Values at other hours are ignored. The result is indexed by D.
    """
    time = era5land._dims(tp_00utc.to_dataset(name="tp"))[0]
    stamps = pd.DatetimeIndex(tp_00utc[time].values)
    midnight = tp_00utc.isel({time: np.asarray(stamps.hour == 0)})
    return midnight.assign_coords(
        {time: pd.DatetimeIndex(midnight[time].values) - timedelta(days=1)}
    )


def to_edh_grid(ds: xr.Dataset) -> xr.Dataset:
    """Earth Data Hub layout: ``valid_time``, latitude descending, longitude 0-360 ascending.

    Drops the ``expver`` and ``number`` coordinates of the CDS files.
    """
    time, lat, lon = era5land._dims(ds)
    ds = ds.rename({time: "valid_time", lat: "latitude", lon: "longitude"})
    ds = ds.drop_vars([c for c in ("expver", "number") if c in ds.coords])
    ds = ds.assign_coords(longitude=np.round(ds.longitude.values % 360, 1))
    ds = ds.assign_coords(latitude=np.round(ds.latitude.values, 1))
    ds = ds.sortby("longitude").sortby("latitude", ascending=False)
    return ds.transpose("valid_time", "latitude", "longitude")


def _not_published(err: Exception) -> bool:
    """True for the CDS answer to a request that reaches past the newest published hour."""
    return "available yet" in str(err)


def _requests(variable: str, days: list[date], hours: list[str]) -> list[dict]:
    """One request per calendar month of ``days``."""
    s, w, n, e = era5land.bbox()
    months: dict[tuple[int, int], list[str]] = {}
    for d in days:
        months.setdefault((d.year, d.month), []).append(f"{d.day:02d}")
    return [
        {
            "variable": [variable],
            "year": f"{year:04d}",
            "month": f"{month:02d}",
            "day": month_days,
            "time": hours,
            "data_format": "netcdf",
            "download_format": "unarchived",
            "area": [n, w, s, e],
        }
        for (year, month), month_days in months.items()
    ]


def _download(client, requests: list[dict], workdir: Path) -> xr.Dataset:
    """Download the requests (a repeated request reuses its file) and join them along time."""
    parts = []
    for request in requests:
        key = hashlib.sha1(json.dumps(request, sort_keys=True).encode()).hexdigest()[:16]
        target = workdir / f"{key}.nc"
        if not target.exists():
            client.retrieve(DATASET, request, str(target))
        with xr.open_dataset(target, engine="h5netcdf") as ds:
            parts.append(to_edh_grid(ds.load()))
    return xr.concat(parts, dim="valid_time").sortby("valid_time")


def _drop_empty_steps(da: xr.DataArray) -> xr.DataArray:
    """Time steps with no value anywhere are not data (a short answer may be padded with NaN)."""
    return da.isel(valid_time=np.asarray(da.notnull().any(["latitude", "longitude"]).values))


def _fetch_range(client, start: date, stop: date, workdir: Path) -> xr.Dataset:
    """Complete days of ``start``..``stop`` with ``tmax``, ``tmin`` (K) and ``tp`` (m)."""
    days = [start + timedelta(days=i) for i in range((stop - start).days + 1)]
    t2m = _download(client, _requests("2m_temperature", days, HOURS), workdir)["t2m"]
    next_days = [d + timedelta(days=1) for d in days]
    tp = _download(client, _requests("total_precipitation", next_days, ["00:00"]), workdir)["tp"]
    t2m, tp = _drop_empty_steps(t2m), _drop_empty_steps(tp)
    if t2m.sizes["valid_time"] == 0 or tp.sizes["valid_time"] == 0:
        raise ValueError(f"no complete day between {start} and {stop}")
    extremes = era5land.daily_extremes(t2m)
    rain = daily_tp(tp).rename("tp")
    day_index = pd.DatetimeIndex(extremes.valid_time.values).intersection(
        pd.DatetimeIndex(rain.valid_time.values)
    )
    day_index = day_index[(day_index >= pd.Timestamp(start)) & (day_index <= pd.Timestamp(stop))]
    if len(day_index) == 0:
        raise ValueError(f"no complete day between {start} and {stop}")
    out = xr.merge([extremes.sel(valid_time=day_index), rain.sel(valid_time=day_index)])
    return out.astype("float32")


def _to_local_grid(new: xr.Dataset, raw: Path) -> xr.Dataset:
    """Crop ``new`` to the grid of the local Earth Data Hub files (kept as it is without them)."""
    local = raw / "edh_t2m_daily.nc"
    if not local.exists():
        return new
    with xr.open_dataset(local, engine="h5netcdf") as ds:
        lat, lon = (np.round(ds[d].values, 1) for d in ("latitude", "longitude"))
        keep_lat, keep_lon = new.latitude.isin(lat).values, new.longitude.isin(lon).values
        return era5land._on_edh_grid(new.isel(latitude=keep_lat, longitude=keep_lon), ds)


def fetch_tail(start: date, end: date) -> date:
    """Fetch ``start``..``end`` from the CDS into ``cds_tail.nc``; return the last complete day.

    Only days with all 24 hours of ``t2m`` and the next day's 00 UTC ``tp`` are kept. If the newest
    days are not published yet, ``end`` steps back one day at a time (at most ``MAX_STEPS_BACK``
    times); any other error is raised. The days fetched replace those of the same dates in
    ``cds_tail.nc``; the file's other days stay. The write is atomic.
    """
    if end < start:
        raise ValueError(f"start {start} is after end {end}")
    client = _client()
    raw = paths.raw("era5land")
    with tempfile.TemporaryDirectory(dir=raw, prefix="cds_download_") as tmp:
        for step in range(MAX_STEPS_BACK + 1):
            stop = end - timedelta(days=step)
            try:
                new = _fetch_range(client, start, stop, Path(tmp))
            except Exception as err:
                if not _not_published(err) or step == MAX_STEPS_BACK or stop <= start:
                    raise
            else:
                break
    last = pd.Timestamp(new.valid_time.values[-1]).date()
    new = _to_local_grid(new, raw)
    path = raw / era5land.TAIL_FILE
    if path.exists():
        with xr.open_dataset(path, engine="h5netcdf") as ds:
            old = ds.load()
        new = era5land._on_edh_grid(new, old)
        keep = ~old.valid_time.isin(new.valid_time)
        new = xr.concat([old.isel(valid_time=keep.values), new], dim="valid_time").sortby(
            "valid_time"
        )
    new = new.assign_attrs(
        source=f"{era5land.TAIL_SOURCE} (hourly): tmax/tmin of 24 hourly t2m, tp at 00 UTC of D+1",
        retrieved=datetime.now(UTC).isoformat(timespec="seconds"),
        licence="CC-BY-4.0",
    )
    era5land._write_nc(new[["tmax", "tmin", "tp"]].transpose("valid_time", ...), path)
    return last
