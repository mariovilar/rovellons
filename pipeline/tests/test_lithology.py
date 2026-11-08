"""Lithology: group classes from QUIMISME, pixel classes by centre, cell fractions."""

import h3
import numpy as np
import pytest
from pyproj import Transformer
from shapely.geometry import box

from rovellons import basal_area, lithology

X0, Y0 = 400_000.0, 4_620_000.0
STEP = basal_area.STEP


@pytest.mark.parametrize(
    ("code", "cls"),
    [
        ("Q/Si", "siliceous"),
        ("Si", "siliceous"),
        ("Si/Q", "siliceous"),
        ("Ca", "carbonate"),
        ("Ca/Do", "carbonate"),
        ("Do", "carbonate"),
        ("Ca/Si", "carbonate"),
        ("Si/Ca", "mixed"),  # marls
        ("Mx", "mixed"),
        ("Mx/Ca", "mixed"),
        ("Pl/Mo", "mixed"),
        ("Su", "other"),
        ("Cl", "other"),
        ("", "other"),
        (" ", "other"),
    ],
)
def test_lithology_class_follows_the_dominant_chemistry(code, cls):
    assert lithology.lithology_class(code) == cls


def test_classify_assigns_the_group_holding_each_pixel_centre():
    rows = np.array([0, 0, 0, 1, 1, 1])
    cols = np.array([0, 1, 2, 0, 1, 2])
    west = box(X0, Y0 - 2 * STEP, X0 + 1.5 * STEP, Y0)  # holds the centre of column 0 only
    east = box(X0 + 2 * STEP, Y0 - 2 * STEP, X0 + 3 * STEP, Y0)  # column 2
    out = lithology.classify(rows, cols, X0, Y0, [("siliceous", west), ("carbonate", east)])
    assert out.tolist() == [0, -1, 1, 0, -1, 1]


def test_cell_table_gives_class_fractions_per_cell():
    rows, cols = np.array([0, 0, 0, 0]), np.array([0, 1, 2, 3])
    cls = np.array([0, 0, 1, -1], dtype=np.int8)
    to_wgs = Transformer.from_crs("EPSG:25831", "EPSG:4326", always_xy=True)
    lon, lat = to_wgs.transform(X0 + STEP / 2, Y0 - STEP / 2)
    cell = h3.str_to_int(h3.latlng_to_cell(lat, lon, 7))
    out = lithology.cell_table(rows, cols, cls, X0, Y0, np.array([cell], dtype="uint64"))
    row = out.row(0, named=True)
    assert row["n_px"] == 4 and row["n_none"] == 1
    assert row["frac_siliceous"] == pytest.approx(0.5)
    assert row["frac_carbonate"] == pytest.approx(0.25)
    assert row["frac_mixed"] == 0 and row["frac_other"] == 0
