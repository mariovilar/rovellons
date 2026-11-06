"""AEMET ROCIO_IBEB v2 daily precipitation grid, subset to Catalonia (ADR-0017, arm D).

- Optimal interpolation of AEMET's national climate database on a rotated 0.05° grid, version 2
  (README of the archives): all available AEMET observations, not the selected group of v1
  [@peral2017aemet]. Files run 1951–2022; the archives below cover our period from 1996-08-01.
- Day boundary: the date names the first day of a 07-to-07 accumulation (README), AEMET's
  pluviometric day of 07–07 UTC; the netCDF time stamp is 06 UTC. Against ERA5-Land (00–24 UTC),
  a 17/24 + 7/24 mix of days D and D+1 correlates better than day D at every grid point tested
  (2026-11-06) [DATA].
- Reuse requires naming AEMET as author (AEMET data page).

Each archive is downloaded, its netCDF3 files are subset to the ERA5-Land bounding box and
saved as ``data/raw/rocio/<archive>.nc`` (zlib, lossless), then the archive and the full-Spain
files are deleted. A saved subset is never downloaded again.
"""

import shutil
import tarfile
import warnings
from datetime import UTC, datetime
from pathlib import Path

import numpy as np
import requests
import xarray as xr

from rovellons import paths
from rovellons.ingest import era5land

BASE = (
    "https://www.aemet.es/documentos/es/serviciosclimaticos/cambio_climat/datos_diarios/"
    "dato_observacional/rejilla_5km/v2/"
)
ARCHIVES = ("1990a1999", "2000a2009", "2010a2019", "2020", "2021", "2022")
VERSION = "v2"
DAY_BOUNDARY = "07-07 UTC (AEMET pluviometric day; time stamp 06 UTC); date = first day"


def archive_url(name: str) -> str:
    return f"{BASE}Serie_AEMET_{VERSION}_pcp_{name}_netcdf.tar.gz"


def _download(url: str, dest: Path) -> None:
    tmp = dest.with_name(dest.name + ".part")
    with requests.get(url, stream=True, timeout=300, headers={"User-Agent": "rovellons"}) as r:
        r.raise_for_status()
        with open(tmp, "wb") as f:
            for chunk in r.iter_content(1 << 20):
                f.write(chunk)
    tmp.replace(dest)


def _extract_nc(archive: Path, into: Path) -> list[Path]:
    """Extract only the ``.nc`` members, refusing paths outside ``into``."""
    into.mkdir(parents=True, exist_ok=True)
    with tarfile.open(archive) as tar:
        members = [m for m in tar.getmembers() if m.isfile() and m.name.endswith(".nc")]
        tar.extractall(into, members=members, filter="data")
    return sorted(into.rglob("*.nc"))


def subset(nc: Path, bbox: tuple[float, float, float, float], first_day) -> xr.Dataset:
    """Rows and columns of the rotated grid whose lat/lon fall in ``bbox`` (south, west, north,
    east); days from ``first_day``. Returns precipitation (mm) with 2-D lat/lon."""
    s, w, n, e = bbox
    # The files are netCDF3 (scipy reader). mmap would keep the file open after the subset is
    # copied; scipy 1.16 (pinned by pygam) warns under numpy 2.5 when reading without it.
    with warnings.catch_warnings():
        warnings.filterwarnings("ignore", "Setting the shape on a NumPy", DeprecationWarning)
        with xr.open_dataset(nc, engine="scipy", mmap=False) as ds:
            inside = ((ds.lat >= s) & (ds.lat <= n) & (ds.lon >= w) & (ds.lon <= e)).values
            rows, cols = np.where(inside)
            part = ds.isel(
                rlat=slice(rows.min(), rows.max() + 1), rlon=slice(cols.min(), cols.max() + 1)
            )
            part = part.sel(time=part.time >= np.datetime64(str(first_day)))
            out = xr.Dataset(
                {"precipitation": part.precipitation.isel(height=0, drop=True)},
                coords={"lat": part.lat, "lon": part.lon},
            ).load()
    return out


def fetch() -> list[Path]:
    raw = paths.raw("rocio")
    bbox = era5land.bbox()
    saved = []
    for name in ARCHIVES:
        out = raw / f"{name}.nc"
        if out.exists():
            saved.append(out)
            continue
        work = raw / f"_work_{name}"
        shutil.rmtree(work, ignore_errors=True)
        work.mkdir()
        try:
            archive = work / "archive.tar.gz"
            _download(archive_url(name), archive)
            parts = [subset(nc, bbox, era5land.START) for nc in _extract_nc(archive, work / "nc")]
            parts = [p for p in parts if p.sizes["time"]]
            ds = (
                xr.concat(parts, dim="time")
                .sortby("time")
                .assign_attrs(
                    source=archive_url(name),
                    version=VERSION,
                    retrieved=datetime.now(UTC).isoformat(timespec="seconds"),
                    day_boundary=DAY_BOUNDARY,
                    licence="AEMET: reuse requires naming AEMET as author",
                )
            )
            era5land._write_nc(ds, out)
            saved.append(out)
        finally:
            shutil.rmtree(work, ignore_errors=True)
    return saved


def load() -> xr.Dataset:
    """All saved subsets as one dataset (time, rlat, rlon)."""
    files = [paths.raw("rocio") / f"{n}.nc" for n in ARCHIVES]
    return xr.concat([xr.open_dataset(f, engine="h5netcdf") for f in files], dim="time")
