"""ERA5-Land daily weather for Catalonia (ADR-0013), 0.1° native grid, UTC days.

- Precipitation: Earth Data Hub daily Zarr v3 (``tp``, daily total in m). Standard API key in
  ``~/.netrc`` for ``api.earthdatahub.destine.eu`` (the old ``data.`` host takes only classic keys).
- Tmax / Tmin: CDS "ERA5-Land post-processed daily statistics" (daily max / min of hourly
  ``2m_temperature``), one request per statistic and past year (this year: per month).
  Token in ``~/.cdsapirc``.

Both are written under data/raw/era5land/ and read back as one long table by ``load_daily``.
"""

import io
import json
import zipfile
from datetime import UTC, date, datetime
from pathlib import Path

import numpy as np
import polars as pl
import xarray as xr

from rovellons import paths
from rovellons.ingest import boundary

START = date(1996, 8, 1)  # 35-day windows and Aug–Jul season of 1997-W01 (ADR-0013)
EDH_URL = "https://api.earthdatahub.destine.eu/era5/era5-land-daily-utc-v1.zarr"
CDS_DATASET = "derived-era5-land-daily-statistics"
STATISTICS = {"tmax": "daily_maximum", "tmin": "daily_minimum"}
GRID_STEP = 0.1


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
    ds = xr.open_dataset(
        EDH_URL,
        engine="zarr",
        chunks=None,  # lazy without dask; only the Catalonia subset is read
        storage_options={"client_kwargs": {"trust_env": True}},  # reads ~/.netrc
    )
    time, lat, lon = _dims(ds)
    lat_slice = slice(n, s) if ds[lat][0] > ds[lat][-1] else slice(s, n)
    tp = ds["tp"].sel(
        {time: slice(str(START), str(end) if end else None), lat: lat_slice, lon: slice(w, e)}
    )
    out = paths.raw("era5land") / "edh_tp_daily.nc"
    tp.load().to_dataset().assign_attrs(
        source=EDH_URL,
        retrieved=datetime.now(UTC).isoformat(timespec="seconds"),
        licence="CC-BY-4.0",
    ).to_netcdf(out, engine="h5netcdf")
    return out


def _months(start: date, end: date) -> list[tuple[int, int]]:
    out, (y, m) = [], (start.year, start.month)
    while (y, m) <= (end.year, end.month):
        out.append((y, m))
        y, m = (y + 1, 1) if m == 12 else (y, m + 1)
    return out


def fetch_temperature(end: date, workers: int = 4) -> Path:
    """Request daily Tmax and Tmin from the CDS: one file per past year, one per month this year.

    Each request spends minutes in the CDS queue, so ``workers`` requests run at once. Work
    already on disk is skipped; a past year counts as done when its yearly file or all its
    monthly files are complete. A yearly file replaces that year's monthly files.
    """
    import calendar
    from concurrent.futures import ThreadPoolExecutor

    import cdsapi

    dest = paths.raw("era5land") / "cds_t2m"
    dest.mkdir(parents=True, exist_ok=True)
    s, w, n, e = bbox()

    def request(y: int, months: list[int], days: list[str], stat: str) -> dict:
        return {
            "variable": ["2m_temperature"],
            "year": str(y),
            "month": [f"{m:02d}" for m in months] if len(months) > 1 else f"{months[0]:02d}",
            "day": days,
            "daily_statistic": stat,
            "time_zone": "utc+00:00",
            "frequency": "1_hourly",
            "area": [n, w, s, e],
        }

    jobs: list[tuple[dict, Path, list[Path]]] = []
    for short, stat in STATISTICS.items():
        for y in range(START.year, end.year):
            months = [m for yy, m in _months(START, end) if yy == y]
            monthly = [dest / f"{short}_{y}{m:02d}.nc" for m in months]
            yearly = dest / f"{short}_{y}.nc"
            stale = [
                p for p in (dest / f"{short}_{y}{m:02d}.nc" for m in range(1, 13)) if p.exists()
            ]
            expected = (date(y, 12, 31) - max(START, date(y, 1, 1))).days + 1
            if yearly.exists() and _n_days(yearly) >= expected:
                for p in stale:  # left over from an interrupted run
                    p.unlink()
                continue
            if all(
                p.exists() and _n_days(p) >= calendar.monthrange(y, m)[1]
                for p, m in zip(monthly, months, strict=True)
            ):
                continue
            jobs.append(
                (request(y, months, [f"{d:02d}" for d in range(1, 32)], stat), yearly, stale)
            )
        for y, m in _months(max(START, date(end.year, 1, 1)), end):
            target = dest / f"{short}_{y}{m:02d}.nc"
            last = calendar.monthrange(y, m)[1] if (y, m) != (end.year, end.month) else end.day
            if target.exists() and _n_days(target) >= last:
                continue  # a month cut short by an earlier ``end`` is requested again
            days = [f"{d:02d}" for d in range(1, last + 1)]
            jobs.append((request(y, [m], days, stat), target, []))

    def retrieve(job: tuple[dict, Path, list[Path]]) -> None:
        req, target, stale = job
        tmp = target.with_suffix(".part")
        cdsapi.Client().retrieve(CDS_DATASET, req, str(tmp))  # one client per thread
        _unzip_if_needed(tmp, target)
        for p in stale:  # ``load_daily`` must not see a day twice
            p.unlink(missing_ok=True)

    with ThreadPoolExecutor(max_workers=workers) as pool:
        list(pool.map(retrieve, jobs))  # re-raises the first failure
    (dest / "manifest.json").write_text(
        json.dumps({"dataset": CDS_DATASET, "area": [n, w, s, e], "end": str(end)}, indent=2)
    )
    return dest


def _n_days(path: Path) -> int:
    with xr.open_dataset(path, engine="h5netcdf") as ds:
        return ds.sizes[_dims(ds)[0]]


def _unzip_if_needed(tmp: Path, target: Path) -> None:
    data = tmp.read_bytes()
    if data[:2] == b"PK":
        with zipfile.ZipFile(io.BytesIO(data)) as z:
            (member,) = [n for n in z.namelist() if n.endswith(".nc")]
            data = z.read(member)
    target.write_bytes(data)
    tmp.unlink()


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
    temps = []
    for short in STATISTICS:
        months = []
        for f in sorted((raw / "cds_t2m").glob(f"{short}_*.nc")):
            with xr.open_dataset(f, engine="h5netcdf") as ds:
                (var,) = list(ds.data_vars)
                months.append(_to_long(ds[var].load(), f"{short}_c"))
        temps.append(pl.concat(months).with_columns(pl.col(f"{short}_c") - 273.15))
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
        "temperature": json.loads((raw / "cds_t2m" / "manifest.json").read_text()),
        "first_day": str(df["date"].min()),
        "last_day": str(df["date"].max()),
        "points": df["point_id"].n_unique(),
    }
    return df.sort("point_id", "date"), provenance
