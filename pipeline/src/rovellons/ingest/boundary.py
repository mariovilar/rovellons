"""Catalonia boundary from the ICGC administrative divisions (CC BY 4.0).

Release v2r2 of 2026-01-20, GeoJSON in geographic ETRS89 (treated as WGS84: the two differ by
less than a metre). The 1:50,000 layer keeps the islets; its official area is 32,104.6 km².
"""

import json
import zipfile
from pathlib import Path

import numpy as np
import requests
import shapely
from pyproj import Transformer
from shapely.geometry import shape
from shapely.geometry.base import BaseGeometry
from shapely.geometry.polygon import orient

from rovellons import paths

URL = (
    "https://datacloud.icgc.cat/datacloud/divisions-administratives/json/"
    "divisions-administratives-v2r2-20260120.zip"
)
MEMBER = "divisions-administratives-v2r2-catalunya-50000-20260120.json"

# Metric CRS for buffers and point-in-polygon tests: ETRS89 / UTM zone 31N.
UTM31 = "EPSG:25831"
_TO_UTM = Transformer.from_crs("EPSG:4326", UTM31, always_xy=True)
_TO_WGS = Transformer.from_crs(UTM31, "EPSG:4326", always_xy=True)

# Records are kept up to this distance outside the boundary, so that grid-centroid
# coordinates that fall in the sea are not lost (owner's decision, 2026-10-24).
CLIP_BUFFER_M = 1000.0


def boundary_path() -> Path:
    return paths.raw("boundary") / MEMBER


def download() -> Path:
    dest = paths.raw("boundary")
    archive = dest / URL.rsplit("/", 1)[1]
    if not archive.exists():
        with requests.get(URL, stream=True, timeout=120) as r:
            r.raise_for_status()
            with open(archive, "wb") as f:
                for chunk in r.iter_content(1 << 20):
                    f.write(chunk)
    with zipfile.ZipFile(archive) as z:
        z.extract(MEMBER, dest)
    return dest / MEMBER


def load(path: Path | None = None) -> BaseGeometry:
    """The Catalonia MultiPolygon in lon/lat."""
    data = json.loads((path or boundary_path()).read_text())
    (feature,) = data["features"]
    return shape(feature["geometry"])


def _reproject(geom: BaseGeometry, transformer: Transformer) -> BaseGeometry:
    return shapely.transform(
        geom, lambda xy: np.column_stack(transformer.transform(xy[:, 0], xy[:, 1]))
    )


def to_utm(geom: BaseGeometry) -> BaseGeometry:
    return _reproject(geom, _TO_UTM)


def to_wgs(geom: BaseGeometry) -> BaseGeometry:
    return _reproject(geom, _TO_WGS)


def clip_area(boundary: BaseGeometry, buffer_m: float = CLIP_BUFFER_M) -> BaseGeometry:
    """The boundary buffered by ``buffer_m``, in UTM 31N, prepared for point tests."""
    area = to_utm(boundary).buffer(buffer_m)
    shapely.prepare(area)
    return area


def gbif_wkt(boundary: BaseGeometry, buffer_m: float = 2000.0, simplify_m: float = 500.0) -> str:
    """A simplified polygon for the GBIF ``within`` predicate.

    It must contain ``clip_area`` so that the exact clip happens locally: Douglas-Peucker moves
    the outline by at most ``simplify_m``, so ``buffer_m - simplify_m`` must exceed
    ``CLIP_BUFFER_M``. GBIF expects counter-clockwise exterior rings.
    """
    if buffer_m - simplify_m <= CLIP_BUFFER_M:
        raise ValueError("buffer_m - simplify_m must exceed the local clip buffer")
    utm = to_utm(boundary).buffer(buffer_m).simplify(simplify_m, preserve_topology=True)
    wgs = to_wgs(utm)
    parts = getattr(wgs, "geoms", [wgs])
    oriented = shapely.MultiPolygon([orient(p, sign=1.0) for p in parts])
    geom = oriented.geoms[0] if len(oriented.geoms) == 1 else oriented
    return shapely.to_wkt(geom, rounding_precision=5)
