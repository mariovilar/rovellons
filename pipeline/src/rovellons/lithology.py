"""Lithology under each H3 res-7 cell's coniferous and mixed forest (ADR-0020).

- Class of a lithological group, from its ``QUIMISME`` code split on "/" (dominant first):
    - ``siliceous``: every component is Q (silicic) or Si (silicate), e.g. slates, granites,
      gneisses, siliceous sandstones and conglomerates;
    - ``carbonate``: the dominant component is Ca (carbonated) or Do (dolomite), e.g.
      limestones, dolomites, limestones with marls;
    - ``other``: evaporites (dominant Su or Cl) and polygons without a code (lake, harbour);
    - ``mixed``: everything else (Mx, Pl, marls coded Si/Ca, …).
- Forest pixels: the 20 m grid of the basal-area map and its CORINE 312/313 mask (ADR-0019),
  whatever their basal-area value. A pixel takes the class of the group holding its centre.
- Per cell: ``n_px`` forest pixels and the fraction of them in each class.

Written to ``data/processed/h3r7_lithology.parquet``.
"""

from pathlib import Path

import numpy as np
import polars as pl
import shapefile
import shapely
from pyproj import Transformer

from rovellons import basal_area, grid, paths
from rovellons.ingest import lithology as source
from rovellons.ingest import mvba

CLASSES = ("siliceous", "carbonate", "mixed", "other")
_TO_WGS84 = Transformer.from_crs(mvba.CRS, "EPSG:4326", always_xy=True)


def lithology_class(code: str) -> str:
    parts = [p for p in code.strip().split("/") if p]
    if not parts or parts[0] in ("Su", "Cl"):
        return "other"
    if set(parts) <= {"Q", "Si"}:
        return "siliceous"
    if parts[0] in ("Ca", "Do"):
        return "carbonate"
    return "mixed"


def groups(path: Path) -> list[tuple[str, object]]:
    """(class, polygon part) for every part of every group, in EPSG:25831."""
    reader = shapefile.Reader(str(path), encoding=source.ENCODING)
    out = []
    for sr in reader.iterShapeRecords():
        geom = shapely.geometry.shape(sr.shape.__geo_interface__)
        cls = lithology_class(sr.record.as_dict()["QUIMISME"] or "")
        out.extend((cls, part) for part in shapely.get_parts(geom))
    return out


def classify(
    rows: np.ndarray, cols: np.ndarray, x0: float, y0: float, parts: list[tuple[str, object]]
) -> np.ndarray:
    """Class index (into ``CLASSES``) of each pixel; −1 where no group holds its centre."""
    step = basal_area.STEP
    x = x0 + step * (cols + 0.5)
    y = y0 - step * (rows + 0.5)
    order = np.lexsort((x, y))
    xs, ys = x[order], y[order]
    out = np.full(len(rows), -1, dtype=np.int8)
    for cls, poly in parts:
        w, s, e, n = poly.bounds
        lo, hi = np.searchsorted(ys, s, "left"), np.searchsorted(ys, n, "right")
        if lo >= hi:
            continue
        sel = np.arange(lo, hi)
        sel = sel[(xs[sel] >= w) & (xs[sel] <= e)]
        if not len(sel):
            continue
        shapely.prepare(poly)
        inside = sel[shapely.contains_xy(poly, xs[sel], ys[sel])]
        out[order[inside]] = CLASSES.index(cls)
    return out


def cell_table(
    rows: np.ndarray, cols: np.ndarray, cls: np.ndarray, x0: float, y0: float, universe: np.ndarray
) -> pl.DataFrame:
    step = basal_area.STEP
    lon, lat = _TO_WGS84.transform(x0 + step * (cols + 0.5), y0 - step * (rows + 0.5))
    df = pl.DataFrame(
        {"cell": pl.Series(grid.cells_for_points(lat, lon), dtype=pl.UInt64), "k": cls}
    ).filter(pl.col("cell").is_in(universe))
    fracs = [(pl.col("k") == i).mean().alias(f"frac_{c}") for i, c in enumerate(CLASSES)]
    return (
        df.group_by("cell")
        .agg(pl.len().cast(pl.Int32).alias("n_px"), *fracs, (pl.col("k") < 0).sum().alias("n_none"))
        .sort("cell")
    )


def build() -> pl.DataFrame:
    from rovellons import ndvi

    universe = pl.read_parquet(paths.processed() / "h3r7_cell_point.parquet")["cell"].to_numpy()
    g, x0, y0 = basal_area.read_grid(paths.raw("mvba") / mvba.OUT)
    mask = basal_area.forest_mask(g.shape, x0, y0, basal_area.to_utm(ndvi.forest_polygons()))
    del g
    rows, cols = np.nonzero(mask)
    cls = classify(rows, cols, x0, y0, groups(paths.raw("lithology") / source.DIR / source.SHP))
    df = cell_table(rows, cols, cls, x0, y0, universe)
    df.write_parquet(paths.processed() / "h3r7_lithology.parquet")
    return df
