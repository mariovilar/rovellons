"""Forest from the ICGC land-cover map 2024, per H3 cell and as a 20 m class sample (ADR-0025).

Kept as the record of ADR-0025's checks. Since the ADR was accepted (2026-11-29) the pipeline does
this: ``rovellons build icgc-forest`` (``landcover.py``, same sampling, plus the exclusion of a
centre exactly on the raster's right or bottom edge, which this script would read outside).

ADR-0025 (Proposed) would replace CORINE 2018 with the ICGC land-cover map as the forest mask.
This script reads the 1 m GeoTIFF (``cobertes-sol-v1r0-2024.tif``) in strips and samples it at
the centres of the 20 m basal-area grid (``raw/mvba``, EPSG:25831; the grid ``basal_area.py``
counts CORINE forest on), so ICGC and CORINE shares are counted on the same pixels:

- ``h3r7_icgc2024.parquet``: per study cell (``h3r7_cell_point.parquet``), the number of 20 m
  sample points of each class of interest (221 dense conifer, 225 open conifer, 231 burnt) and of
  any class. A class's area is ``n × 400 m²``; ADR-0025's share is ``(n221 + n225) × 400 / area``.
- ``icgc2024_classes_20m.npz``: the sampled pixel values (uint8) with the grid's origin and step,
  for the web layer of ADR-0026 and for other class choices, without downloading the map again.

The GeoTIFF is a palette image: its pixel values are 1-41 (0 = no data), not the legend codes.
A class's value is found by its colour: the specification gives each class's RGB (Annex A:
221 = 51,204,51; 225 = 25,230,30; 231 = 40,40,40) and the file's colour map holds them at
values 7, 11 and 17 [DATA: 2026-11-29]. The script checks this on every run.

With OUT_DIR/icgc2024_classes_20m.npz already present, the GeoTIFF is not read again (pass it
anyway: its colour map is read).

Usage (repository root; ROVELLONS_DATA is the data root):
    ROVELLONS_DATA=/path env -u VIRTUAL_ENV uv run --project pipeline \\
        python scripts/landcover/icgc_forest.py ICGC_TIF OUT_DIR
"""

import sys
import time
from pathlib import Path

import numpy as np
import polars as pl
import tifffile
import zarr
from pyproj import Transformer
from rovellons import grid, paths
from rovellons.ingest import mvba

EPSG = 25831
STEP = 20  # m, the basal-area grid
# Column: (legend code, RGB in the specification's Annex A).
CLASSES = {
    "n221": (221, (51, 204, 51)),
    "n225": (225, (25, 230, 30)),
    "n231": (231, (40, 40, 40)),
}
_TO_WGS84 = Transformer.from_crs(f"EPSG:{EPSG}", "EPSG:4326", always_xy=True)


def geo(tif: tifffile.TiffFile) -> tuple[float, float, float]:
    """(x, y) of the raster's upper-left corner and its pixel size, after checking the grid."""
    g = tif.geotiff_metadata or {}
    if g.get("ProjectedCSTypeGeoKey") != EPSG:
        raise ValueError(f"expected EPSG:{EPSG}, got {g.get('ProjectedCSTypeGeoKey')}")
    if int(g.get("GTRasterTypeGeoKey", 1)) != 1:
        raise ValueError("expected PixelIsArea")
    sx, sy = g["ModelPixelScale"][:2]
    if sx != sy:
        raise ValueError(f"expected square pixels, got {sx} × {sy}")
    tie = g["ModelTiepoint"]
    if tie[0] != 0 or tie[1] != 0:
        raise ValueError("expected the tie point at pixel (0, 0)")
    return float(tie[3]), float(tie[4]), float(sx)


def basal_origin() -> tuple[float, float]:
    """Upper-left corner of the 20 m basal-area grid (its header only)."""
    with tifffile.TiffFile(paths.raw("mvba") / mvba.OUT) as tif:
        tie = tif.geotiff_metadata["ModelTiepoint"]
        return float(tie[3]), float(tie[4])


def sample(path: Path) -> tuple[np.ndarray, float, float]:
    """Class codes at the 20 m grid's centres over the raster's extent, and that grid's origin."""
    bx0, by0 = basal_origin()
    with tifffile.TiffFile(path) as tif:
        x0, y0, px = geo(tif)
        page = tif.pages[0]
        h, w = page.shape[:2]
        th = page.tilelength or page.rowsperstrip or 512
        print(
            f"raster {w} × {h} px of {px} m, tiles {page.tilewidth}×{page.tilelength}, "
            f"{page.compression.name}, dtype {page.dtype}",
            flush=True,
        )
        # 20 m centres inside the raster, on the basal-area grid.
        c_first = int(np.ceil((x0 - bx0) / STEP - 0.5))
        c_last = int(np.floor((x0 + w * px - bx0) / STEP - 0.5))
        r_first = int(np.ceil((by0 - y0) / STEP - 0.5))
        r_last = int(np.floor((by0 - (y0 - h * px)) / STEP - 0.5))
        gx = bx0 + STEP * (np.arange(c_first, c_last + 1) + 0.5)
        gy = by0 - STEP * (np.arange(r_first, r_last + 1) + 0.5)
        cols = np.floor((gx - x0) / px).astype(np.int64)
        rows = np.floor((y0 - gy) / px).astype(np.int64)
        out = np.zeros((len(rows), len(cols)), dtype=np.uint8)
        z = zarr.open(tif.aszarr(level=0), mode="r")
        t0 = time.time()
        for b0 in range(0, h, th):
            sel = np.nonzero((rows >= b0) & (rows < b0 + th))[0]
            if len(sel) == 0:
                continue
            band = np.asarray(z[b0 : min(b0 + th, h), :])
            out[sel] = band[rows[sel] - b0][:, cols]
            if (b0 // th) % 20 == 0:
                print(f"  rows {b0}/{h}, {time.time() - t0:.0f} s", flush=True)
    gx0 = bx0 + STEP * c_first
    gy0 = by0 - STEP * r_first
    return out, gx0, gy0


def class_values(path: Path) -> dict[str, int]:
    """The pixel value of each class of interest, found by its colour in the file's colour map."""
    with tifffile.TiffFile(path) as tif:
        cmap = tif.pages[0].colormap
    rgb = {tuple(int(c) >> 8 for c in cmap[:, i]): i for i in range(1, cmap.shape[1])}
    out = {}
    for col, (code, colour) in CLASSES.items():
        if colour not in rgb:
            raise ValueError(f"class {code}: colour {colour} not in the colour map")
        out[col] = rgb[colour]
    return out


def cell_counts(
    classes: np.ndarray, gx0: float, gy0: float, values: dict[str, int]
) -> pl.DataFrame:
    """Per study cell, the sample points of each class of interest and of any class."""
    universe = pl.read_parquet(paths.processed() / "h3r7_cell_point.parquet")[
        "cell"
    ].to_numpy()
    rows, cols = np.nonzero(classes)
    lon, lat = _TO_WGS84.transform(gx0 + STEP * (cols + 0.5), gy0 - STEP * (rows + 0.5))
    t0 = time.time()
    cells = grid.cells_for_points(lat, lon)
    print(f"  {len(cells):,} points to cells in {time.time() - t0:.0f} s", flush=True)
    code = classes[rows, cols]
    df = pl.DataFrame({"cell": pl.Series(cells, dtype=pl.UInt64), "code": code}).filter(
        pl.col("cell").is_in(universe)
    )
    return (
        df.group_by("cell")
        .agg(
            *[
                (pl.col("code") == v).sum().cast(pl.Int32).alias(k)
                for k, v in values.items()
            ],
            pl.len().cast(pl.Int32).alias("n_any"),
        )
        .sort("cell")
    )


def main() -> None:
    tif, out = Path(sys.argv[1]), Path(sys.argv[2])
    out.mkdir(parents=True, exist_ok=True)
    values = class_values(tif)
    print("pixel values:", values, flush=True)
    npz = out / "icgc2024_classes_20m.npz"
    if npz.exists():
        d = np.load(npz)
        classes, gx0, gy0 = d["classes"], float(d["x0"]), float(d["y0"])
    else:
        classes, gx0, gy0 = sample(tif)
        np.savez_compressed(npz, classes=classes, x0=gx0, y0=gy0, step=STEP, epsg=EPSG)
    counts = cell_counts(classes, gx0, gy0, values)
    counts.write_parquet(out / "h3r7_icgc2024.parquet")
    codes, n = np.unique(classes, return_counts=True)
    print(
        "class counts (20 m samples):",
        dict(zip(codes.tolist(), n.tolist(), strict=True)),
    )
    print(counts.select(pl.len(), pl.sum("n221", "n225", "n231", "n_any")))


if __name__ == "__main__":
    main()
