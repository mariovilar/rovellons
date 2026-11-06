"""ICGC terrain model MET-15 (15 × 15 m, CC BY 4.0), resampled to 90 m, for ADR-0017.

Read from the ICGC WCS (``icc_mdt``), coverage ``icc:met`` (the service maps this name to its
``met15`` layer; ``icc:met15`` itself fails), as ESRI ASCII grids in ETRS89 / UTM 31N, in tiles
of 500 × 500 cells at exactly 90 m. The service's default interpolation is nearest neighbour, so
90 m cells are point samples of the 15 m model, not averages. Only the mosaic is kept:
``data/raw/dem/icgc_met15_90m.nc`` (zlib).

At 90 m an H3 res-7 cell (≈5 km²) holds ≈600 samples, enough for its mean elevation `[INF]`.
"""

import io
from datetime import UTC, datetime
from pathlib import Path

import numpy as np
import requests
import xarray as xr

from rovellons import paths
from rovellons.ingest import era5land

WCS = "https://geoserveis.icgc.cat/icc_mdt/wcs/service"
COVERAGE = "icc:met"
CRS = "EPSG:25831"
CELL = 90.0  # m
SEA = -8888.0  # undeclared no-data code of the service: sea and outside Catalonia (2026-11-06)
TILE = 500  # cells per side
# Coverage envelope in EPSG:25831 (DescribeCoverage, 2026-11-06): x 251,752.5–536,332.5, y
# 4,483,702.5–4,754,347.5. Tiles start on native 15 m edges and stay inside the envelope, so each
# 90 m cell spans exactly 6 × 6 native cells; otherwise the service snaps or clips the box and
# changes the cell size. x spans 3,162 cells; y is trimmed by 15 m in the south to 3,007 cells.
X0, X1 = 251_752.5, 536_332.5
Y0, Y1 = 4_483_717.5, 4_754_347.5


def parse_ascii_grid(text: str) -> tuple[dict, np.ndarray]:
    """ESRI ASCII grid → header (lower-case keys) and a float array with NaN for no data."""
    lines = text.splitlines()
    header = {}
    for line in lines[:6]:
        key, value = line.split()
        header[key.lower()] = float(value)
    data = np.loadtxt(io.StringIO("\n".join(lines[6:])), dtype="float32", ndmin=2)
    if "nodata_value" in header:
        data[data == header["nodata_value"]] = np.nan
    return header, data


def _tile(x0: float, y0: float, nx: int, ny: int, session: requests.Session) -> np.ndarray:
    """``ny`` × ``nx`` cells of exactly ``CELL`` m with lower-left corner (x0, y0)."""
    params = {
        "SERVICE": "WCS",
        "VERSION": "1.0.0",
        "REQUEST": "GetCoverage",
        "COVERAGE": COVERAGE,
        "CRS": CRS,
        "BBOX": f"{x0},{y0},{x0 + nx * CELL},{y0 + ny * CELL}",
        "WIDTH": nx,
        "HEIGHT": ny,
        "FORMAT": "ArcGrid",
    }
    r = session.get(WCS, params=params, timeout=300)
    r.raise_for_status()
    if r.text.lstrip().startswith("<"):
        raise RuntimeError(f"WCS error for tile {x0:.0f},{y0:.0f}: {r.text[:200]}")
    header, data = parse_ascii_grid(r.text)
    if data.shape != (ny, nx) or abs(header["cellsize"] - CELL) > 1e-6:
        raise RuntimeError(f"unexpected tile {data.shape}, cell {header['cellsize']}")
    data[data == SEA] = np.nan
    return data


def fetch() -> Path:
    out = paths.raw("dem") / "icgc_met15_90m.nc"
    if out.exists():
        return out
    n_cols, n_rows = round((X1 - X0) / CELL), round((Y1 - Y0) / CELL)
    mosaic = np.full((n_rows, n_cols), np.nan, dtype="float32")  # row 0 = north
    with requests.Session() as session:
        for r0 in range(0, n_rows, TILE):  # from the south
            ny = min(TILE, n_rows - r0)
            for c0 in range(0, n_cols, TILE):
                nx = min(TILE, n_cols - c0)
                tile = _tile(X0 + c0 * CELL, Y0 + r0 * CELL, nx, ny, session)
                mosaic[n_rows - r0 - ny : n_rows - r0, c0 : c0 + nx] = tile
    n_rows, n_cols = mosaic.shape
    x = X0 + CELL * (np.arange(n_cols) + 0.5)
    y = Y0 + CELL * (n_rows - np.arange(n_rows) - 0.5)  # north to south
    ds = xr.Dataset(
        {"elevation": (("y", "x"), mosaic, {"units": "m", "long_name": "orthometric height"})},
        coords={"x": x, "y": y},
        attrs={
            "source": f"{WCS} coverage {COVERAGE} (ICGC MET-15)",
            "crs": CRS,
            "resampling": "90 m, WCS nearest neighbour from 15 m",
            "licence": "CC BY 4.0, Institut Cartogràfic i Geològic de Catalunya",
            "retrieved": datetime.now(UTC).isoformat(timespec="seconds"),
        },
    )
    era5land._write_nc(ds, out)
    return out


def load() -> xr.Dataset:
    return xr.open_dataset(paths.raw("dem") / "icgc_met15_90m.nc", engine="h5netcdf")
