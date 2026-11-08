"""Basal area of each H3 res-7 cell's coniferous and mixed forest (ADR-0019).

- Source: ICGC–CREAF basal area 2016–2017, 20 m, EPSG:25831, 0 = no data (``ingest.mvba``).
- Forest pixel: a 20 m pixel whose centre lies inside a CORINE 2018 polygon of class 312 or 313
  (the H6 mask, ADR-0018), tested in EPSG:25831 after transforming the polygons. A forest pixel
  with no basal-area value (0: canopy below 5% or not tree-covered in the land-cover map used by
  the product) is counted in ``n_mask_px`` but not averaged.
- Per cell (the H3 cell holding the pixel centre; study cells only): ``g_mean`` and ``g_median``
  over forest pixels with a value, ``n_px`` the number of those pixels, ``n_mask_px`` all forest
  pixels. Cells without forest pixels are absent.

Written to ``data/processed/h3r7_basal_area.parquet``.
"""

from pathlib import Path

import numpy as np
import polars as pl
import shapely
import tifffile
from pyproj import Transformer

from rovellons import grid, paths
from rovellons.ingest import corine, mvba

STEP = 20.0  # m
EPSG = 25831

_TO_UTM = Transformer.from_crs(corine.CRS, mvba.CRS, always_xy=True)
_TO_WGS84 = Transformer.from_crs(mvba.CRS, "EPSG:4326", always_xy=True)


def read_grid(path: Path) -> tuple[np.ndarray, float, float]:
    """Full-resolution array and the (x, y) of its upper-left corner, after checking the grid."""
    with tifffile.TiffFile(path) as tif:
        geo = tif.geotiff_metadata or {}
        if geo.get("ProjectedCSTypeGeoKey") != EPSG:
            raise ValueError(f"expected EPSG:{EPSG}, got {geo.get('ProjectedCSTypeGeoKey')}")
        if int(geo.get("GTRasterTypeGeoKey", 1)) != 1:
            raise ValueError("expected PixelIsArea")
        sx, sy = geo["ModelPixelScale"][:2]
        if (sx, sy) != (STEP, STEP):
            raise ValueError(f"expected {STEP} m pixels, got {sx} × {sy}")
        tie = geo["ModelTiepoint"]
        if tie[0] != 0 or tie[1] != 0:
            raise ValueError("expected the tie point at pixel (0, 0)")
        return tif.pages[0].asarray(), float(tie[3]), float(tie[4])


def to_utm(polygons: list) -> list:
    return [
        shapely.transform(p, lambda xy: np.column_stack(_TO_UTM.transform(*xy.T))) for p in polygons
    ]


def forest_mask(shape: tuple[int, int], x0: float, y0: float, polygons: list) -> np.ndarray:
    """True where the pixel centre lies inside one of the EPSG:25831 ``polygons``."""
    mask = np.zeros(shape, dtype=bool)
    n_rows, n_cols = shape
    for poly in polygons:
        w, s, e, n = poly.bounds
        c0 = max(int(np.floor((w - x0) / STEP - 0.5)), 0)
        c1 = min(int(np.ceil((e - x0) / STEP - 0.5)) + 1, n_cols)
        r0 = max(int(np.floor((y0 - n) / STEP - 0.5)), 0)
        r1 = min(int(np.ceil((y0 - s) / STEP - 0.5)) + 1, n_rows)
        if c0 >= c1 or r0 >= r1:
            continue
        xs = x0 + STEP * (np.arange(c0, c1) + 0.5)
        ys = y0 - STEP * (np.arange(r0, r1) + 0.5)
        xx, yy = np.meshgrid(xs, ys)
        shapely.prepare(poly)
        mask[r0:r1, c0:c1] |= shapely.contains_xy(poly, xx, yy)
    return mask


def cell_table(
    g: np.ndarray, mask: np.ndarray, x0: float, y0: float, universe: np.ndarray
) -> pl.DataFrame:
    rows, cols = np.nonzero(mask)
    lon, lat = _TO_WGS84.transform(x0 + STEP * (cols + 0.5), y0 - STEP * (rows + 0.5))
    cells = grid.cells_for_points(lat, lon)
    value = g[rows, cols].astype("float64")
    df = pl.DataFrame({"cell": pl.Series(cells, dtype=pl.UInt64), "g": value}).filter(
        pl.col("cell").is_in(universe)
    )
    has = pl.col("g").is_finite() & (pl.col("g") != mvba.NODATA)
    return (
        df.group_by("cell")
        .agg(
            pl.col("g").filter(has).mean().alias("g_mean"),
            pl.col("g").filter(has).median().alias("g_median"),
            has.sum().cast(pl.Int32).alias("n_px"),
            pl.len().cast(pl.Int32).alias("n_mask_px"),
        )
        .sort("cell")
    )


def build() -> pl.DataFrame:
    from rovellons import ndvi

    universe = pl.read_parquet(paths.processed() / "h3r7_cell_point.parquet")["cell"].to_numpy()
    g, x0, y0 = read_grid(paths.raw("mvba") / mvba.OUT)
    mask = forest_mask(g.shape, x0, y0, to_utm(ndvi.forest_polygons()))
    df = cell_table(g, mask, x0, y0, universe)
    df.write_parquet(paths.processed() / "h3r7_basal_area.parquet")
    return df
