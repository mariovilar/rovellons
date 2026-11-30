"""The conifer forest inside each hexagon, as a cell-index image for the website (ADR-0026).

- Source: the 20 m sample of the ICGC land-cover map 2024 (``landcover``, ADR-0025): a pixel is
  forest when its class is 221 or 225, the classes of the forest mask.
- Grid: Web Mercator (EPSG:3857), square pixels of ``RESOLUTION_M`` ground metres at the extent's
  middle latitude, over the bounding box of the frozen forest cells. Each pixel takes the 20 m
  sample point it falls in (nearest centre).
- Value: a forest pixel inside a forest cell holds that cell's index in the bundle's
  ``cells.json`` plus 1 (``bundle._cells_model``: forest cells in H3 string order), as
  ``R = v >> 8``, ``G = v & 255``, ``B = 0``, ``A = 255``; every other pixel is ``0, 0, 0, 0``.
  The website colours each pixel from a per-week palette indexed by ``v - 1``.
- Tiles: ``GRID × GRID`` PNG files (8-bit RGBA, no colour profile, deterministic bytes), so each
  stays under phones' texture limits and the repository's 500 KB hook; tiles without forest are
  not written (3 × 3 left the central tile at 509,944 bytes, 2026-11-30).

Written to ``pipeline/frozen/m2/forest/`` with ``forest_layer.json`` (tiles, their lon/lat
bounds, the resolution, and the SHA-256 of the forest cells' H3 list the indexes refer to). It is
committed with the other frozen files; ``bundle.write`` copies it into the bundle and refuses it
when the forest cells have changed since (run ``rovellons freeze forest-layer`` again).
"""

import hashlib
import json
import math
import struct
import zlib
from pathlib import Path

import h3
import numpy as np
from pyproj import Transformer

from rovellons import frozen, landcover, paths
from rovellons.ingest import icgc

RESOLUTION_M = 50
GRID = 4
DIR = "forest"
META = "forest_layer.json"

_MERC_TO_LL = Transformer.from_crs("EPSG:3857", "EPSG:4326", always_xy=True)
_LL_TO_MERC = Transformer.from_crs("EPSG:4326", "EPSG:3857", always_xy=True)
_LL_TO_UTM = Transformer.from_crs("EPSG:4326", f"EPSG:{landcover.EPSG}", always_xy=True)


def cells_sha256(names: list[str]) -> str:
    """SHA-256 of the forest cells' H3 strings, one per line, in bundle order."""
    return hashlib.sha256("\n".join(names).encode()).hexdigest()


def png_rgba(rgba: np.ndarray) -> bytes:
    """An 8-bit RGBA PNG of ``rgba`` (H × W × 4 uint8): no ancillary chunks, so equal arrays
    give equal bytes and browsers decode the values unchanged. No row filter: filter 2 (Up) made
    the 50 m layer 2.5 MB instead of 1.8 MB [DATA: 2026-11-30]."""
    h, w, _ = rgba.shape
    raw = np.concatenate([np.zeros((h, 1), np.uint8), rgba.reshape(h, w * 4)], axis=1).tobytes()

    def chunk(kind: bytes, data: bytes) -> bytes:
        return (
            struct.pack(">I", len(data))
            + kind
            + data
            + struct.pack(">I", zlib.crc32(kind + data) & 0xFFFFFFFF)
        )

    return (
        b"\x89PNG\r\n\x1a\n"
        + chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 6, 0, 0, 0))
        + chunk(b"IDAT", zlib.compress(raw, 9))
        + chunk(b"IEND", b"")
    )


def extent(names: list[str]) -> tuple[float, float, float, float]:
    """(west, south, east, north) of the cells' hexagons, in degrees."""
    lat, lon = np.array([p for n in names for p in h3.cell_to_boundary(n)]).T
    return float(lon.min()), float(lat.min()), float(lon.max()), float(lat.max())


def tile_values(
    xs: np.ndarray,
    ys: np.ndarray,
    forest: np.ndarray,
    gx0: float,
    gy0: float,
    index: dict[int, int],
) -> np.ndarray:
    """Cell index + 1 (0 = none) at Web Mercator pixel centres ``xs`` × ``ys`` (``ys`` north to
    south), from the 20 m forest flags ``forest`` whose upper-left corner is (``gx0``, ``gy0``)."""
    xx, yy = np.meshgrid(xs, ys)
    lon, lat = _MERC_TO_LL.transform(xx, yy)
    ux, uy = _LL_TO_UTM.transform(lon, lat)
    c = np.floor((ux - gx0) / landcover.STEP).astype(np.int64)
    r = np.floor((gy0 - uy) / landcover.STEP).astype(np.int64)
    ok = (r >= 0) & (r < forest.shape[0]) & (c >= 0) & (c < forest.shape[1])
    hit = np.zeros(xx.shape, dtype=bool)
    hit[ok] = forest[r[ok], c[ok]]
    out = np.zeros(xx.shape, dtype=np.uint16)
    rows, cols = np.nonzero(hit)
    for a, b in zip(rows.tolist(), cols.tolist(), strict=True):
        i = index.get(h3.str_to_int(h3.latlng_to_cell(lat[a, b], lon[a, b], 7)))
        if i is not None:
            out[a, b] = i + 1
    return out


def rgba(values: np.ndarray) -> np.ndarray:
    out = np.zeros((*values.shape, 4), dtype=np.uint8)
    out[..., 0] = values >> 8
    out[..., 1] = values & 255
    out[..., 3] = np.where(values > 0, 255, 0)
    return out


def build() -> dict:
    """Write the tiles and ``forest_layer.json`` into the frozen directory; return the metadata."""
    out = paths.processed()
    prov = json.loads((out / landcover.PROVENANCE).read_text())
    codes = {int(k): int(v) for k, v in prov["pixel_values"].items()}
    sample = np.load(out / landcover.SAMPLE)
    forest = np.isin(sample["classes"], [codes[c] for c in icgc.FOREST_CLASSES])
    gx0, gy0 = float(sample["x0"]), float(sample["y0"])

    names = frozen.forest_cells()["h3"].to_list()
    if names != sorted(names):
        raise RuntimeError("forest cells in frozen order differ from H3 string order")
    index = {h3.str_to_int(n): i for i, n in enumerate(names)}
    if len(names) + 1 > 0xFFFF:
        raise ValueError("too many forest cells for a 16-bit index")

    west, south, east, north = extent(names)
    (mx0, mx1), (my0, my1) = _LL_TO_MERC.transform([west, east], [south, north])
    px = RESOLUTION_M / math.cos(math.radians((south + north) / 2))
    width, height = math.ceil((mx1 - mx0) / px), math.ceil((my1 - my0) / px)
    tw, th = math.ceil(width / GRID), math.ceil(height / GRID)

    target = frozen.frozen_dir() / DIR
    target.mkdir(parents=True, exist_ok=True)
    for old in target.glob("*.png"):
        old.unlink()
    tiles = []
    for tr in range(GRID):
        for tc in range(GRID):
            c0, c1 = tc * tw, min((tc + 1) * tw, width)
            r0, r1 = tr * th, min((tr + 1) * th, height)
            xs = mx0 + px * (np.arange(c0, c1) + 0.5)
            ys = my1 - px * (np.arange(r0, r1) + 0.5)
            values = tile_values(xs, ys, forest, gx0, gy0, index)
            if not values.any():
                continue  # no forest cell's forest here (sea, or outside the study area)
            name = f"forest_{tr}{tc}.png"
            (target / name).write_bytes(png_rgba(rgba(values)))
            (w_, n_), (e_, s_) = (
                _MERC_TO_LL.transform(mx0 + px * c0, my1 - px * r0),
                _MERC_TO_LL.transform(mx0 + px * c1, my1 - px * r1),
            )
            tiles.append(
                {
                    "path": f"{DIR}/{name}",
                    "bounds": [w_, s_, e_, n_],
                    "width": c1 - c0,
                    "height": r1 - r0,
                    "forest_px": int((values > 0).sum()),
                }
            )
    meta = {
        "resolution_m": RESOLUTION_M,
        "crs": "EPSG:3857",
        "encoding": "R = (i + 1) >> 8, G = (i + 1) & 255, A = 255; i = index in cells.json",
        "cells": len(names),
        "cells_sha256": cells_sha256(names),
        "source_sha256": prov["sha256"],
        "tiles": tiles,
    }
    (frozen.frozen_dir() / META).write_text(json.dumps(meta, indent=2) + "\n")
    return meta


def load() -> dict | None:
    """The committed ``forest_layer.json``, or None when there is none."""
    path = frozen.frozen_dir() / META
    return json.loads(path.read_text()) if path.is_file() else None


def tile_path(rel: str) -> Path:
    return frozen.frozen_dir() / rel
