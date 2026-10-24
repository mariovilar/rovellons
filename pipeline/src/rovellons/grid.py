"""Spatial aggregation to H3 (ADR-0012) and the cell → ERA5-Land grid point mapping (ADR-0013)."""

import h3
import numpy as np
import polars as pl
from shapely.geometry.base import BaseGeometry

RESOLUTION = 7
EARTH_RADIUS_KM = 6371.0088


def cells_for_points(lat: np.ndarray, lon: np.ndarray, res: int = RESOLUTION) -> np.ndarray:
    """H3 cell (as uint64) containing each point."""
    return np.fromiter(
        (h3.str_to_int(h3.latlng_to_cell(a, o, res)) for a, o in zip(lat, lon, strict=True)),
        dtype=np.uint64,
        count=len(lat),
    )


def cells_in(boundary: BaseGeometry, res: int = RESOLUTION) -> np.ndarray:
    """Cells whose centroid falls inside the boundary (lon/lat geometry)."""
    cells = h3.geo_to_cells(boundary, res)
    return np.sort(np.fromiter((h3.str_to_int(c) for c in cells), dtype=np.uint64))


def universe(boundary: BaseGeometry, extra_cells: np.ndarray, res: int = RESOLUTION) -> np.ndarray:
    """Study cells: centroid inside Catalonia, plus cells of kept presences in the 1 km buffer."""
    return np.union1d(cells_in(boundary, res), extra_cells.astype(np.uint64))


def centroids(cells: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    latlng = np.array([h3.cell_to_latlng(h3.int_to_str(int(c))) for c in cells])
    return latlng[:, 0], latlng[:, 1]


def haversine_km(lat1, lon1, lat2, lon2) -> np.ndarray:
    lat1, lon1, lat2, lon2 = map(np.radians, (lat1, lon1, lat2, lon2))
    a = (
        np.sin((lat2 - lat1) / 2) ** 2
        + np.cos(lat1) * np.cos(lat2) * np.sin((lon2 - lon1) / 2) ** 2
    )
    return 2 * EARTH_RADIUS_KM * np.arcsin(np.sqrt(a))


def nearest_point(
    lat: np.ndarray, lon: np.ndarray, pt_lat: np.ndarray, pt_lon: np.ndarray
) -> tuple[np.ndarray, np.ndarray]:
    """Index of, and distance to, the nearest grid point for each location."""
    d = haversine_km(lat[:, None], lon[:, None], pt_lat[None, :], pt_lon[None, :])
    idx = d.argmin(axis=1)
    return idx, d[np.arange(len(lat)), idx]


def cell_point_map(cells: np.ndarray, points: pl.DataFrame) -> pl.DataFrame:
    """Assign each cell to its nearest valid ERA5-Land grid point.

    ``points`` has ``point_id``, ``lat``, ``lon`` and holds only points with complete land data,
    so a coastal cell whose nearest point is sea falls back to the nearest land point.
    """
    lat, lon = centroids(cells)
    idx, dist = nearest_point(lat, lon, points["lat"].to_numpy(), points["lon"].to_numpy())
    return pl.DataFrame(
        {
            "cell": pl.Series(cells, dtype=pl.UInt64),
            "cell_h3": [h3.int_to_str(int(c)) for c in cells],
            "cell_lat": lat,
            "cell_lon": lon,
            "point_id": points["point_id"].to_numpy()[idx],
            "point_distance_km": dist,
        }
    )
