"""ICGC terrain model: ASCII grid parsing and tile mosaic orientation."""

import numpy as np
import xarray as xr

from rovellons.ingest import dem


def test_parse_ascii_grid_reads_header_and_nodata():
    text = (
        "NCOLS 3\nNROWS 2\nXLLCORNER 0\nYLLCORNER 0\nCELLSIZE 90\nNODATA_VALUE -9999\n"
        "1 2 3\n4 -9999 6\n"
    )
    header, data = dem.parse_ascii_grid(text)
    assert header["ncols"] == 3 and header["cellsize"] == 90
    assert data.shape == (2, 3) and np.isnan(data[1, 1]) and data[0, 2] == 3


def test_mosaic_puts_northern_tiles_on_top(tmp_path, monkeypatch):
    monkeypatch.setattr(dem.paths, "raw", lambda name: tmp_path / name)
    (tmp_path / "dem").mkdir()
    monkeypatch.setattr(dem, "TILE", 2)
    monkeypatch.setattr(dem, "X0", 0.0)
    monkeypatch.setattr(dem, "X1", 270.0)  # 3 cells: a full tile and a 1-cell edge tile
    monkeypatch.setattr(dem, "Y0", 0.0)
    monkeypatch.setattr(dem, "Y1", 270.0)  # 3 cells, the same in y
    seen = []

    def fake_tile(x0, y0, nx, ny, session):
        seen.append((x0, y0, nx, ny))
        return np.full((ny, nx), 1000.0 * (y0 > 0) + x0, dtype="float32")

    monkeypatch.setattr(dem, "_tile", fake_tile)
    out = dem.fetch()
    with xr.open_dataset(out, engine="h5netcdf") as ds:
        assert ds.elevation.shape == (3, 3)
        # the top row comes from the northern (y0 > 0) tile row
        assert ds.elevation.values.tolist() == [
            [1000.0, 1000.0, 1180.0],
            [0.0, 0.0, 180.0],
            [0.0, 0.0, 180.0],
        ]
        assert ds.x.values.tolist() == [45.0, 135.0, 225.0]
        assert ds.y.values.tolist() == [225.0, 135.0, 45.0]  # north to south
        assert ds.attrs["licence"].startswith("CC BY 4.0")
    assert seen == [(0.0, 0.0, 2, 2), (180.0, 0.0, 1, 2), (0.0, 180.0, 2, 1), (180.0, 180.0, 1, 1)]


def test_tile_masks_the_sea_code():
    text = (
        "NCOLS 2\nNROWS 1\nXLLCORNER 0\nYLLCORNER 0\nCELLSIZE 90\nNODATA_VALUE -9999\n-8888 12.5\n"
    )

    class Response:
        def __init__(self, text):
            self.text = text

        def raise_for_status(self):
            pass

    class Session:
        def get(self, url, params, timeout):
            assert params["COVERAGE"] == "icc:met" and params["WIDTH"] == 2
            return Response(text)

    data = dem._tile(0.0, 0.0, 2, 1, Session())
    assert np.isnan(data[0, 0]) and data[0, 1] == 12.5
