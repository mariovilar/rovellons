"""Monthly forest NDVI of each H3 res-7 cell (ADR-0018 decision 4).

- Forest pixel: a 250 m MOD13Q1 pixel whose centre lies inside a CORINE 2018 polygon of class 312
  or 313 (tested in EPSG:3035, the polygons' own CRS). The pixel belongs to the H3 cell holding
  its centre; only study cells (``h3r7_cell_point.parquet``) are kept.
- Kept observation: pixel reliability 0 (good) or 1 (marginal) and NDVI within −0.2…1.
- Month: a 16-day composite counts for the month holding its midpoint, start + 8 days [INF].
- AppEEARS files (checked on the 2000–2016 downloads, 2026-11-08) [DATA]: one NetCDF per
  polygon part and year, each on its own window of the 1/480° geographic lattice and masked
  outside its part; every composite is mosaicked from the parts onto one grid, and data from
  two parts on the same pixel is an error. Each yearly task also holds the composite that
  starts on 18 or 19 December of the year before; a start date is used once. Time is plain
  seconds since 2000-01-01 (A2005001 = 157852800) despite the file's ``julian`` label. A part
  whose file lacks the NDVI or reliability layer is skipped for that year and reported.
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
TIME_ATTRS = {"units": "seconds since 2000-01-01 00:00:00+00:00", "calendar": "julian"}
STEP = 1 / 480  # MOD13Q1 250 m lattice in AppEEARS geographic output, degrees [DATA]
_EPOCH = np.datetime64("2000-01-01T00:00:00", "s")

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


def start_dates(ds: xr.Dataset) -> np.ndarray:
    """Composite start dates from AppEEARS raw seconds (opened with ``decode_times=False``)."""
    if ds["time"].attrs.get("units") != TIME_ATTRS["units"]:
        raise ValueError(f"unexpected time units {ds['time'].attrs.get('units')!r}")
    return _EPOCH + ds["time"].to_numpy().astype("int64").astype("timedelta64[s]")


def _lattice(values: np.ndarray, origin: float, sign: int) -> np.ndarray:
    pos = sign * (values - origin) / STEP
    idx = np.rint(pos)
    if np.abs(pos - idx).max() > 1e-3 or np.any(np.diff(idx) != 1):
        raise ValueError("not on the MOD13Q1 grid")
    return idx.astype(int)


def _coords(f: Path) -> tuple[np.ndarray, np.ndarray]:
    with xr.open_dataset(f, engine="h5netcdf", decode_times=False) as ds:
        return ds["lat"].to_numpy(), ds["lon"].to_numpy()


def reference_grid(files: list[Path]) -> tuple[np.ndarray, np.ndarray, dict[Path, tuple]]:
    """One lat × lon grid holding every file's window, and each file's (row, col) offset."""
    coords = {f: _coords(f) for f in files}
    top = max(lat.max() for lat, _ in coords.values())
    left = min(lon.min() for _, lon in coords.values())
    offsets, n_lat, n_lon = {}, 0, 0
    for f, (lat, lon) in coords.items():
        rows, cols = _lattice(lat, top, -1), _lattice(lon, left, 1)
        offsets[f] = (int(rows[0]), int(cols[0]))
        n_lat, n_lon = max(n_lat, int(rows[-1]) + 1), max(n_lon, int(cols[-1]) + 1)
    return top - STEP * np.arange(n_lat), left + STEP * np.arange(n_lon), offsets


def accumulate(
    ndvi: np.ndarray, rel: np.ndarray, cell_idx: np.ndarray, n_cells: int
) -> tuple[np.ndarray, np.ndarray]:
    """Sum and count of kept NDVI per cell for one composite (arrays over forest pixels)."""
    ok = np.isfinite(ndvi) & np.isin(rel, KEEP) & (ndvi >= NDVI_MIN) & (ndvi <= NDVI_MAX)
    total = np.bincount(cell_idx[ok], weights=ndvi[ok], minlength=n_cells)
    count = np.bincount(cell_idx[ok], minlength=n_cells)
    return total, count


def _mosaic(parts: list, start: np.datetime64, shape: tuple) -> tuple[np.ndarray, np.ndarray]:
    nd = np.full(shape, np.nan, dtype="float64")
    rel = np.full(shape, np.nan, dtype="float64")
    for ds, starts, (r0, c0) in parts:
        hit = np.flatnonzero(starts == start)
        if not len(hit):
            continue
        v = ds[source.NDVI].isel(time=hit[0]).transpose("lat", "lon").to_numpy()
        r = ds[source.RELIABILITY].isel(time=hit[0]).transpose("lat", "lon").to_numpy()
        win = (slice(r0, r0 + v.shape[0]), slice(c0, c0 + v.shape[1]))
        has = np.isfinite(v) | np.isfinite(r)
        if (has & (np.isfinite(nd[win]) | np.isfinite(rel[win]))).any():
            raise ValueError(f"parts overlap on {str(start)[:10]}")
        nd[win] = np.where(has, v, nd[win])
        rel[win] = np.where(has, r, rel[win])
    return nd, rel


def table(
    files: list[Path], polygons: list, universe: np.ndarray
) -> tuple[pl.DataFrame, list[Path]]:
    """Cell × year × month table from AppEEARS files (``<year>/<part>.nc``), and skipped files."""
    if not files:
        raise ValueError("no NDVI files")
    lat, lon, offsets = reference_grid(files)
    flat, cell_of = forest_pixels(lat, lon, polygons, universe)
    cells, cell_idx = np.unique(cell_of, return_inverse=True)
    by_year: dict[Path, list[Path]] = {}
    for f in files:
        by_year.setdefault(f.parent, []).append(f)
    sums: dict[tuple[int, int], list] = {}
    seen: set = set()
    skipped: list[Path] = []
    for year_dir in sorted(by_year):
        opened, parts = [], []
        try:
            for f in by_year[year_dir]:
                ds = xr.open_dataset(f, engine="h5netcdf", decode_times=False, mask_and_scale=True)
                opened.append(ds)
                if source.NDVI not in ds or source.RELIABILITY not in ds:
                    skipped.append(f)
                    continue
                parts.append((ds, start_dates(ds), offsets[f]))
            starts = np.unique(np.concatenate([start_dates(ds) for ds in opened]))
            for start in starts:
                if start in seen:
                    continue
                seen.add(start)
                nd, rel = _mosaic(parts, start, (len(lat), len(lon)))
                total, count = accumulate(nd.ravel()[flat], rel.ravel()[flat], cell_idx, len(cells))
                year, month = (int(x[0]) for x in composite_month(np.array([start])))
                acc = sums.setdefault((year, month), [0.0, 0, 0])
                acc[0] = acc[0] + total
                acc[1] = acc[1] + count
                acc[2] += 1
        finally:
            for ds in opened:
                ds.close()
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
    return pl.concat(frames), skipped


def nc_files() -> list[Path]:
    return sorted(p for p in paths.raw("ndvi").glob("*/*.nc"))


def build() -> tuple[pl.DataFrame, list[Path]]:
    universe = pl.read_parquet(paths.processed() / "h3r7_cell_point.parquet")["cell"].to_numpy()
    df, skipped = table(nc_files(), forest_polygons(), universe)
    df.write_parquet(paths.processed() / "h3r7_ndvi_month.parquet")
    return df, skipped
