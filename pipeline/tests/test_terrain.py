"""Cell elevation from the 90 m mosaic."""

import numpy as np
import pytest
from pyproj import Transformer

from rovellons import grid, terrain


def _mosaic():
    """A 90 m grid of ±6 km around 41.7 N 1.8 E whose height equals easting − 390,000 m."""
    cx, cy = Transformer.from_crs("EPSG:4326", "EPSG:25831", always_xy=True).transform(1.8, 41.7)
    x = cx - 6000 + 90 * (np.arange(134) + 0.5)
    y = cy + 6000 - 90 * (np.arange(134) + 0.5)  # north to south
    z = np.tile((x - 390_000.0).astype("float32"), (len(y), 1))
    z[:5, :] = np.nan  # a strip of sea in the north
    return z, x, y


def test_cell_mean_and_centroid_follow_the_terrain():
    z, x, y = _mosaic()
    cell = grid.cells_for_points(np.array([41.7]), np.array([1.8]))
    by_cell = terrain.cell_elevation(z, x, y)
    row = by_cell.filter(by_cell["cell"] == cell[0]).row(0, named=True)
    assert row["elev_samples"] > 400  # ≈5 km² of 90 m samples
    lat, lon = grid.centroids(cell)
    cx, _ = Transformer.from_crs("EPSG:4326", "EPSG:25831", always_xy=True).transform(lon, lat)
    assert row["elev_mean_m"] == pytest.approx(cx[0] - 390_000.0, abs=150)
    centroid = terrain.centroid_elevation(cell, z, x, y)[0]
    assert centroid == pytest.approx(cx[0] - 390_000.0, abs=46)  # within half a cell


def test_centroid_outside_the_mosaic_is_nan():
    z, x, y = _mosaic()
    far = grid.cells_for_points(np.array([42.5]), np.array([3.0]))
    assert np.isnan(terrain.centroid_elevation(far, z, x, y)[0])


@pytest.mark.parametrize(
    ("value", "expected"),
    [
        ("413512N", 41 + 35 / 60 + 12 / 3600),
        ("0012345E", 1 + 23 / 60 + 45 / 3600),
        ("0012345W", -(1 + 23 / 60 + 45 / 3600)),
    ],
)
def test_dms(value, expected):
    assert terrain.dms(value) == pytest.approx(expected)
