"""CORINE Land Cover 2018 forest polygons for the NDVI mask (ADR-0018 decision 3).

The CLC2018 vector layer (the master product; the 100 m raster is derived from it) from the EEA
MapServer, queried for classes 312 (coniferous forest) and 313 (mixed forest) inside the
envelope of the study area. The query is open, unlike the raster downloads (2026-11-08).
Geometries are requested in the layer's own CRS, ETRS89-LAEA (EPSG:3035), so nothing is
reprojected on the server. Pages of ``PAGE`` features are merged into
``data/raw/corine/clc2018_312_313.geojson.gz`` (gzip, lossless).

Reuse: "Generated using European Union's Copernicus Land Monitoring Service information"
(CLMS data policy, https://land.copernicus.eu/en/data-policy).
"""

import gzip
import json
from datetime import UTC, datetime
from pathlib import Path

import requests

from rovellons import paths

LAYER = "https://image.discomap.eea.europa.eu/arcgis/rest/services/Corine/CLC2018_LAEA/MapServer/0"
CLASSES = ("312", "313")
CRS = "EPSG:3035"
PAGE = 250  # maxRecordCount is 1000, but large pages fail on the server (2026-11-08)
OUT = "clc2018_312_313.geojson.gz"


def query_params(
    envelope: tuple[float, float, float, float], offset: int, size: int = PAGE
) -> dict:
    """Query for one page; ``envelope`` = (west, south, east, north) in degrees."""
    codes = ",".join(f"'{c}'" for c in CLASSES)
    return {
        "where": f"Code_18 IN ({codes})",
        "geometry": ",".join(str(v) for v in envelope),
        "geometryType": "esriGeometryEnvelope",
        "inSR": 4326,
        "spatialRel": "esriSpatialRelIntersects",
        "outFields": "Code_18,ID",
        "outSR": CRS.split(":")[1],
        "orderByFields": "OBJECTID",
        "resultOffset": offset,
        "resultRecordCount": size,
        "f": "geojson",
    }


def count_params(envelope: tuple[float, float, float, float]) -> dict:
    """Count query: the paging fields would cap the count at one page, so they are dropped."""
    paging = ("orderByFields", "resultOffset", "resultRecordCount")
    base = {k: v for k, v in query_params(envelope, 0).items() if k not in paging}
    return base | {"returnCountOnly": "true", "f": "json"}


def fetch(envelope: tuple[float, float, float, float], session=None) -> Path:
    """Download every class 312/313 polygon intersecting ``envelope``."""
    session = session or requests.Session()
    count = session.get(f"{LAYER}/query", params=count_params(envelope), timeout=120)
    count.raise_for_status()
    expected = count.json()["count"]
    features: list[dict] = []
    size = PAGE
    while len(features) < expected:
        params = query_params(envelope, len(features), size)
        r = session.get(f"{LAYER}/query", params=params, timeout=300)
        payload = r.json() if r.status_code == 200 else {"error": f"HTTP {r.status_code}"}
        if "error" in payload:  # ArcGIS also reports failures with HTTP 200
            if size == 1:
                raise RuntimeError(f"CLC query failed at offset {len(features)}: {payload}")
            size //= 2  # pages with large polygons fail on the server: retry smaller
            continue
        page = payload.get("features", [])
        if not page:
            break
        features.extend(page)
        size = PAGE
    if len(features) != expected:
        raise RuntimeError(f"CLC query returned {len(features)} features, expected {expected}")
    collection = {
        "type": "FeatureCollection",
        "crs": CRS,
        "source": LAYER,
        "classes": list(CLASSES),
        "envelope_wgs84": list(envelope),
        "retrieved": datetime.now(UTC).isoformat(timespec="seconds"),
        "licence": "Copernicus Land Monitoring Service data policy (full, free and open)",
        "features": features,
    }
    out = paths.raw("corine") / OUT
    out.write_bytes(gzip.compress(json.dumps(collection).encode()))
    return out
