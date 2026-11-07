"""Monthly forest NDVI of each H3 res-7 cell (ADR-0018 decision 4).

- Forest pixel: a 250 m MOD13Q1 pixel whose centre lies inside a CORINE 2018 polygon of class 312
  or 313 (tested in EPSG:3035, the polygons' own CRS). The pixel belongs to the H3 cell holding
  its centre; only study cells (``h3r7_cell_point.parquet``) are kept.
- Kept observation: pixel reliability 0 (good) or 1 (marginal) and NDVI within −0.2…1.
- Month: a 16-day composite counts for the month holding its midpoint, start + 8 days [INF].
- Per cell × year × month: ``ndvi_mean`` over all kept (pixel, composite) pairs, ``n_obs`` the
  number of those pairs, ``n_composites`` the composites of the month, ``n_forest_px`` the
  cell's forest pixels. A month with forest pixels but nothing kept has ``n_obs`` 0 and a null
  mean. Cells without forest pixels are absent.

Written to ``data/processed/h3r7_ndvi_month.parquet``.
"""

import gzip
import json
from pathlib import Path

import numpy as np
import pandas as pd
import polars as pl
import shapely
import xarray as xr
from pyproj import Transformer

from rovellons import grid, paths
from rovellons.ingest import corine
from rovellons.ingest import ndvi as source

KEEP = (0, 1)
NDVI_MIN, NDVI_MAX = -0.2, 1.0
MID_DAYS = 8

_TO_LAEA = Transformer.from_crs("EPSG:4326", corine.CRS, always_xy=True)


def composite_month(start: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """Year and month of each composite's midpoint (start + ``MID_DAYS``)."""
    mid = pd.DatetimeIndex(start) + pd.Timedelta(days=MID_DAYS)
    return mid.year.to_numpy(), mid.month.to_numpy()


def forest_polygons(path: Path | None = None) -> list:
    path = path or paths.raw("corine") / corine.OUT
    data = json.loads(gzip.decompress(path.read_bytes()))
    return [shapely.geometry.shape(f["geometry"]) for f in data["features"]]


def forest_pixels(
    lat: np.ndarray, lon: np.ndarray, polygons: list, universe: np.ndarray
) -> tuple[np.ndarray, np.ndarray]:
    """Flat indices of forest pixels on the ``lat`` × ``lon`` grid and the cell of each."""
    lon2, lat2 = np.meshgrid(lon, lat)
    x, y = _TO_LAEA.transform(lon2.ravel(), lat2.ravel())
    tree = shapely.STRtree(polygons)
    hits = tree.query(shapely.points(x, y), predicate="within")
    flat = np.unique(hits[0])
    cells = grid.cells_for_points(lat2.ravel()[flat], lon2.ravel()[flat])
    keep = np.isin(cells, universe)
    return flat[keep], cells[keep]


def _variables(ds: xr.Dataset) -> tuple[xr.DataArray, xr.DataArray, str, str, str]:
    time = next(d for d in ("time",) if d in ds.dims)
    lat = next(d for d in ("lat", "latitude", "YDim") if d in ds.dims)
    lon = next(d for d in ("lon", "longitude", "XDim") if d in ds.dims)
    return ds[source.NDVI], ds[source.RELIABILITY], time, lat, lon


def accumulate(
    ndvi: np.ndarray, rel: np.ndarray, cell_idx: np.ndarray, n_cells: int
) -> tuple[np.ndarray, np.ndarray]:
    """Sum and count of kept NDVI per cell for one composite (arrays over forest pixels)."""
    ok = np.isfinite(ndvi) & np.isin(rel, KEEP) & (ndvi >= NDVI_MIN) & (ndvi <= NDVI_MAX)
    total = np.bincount(cell_idx[ok], weights=ndvi[ok], minlength=n_cells)
    count = np.bincount(cell_idx[ok], minlength=n_cells)
    return total, count


def table(files: list[Path], polygons: list, universe: np.ndarray) -> pl.DataFrame:
    """Cell × year × month table from AppEEARS NetCDF files sharing one grid."""
    grid_ref = flat = cell_idx = cells = None
    sums: dict[tuple[int, int], list] = {}
    for f in files:
        with xr.open_dataset(f, engine="h5netcdf", mask_and_scale=True) as ds:
            nd, rel, tdim, ydim, xdim = _variables(ds)
            lat, lon = ds[ydim].to_numpy(), ds[xdim].to_numpy()
            if grid_ref is None:
                grid_ref = (lat, lon)
                flat, cell_of = forest_pixels(lat, lon, polygons, universe)
                cells, cell_idx = np.unique(cell_of, return_inverse=True)
            elif not (np.array_equal(lat, grid_ref[0]) and np.array_equal(lon, grid_ref[1])):
                raise ValueError(f"{f.name}: grid differs from the first file")
            years, months = composite_month(ds[tdim].to_numpy())
            for i in range(ds.sizes[tdim]):
                v = nd.isel({tdim: i}).transpose(ydim, xdim).to_numpy().ravel()[flat]
                r = rel.isel({tdim: i}).transpose(ydim, xdim).to_numpy().ravel()[flat]
                total, count = accumulate(v.astype(float), r, cell_idx, len(cells))
                acc = sums.setdefault((int(years[i]), int(months[i])), [0.0, 0, 0])
                acc[0] = acc[0] + total
                acc[1] = acc[1] + count
                acc[2] += 1
    if cells is None:
        raise ValueError("no NDVI files")
    n_px = np.bincount(cell_idx, minlength=len(cells))
    frames = []
    for (year, month), (total, count, n_comp) in sorted(sums.items()):
        count = np.asarray(count)
        mean = np.where(count > 0, np.asarray(total) / np.maximum(count, 1), np.nan)
        frames.append(
            pl.DataFrame(
                {
                    "cell": pl.Series(cells, dtype=pl.UInt64),
                    "year": pl.Series([year] * len(cells), dtype=pl.Int16),
                    "month": pl.Series([month] * len(cells), dtype=pl.Int8),
                    "ndvi_mean": mean,
                    "n_obs": pl.Series(count, dtype=pl.Int32),
                    "n_composites": pl.Series([n_comp] * len(cells), dtype=pl.Int8),
                    "n_forest_px": pl.Series(n_px, dtype=pl.Int32),
                }
            ).with_columns(pl.col("ndvi_mean").fill_nan(None))
        )
    return pl.concat(frames)


def nc_files() -> list[Path]:
    return sorted(p for p in paths.raw("ndvi").glob("*/*.nc"))


def build() -> pl.DataFrame:
    universe = pl.read_parquet(paths.processed() / "h3r7_cell_point.parquet")["cell"].to_numpy()
    df = table(nc_files(), forest_polygons(), universe)
    df.write_parquet(paths.processed() / "h3r7_ndvi_month.parquet")
    return df
