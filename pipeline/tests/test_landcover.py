"""ICGC land cover (ADR-0025): classes by colour, the 20 m sample on the basal-area grid, counts."""

import h3
import numpy as np
import pytest
import tifffile
from pyproj import Transformer

from rovellons import landcover
from rovellons.ingest import icgc

X0, Y0 = 400_000.0, 4_620_000.0  # upper-left corner of the raster, EPSG:25831
STEP = landcover.STEP


def _cmap() -> np.ndarray:
    """A 256-entry colour map with the three classes at values 7, 11 and 17, as in the 2024 file."""
    cmap = np.zeros((3, 256), dtype=np.uint16)
    for value, code in ((7, 221), (11, 225), (17, 231)):
        cmap[:, value] = [c * 257 for c in icgc.CLASS_RGB[code]]
    cmap[:, 1] = [255 * 257, 255 * 257, 0]  # another class
    return cmap


def _write(path, data, epsg=25831, scale=1.0, cmap=None, x0=X0, y0=Y0, tile=None):
    keys = [1, 1, 0, 3, 1024, 0, 1, 1, 1025, 0, 1, 1, 3072, 0, 1, epsg]
    tifffile.imwrite(
        path,
        np.asarray(data, dtype="uint8"),
        photometric="palette",
        colormap=_cmap() if cmap is None else cmap,
        tile=tile,
        extratags=[
            (34735, "H", len(keys), keys, True),
            (33550, "d", 3, (scale, scale, 0.0), True),
            (33922, "d", 6, (0.0, 0.0, 0.0, x0, y0, 0.0), True),
        ],
    )
    return path


def test_class_values_finds_each_class_by_its_colour(tmp_path):
    path = _write(tmp_path / "m.tif", np.zeros((4, 4)))
    assert landcover.class_values(path) == {221: 7, 225: 11, 231: 17}


def test_class_values_stops_when_a_colour_is_missing(tmp_path):
    cmap = _cmap()
    cmap[:, 11] = 0
    path = _write(tmp_path / "m.tif", np.zeros((4, 4)), cmap=cmap)
    with pytest.raises(ValueError, match="225"):
        landcover.class_values(path)


def test_raster_grid_rejects_another_crs(tmp_path):
    path = _write(tmp_path / "m.tif", np.zeros((4, 4)), epsg=3035)
    with tifffile.TiffFile(path) as tif, pytest.raises(ValueError, match="EPSG"):
        landcover.raster_grid(tif)


@pytest.mark.parametrize("tile", [None, (16, 16)])
def test_sample_reads_the_pixel_under_each_grid_centre(tmp_path, tile):
    # 1 m raster of 64 x 80 px whose value encodes its own row and column block.
    rows, cols = np.mgrid[0:64, 0:80]
    data = (rows // 20) * 10 + (cols // 20) + 1
    path = _write(tmp_path / "m.tif", data, tile=tile)
    # The 20 m grid starts 40 m west and 40 m north of the raster: its first two centres in each
    # direction are off the raster, the others fall at columns 10, 30, 50, 70 and rows 10, 30,
    # 50; the next ones (column 90, row 70) are off again.
    out, gx0, gy0 = landcover.sample(path, X0 - 40.0, Y0 + 40.0)
    assert (gx0, gy0) == (X0, Y0)
    expected = data[np.ix_([10, 30, 50], [10, 30, 50, 70])]
    assert np.array_equal(out, expected)


def test_cell_counts_counts_classes_per_study_cell():
    to_wgs = Transformer.from_crs("EPSG:25831", "EPSG:4326", always_xy=True)
    lon, lat = to_wgs.transform(X0 + STEP / 2, Y0 - STEP / 2)
    cell = h3.str_to_int(h3.latlng_to_cell(lat, lon, 7))
    values = np.array([[7, 7, 11], [17, 1, 0]], dtype=np.uint8)
    codes = {221: 7, 225: 11, 231: 17}
    out = landcover.cell_counts(values, X0, Y0, codes, np.array([cell], dtype="uint64"))
    row = out.row(0, named=True)
    assert out.height == 1 and row["cell"] == cell
    assert (row["n221"], row["n225"], row["n231"], row["n_any"]) == (2, 1, 1, 5)  # 0 = no data


def test_sample_skips_a_centre_on_the_right_edge(tmp_path):
    path = _write(tmp_path / "m.tif", np.ones((40, 40)))
    # Centres at x0, x0 + 20 and x0 + 40, and y0, y0 - 20 and y0 - 40: the last of each lies on
    # the raster's right or bottom edge, which belongs to no pixel of a 40 m raster.
    out, _, _ = landcover.sample(path, X0 - 10.0, Y0 + 10.0)
    assert out.shape == (2, 2)


def test_cell_counts_drops_cells_outside_the_study_area():
    values = np.array([[7]], dtype=np.uint8)
    codes = {221: 7, 225: 11, 231: 17}
    out = landcover.cell_counts(values, X0, Y0, codes, np.array([1], dtype="uint64"))
    assert out.height == 0
