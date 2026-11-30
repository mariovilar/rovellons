"""Conifer forest of each H3 res-7 cell from the ICGC land-cover map 2024 (ADR-0025).

- Source: ``ingest.icgc``, 1 m, EPSG:25831, a palette image (0 = no data).
- Sample: the map's pixel at each centre of the 20 m basal-area grid (``raw/mvba``; the grid
  ``basal_area`` counts CORINE forest on), so ICGC and CORINE shares count the same pixels. Read
  in strips of one tile row, so the 1 m raster (about 69 gigapixels) never sits in memory.
- Per study cell (the H3 cell holding the sample point): ``n221``, ``n225`` and ``n231``, the
  sample points of dense conifer, open conifer and burnt land, and ``n_any``, the points the map
  covers (any class). A class's area is ``n × 400 m²``; ``frozen.build_cells`` turns them into the
  forest share, with CORINE for the part of a border cell the map does not cover.

Written to ``data/processed/``: ``h3r7_icgc_forest.parquet`` (per cell),
``icgc_classes_20m.npz`` (the sampled pixel values, all classes, for ADR-0026) and
``icgc_forest.provenance.json`` (download size and SHA-256, the pixel value found for each
class). With the sample and its provenance present, ``build`` neither downloads nor reads the
map again; otherwise it downloads, samples, and deletes the download (ADR-0025 decision 2).
"""

import hashlib
import json
from datetime import UTC, datetime
from pathlib import Path

import numpy as np
import polars as pl
import tifffile
import zarr
from pyproj import Transformer

from rovellons import grid, paths
from rovellons.ingest import icgc, mvba

EPSG = 25831
STEP = 20  # m, the basal-area grid
OUT = "h3r7_icgc_forest.parquet"
SAMPLE = "icgc_classes_20m.npz"
PROVENANCE = "icgc_forest.provenance.json"
COLUMNS = {221: "n221", 225: "n225", 231: "n231"}

_TO_WGS84 = Transformer.from_crs(f"EPSG:{EPSG}", "EPSG:4326", always_xy=True)


def raster_grid(tif: tifffile.TiffFile) -> tuple[float, float, float]:
    """(x, y) of the raster's upper-left corner and its pixel size, after checking the grid."""
    geo = tif.geotiff_metadata or {}
    if geo.get("ProjectedCSTypeGeoKey") != EPSG:
        raise ValueError(f"expected EPSG:{EPSG}, got {geo.get('ProjectedCSTypeGeoKey')}")
    if int(geo.get("GTRasterTypeGeoKey", 1)) != 1:
        raise ValueError("expected PixelIsArea")
    sx, sy = geo["ModelPixelScale"][:2]
    if sx != sy:
        raise ValueError(f"expected square pixels, got {sx} × {sy}")
    tie = geo["ModelTiepoint"]
    if tie[0] != 0 or tie[1] != 0:
        raise ValueError("expected the tie point at pixel (0, 0)")
    return float(tie[3]), float(tie[4]), float(sx)


def class_values(path: Path) -> dict[int, int]:
    """Legend code -> pixel value, for each class of ``icgc.CLASS_RGB``, found by its colour."""
    with tifffile.TiffFile(path) as tif:
        cmap = tif.pages[0].colormap
    if cmap is None:
        raise ValueError("expected a palette image with a colour map")
    by_rgb: dict[tuple[int, int, int], int] = {}
    for i in range(1, cmap.shape[1]):
        by_rgb.setdefault(tuple(int(c) >> 8 for c in cmap[:, i]), i)
    out = {}
    for code, rgb in icgc.CLASS_RGB.items():
        if rgb not in by_rgb:
            raise ValueError(f"class {code}: colour {rgb} is not in the colour map")
        out[code] = by_rgb[rgb]
    return out


def grid_origin() -> tuple[float, float]:
    """Upper-left corner of the 20 m basal-area grid (its header only)."""
    with tifffile.TiffFile(paths.raw("mvba") / mvba.OUT) as tif:
        tie = tif.geotiff_metadata["ModelTiepoint"]
        return float(tie[3]), float(tie[4])


def sample(path: Path, bx0: float, by0: float) -> tuple[np.ndarray, float, float]:
    """The raster's pixel value at each centre of the STEP grid with upper-left corner
    (``bx0``, ``by0``) that falls on the raster, and the sampled block's upper-left corner."""
    with tifffile.TiffFile(path) as tif:
        x0, y0, px = raster_grid(tif)
        page = tif.pages[0]
        h, w = page.shape[:2]
        band_rows = page.tilelength or page.rowsperstrip or h
        # Centres with x0 <= x < x0 + w·px and y0 - h·px < y <= y0: a centre on the right or
        # bottom edge belongs to no pixel.
        c_first = int(np.ceil((x0 - bx0) / STEP - 0.5))
        c_last = int(np.ceil((x0 + w * px - bx0) / STEP - 0.5)) - 1
        r_first = int(np.ceil((by0 - y0) / STEP - 0.5))
        r_last = int(np.ceil((by0 - (y0 - h * px)) / STEP - 0.5)) - 1
        gx = bx0 + STEP * (np.arange(c_first, c_last + 1) + 0.5)
        gy = by0 - STEP * (np.arange(r_first, r_last + 1) + 0.5)
        cols = np.floor((gx - x0) / px).astype(np.int64)
        rows = np.floor((y0 - gy) / px).astype(np.int64)
        out = np.zeros((len(rows), len(cols)), dtype=np.uint8)
        z = zarr.open(tif.aszarr(level=0), mode="r")
        for b0 in range(0, h, band_rows):
            sel = np.nonzero((rows >= b0) & (rows < b0 + band_rows))[0]
            if len(sel) == 0:
                continue
            band = np.asarray(z[b0 : min(b0 + band_rows, h), :])
            out[sel] = band[rows[sel] - b0][:, cols]
    return out, bx0 + STEP * c_first, by0 - STEP * r_first


def cell_counts(
    values: np.ndarray, gx0: float, gy0: float, codes: dict[int, int], universe: np.ndarray
) -> pl.DataFrame:
    """Per study cell, the sample points of each class of ``COLUMNS`` and of any class."""
    rows, cols = np.nonzero(values)
    lon, lat = _TO_WGS84.transform(gx0 + STEP * (cols + 0.5), gy0 - STEP * (rows + 0.5))
    df = pl.DataFrame(
        {
            "cell": pl.Series(grid.cells_for_points(lat, lon), dtype=pl.UInt64),
            "value": values[rows, cols],
        }
    ).filter(pl.col("cell").is_in(universe))
    return (
        df.group_by("cell")
        .agg(
            *[
                (pl.col("value") == codes[code]).sum().cast(pl.Int32).alias(name)
                for code, name in COLUMNS.items()
            ],
            pl.len().cast(pl.Int32).alias("n_any"),
        )
        .sort("cell")
    )


def _sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 22), b""):
            h.update(chunk)
    return h.hexdigest()


def build() -> pl.DataFrame:
    out = paths.processed()
    sample_path, prov_path = out / SAMPLE, out / PROVENANCE
    if sample_path.is_file() and prov_path.is_file():
        prov = json.loads(prov_path.read_text())
        d = np.load(sample_path)
        values, gx0, gy0 = d["classes"], float(d["x0"]), float(d["y0"])
    else:
        tif = icgc.fetch()
        codes = class_values(tif)
        values, gx0, gy0 = sample(tif, *grid_origin())
        np.savez_compressed(sample_path, classes=values, x0=gx0, y0=gy0, step=STEP, epsg=EPSG)
        prov = {
            "source": icgc.URL,
            "downloaded": datetime.now(UTC).date().isoformat(),
            "bytes": tif.stat().st_size,
            "sha256": _sha256(tif),
            "pixel_values": {str(k): v for k, v in codes.items()},
            "pixel_values_note": "found by colour (specification Annex A RGB)",
            "licence": "CC BY 4.0, Institut Cartogràfic i Geològic de Catalunya",
        }
        prov_path.write_text(json.dumps(prov, indent=2) + "\n")
        tif.unlink()  # ADR-0025 decision 2: only the small products stay
    codes = {int(k): int(v) for k, v in prov["pixel_values"].items()}
    universe = pl.read_parquet(out / "h3r7_cell_point.parquet")["cell"].to_numpy()
    df = cell_counts(values, gx0, gy0, codes, universe)
    df.write_parquet(out / OUT)
    return df
