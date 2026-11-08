"""Cell basal area: GeoTIFF grid checks, forest mask on pixel centres, means without no-data."""

import h3
import numpy as np
import pytest
import tifffile
from pyproj import Transformer
from shapely.geometry import box

from rovellons import basal_area

X0, Y0 = 400_000.0, 4_620_000.0  # upper-left corner, EPSG:25831 (central Catalonia)
STEP = basal_area.STEP


def _write(path, data, epsg=25831, scale=STEP):
    keys = [1, 1, 0, 3, 1024, 0, 1, 1, 1025, 0, 1, 1, 3072, 0, 1, epsg]
    tifffile.imwrite(
        path,
        np.asarray(data, dtype="float32"),
        extratags=[
            (34735, "H", len(keys), keys, True),
            (33550, "d", 3, (scale, scale, 0.0), True),
            (33922, "d", 6, (0.0, 0.0, 0.0, X0, Y0, 0.0), True),
        ],
    )
    return path


def test_read_grid_returns_the_array_and_upper_left_corner(tmp_path):
    data = np.arange(12, dtype="float32").reshape(3, 4)
    g, x0, y0 = basal_area.read_grid(_write(tmp_path / "g.tif", data))
    assert np.array_equal(g, data) and (x0, y0) == (X0, Y0)


@pytest.mark.parametrize(("kw", "msg"), [({"epsg": 3035}, "EPSG"), ({"scale": 25.0}, "pixels")])
def test_read_grid_rejects_another_grid(tmp_path, kw, msg):
    with pytest.raises(ValueError, match=msg):
        basal_area.read_grid(_write(tmp_path / "g.tif", np.zeros((2, 2)), **kw))


def test_forest_mask_takes_pixels_whose_centre_is_inside():
    # columns 1–2 and rows 0–1 have their centres inside; the box edges sit on pixel quarters
    poly = box(X0 + 15, Y0 - 45, X0 + 65, Y0 + 5)
    mask = basal_area.forest_mask((4, 5), X0, Y0, [poly])
    expected = np.zeros((4, 5), dtype=bool)
    expected[0:2, 1:3] = True
    assert np.array_equal(mask, expected)


def test_cell_table_averages_forest_pixels_with_a_value():
    g = np.array([[10.0, 20.0, 0.0], [30.0, 99.0, 0.0]])
    mask = np.array([[True, True, True], [True, False, False]])
    to_wgs = Transformer.from_crs("EPSG:25831", "EPSG:4326", always_xy=True)
    lon, lat = to_wgs.transform(X0 + STEP / 2, Y0 - STEP / 2)
    cell = h3.str_to_int(h3.latlng_to_cell(lat, lon, 7))
    out = basal_area.cell_table(g, mask, X0, Y0, np.array([cell], dtype="uint64"))
    row = out.row(0, named=True)
    assert out.height == 1 and row["cell"] == cell
    assert row["n_mask_px"] == 4 and row["n_px"] == 3  # the 0 pixel has no value
    assert row["g_mean"] == pytest.approx(20.0) and row["g_median"] == pytest.approx(20.0)
