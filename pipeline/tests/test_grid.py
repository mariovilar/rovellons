"""Spatial aggregation: points → H3 res 7, study cells, cell → ERA5-Land point."""

import h3
import numpy as np
import polars as pl
import pytest
from shapely.geometry import Point, box

from rovellons import grid


def test_points_in_one_cell_share_its_id():
    centre = h3.latlng_to_cell(41.7, 1.8, 7)
    lat, lon = h3.cell_to_latlng(centre)
    # Points well inside the cell (inradius ≈1.2 km): ±300 m around the centre.
    lats = np.array([lat, lat + 0.0027, lat - 0.0027, lat])
    lons = np.array([lon, lon, lon, lon + 0.0036])
    cells = grid.cells_for_points(lats, lons)
    assert cells.dtype == np.uint64
    assert set(cells.tolist()) == {h3.str_to_int(centre)}


def test_resolution_is_7():
    (cell,) = grid.cells_for_points(np.array([41.7]), np.array([1.8]))
    assert h3.get_resolution(h3.int_to_str(int(cell))) == 7


def test_cells_in_uses_centroid_containment():
    poly = box(1.70, 41.60, 1.90, 41.80)
    cells = grid.cells_in(poly)
    lat, lon = grid.centroids(cells)
    assert all(poly.contains(Point(o, a)) for a, o in zip(lat, lon, strict=True))
    # Brute force: every res-7 cell around the box whose centroid is inside must be listed.
    ring = h3.grid_disk(h3.latlng_to_cell(41.70, 1.80, 7), 12)
    expected = {h3.str_to_int(c) for c in ring if poly.contains(Point(h3.cell_to_latlng(c)[::-1]))}
    assert set(cells.tolist()) == expected


def test_universe_adds_buffer_cells_without_duplicates():
    poly = box(1.70, 41.60, 1.90, 41.80)
    inside = grid.cells_in(poly)
    outside = grid.cells_for_points(np.array([41.85]), np.array([1.80]))
    u = grid.universe(poly, np.concatenate([outside, inside[:3]]))
    assert len(u) == len(inside) + 1
    assert np.all(np.diff(u.astype(np.int64)) != 0)


def test_haversine_one_degree_of_latitude():
    assert grid.haversine_km(41.0, 1.0, 42.0, 1.0) == pytest.approx(111.19, abs=0.05)


def test_cell_point_map_picks_nearest_valid_point():
    # Three 0.1° points; the sea point (3.0 E) is not in `points`, so the coastal cell
    # falls back to the nearest land point.
    points = pl.DataFrame({"point_id": [10, 11], "lat": [41.7, 41.7], "lon": [2.8, 2.9]})
    cells = grid.cells_for_points(np.array([41.70, 41.70]), np.array([2.81, 2.99]))
    m = grid.cell_point_map(cells, points)
    assert m["point_id"].to_list() == [10, 11]
    lat, lon = grid.centroids(cells)
    expected = grid.haversine_km(lat, lon, np.array([41.7, 41.7]), np.array([2.8, 2.9]))
    assert m["point_distance_km"].to_numpy() == pytest.approx(expected)
    assert m["cell_h3"].to_list() == [h3.int_to_str(int(c)) for c in cells]
