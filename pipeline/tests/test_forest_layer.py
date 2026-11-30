"""The forest layer (ADR-0026): pixel encoding, PNG bytes, the sample lookup (the bundle copy is
in test_bundle.py)."""

import struct
import zlib

import h3
import numpy as np
from pyproj import Transformer

from rovellons import forest_layer
from rovellons.landcover import STEP


def _decode_png(data: bytes) -> np.ndarray:
    """RGBA array of a PNG written by ``png_rgba`` (one IDAT, filter 0 rows)."""
    assert data[:8] == b"\x89PNG\r\n\x1a\n"
    w, h = struct.unpack(">II", data[16:24])
    idat_len = struct.unpack(">I", data[33:37])[0]
    assert data[37:41] == b"IDAT"
    raw = np.frombuffer(zlib.decompress(data[41 : 41 + idat_len]), np.uint8).reshape(h, 1 + 4 * w)
    assert (raw[:, 0] == 0).all()
    return raw[:, 1:].reshape(h, w, 4)


def test_rgba_encodes_index_plus_one_in_red_and_green():
    values = np.array([[0, 1], [256, 3873]], dtype=np.uint16)
    out = forest_layer.rgba(values)
    assert out[0, 0].tolist() == [0, 0, 0, 0]
    assert out[0, 1].tolist() == [0, 1, 0, 255]
    assert out[1, 0].tolist() == [1, 0, 0, 255]
    assert out[1, 1].tolist() == [15, 33, 0, 255]  # 3873 = 15 * 256 + 33


def test_png_round_trips_and_is_deterministic():
    arr = forest_layer.rgba(np.arange(12, dtype=np.uint16).reshape(3, 4))
    data = forest_layer.png_rgba(arr)
    assert np.array_equal(_decode_png(data), arr)
    assert data == forest_layer.png_rgba(arr.copy())
    assert b"gAMA" not in data and b"iCCP" not in data and b"sRGB" not in data


def test_cells_sha256_depends_on_order():
    a = forest_layer.cells_sha256(["a", "b"])
    assert a == forest_layer.cells_sha256(["a", "b"]) and a != forest_layer.cells_sha256(["b", "a"])


def test_tile_values_takes_the_sample_point_and_the_cell():
    # A 20 m forest grid of 3 × 3 points around a point in central Catalonia; forest only in the
    # middle point.
    to_utm = Transformer.from_crs("EPSG:4326", "EPSG:25831", always_xy=True)
    to_merc = Transformer.from_crs("EPSG:4326", "EPSG:3857", always_xy=True)
    lon, lat = 1.8, 41.9
    ux, uy = to_utm.transform(lon, lat)
    gx0, gy0 = ux - 1.5 * STEP, uy + 1.5 * STEP
    forest = np.zeros((3, 3), bool)
    forest[1, 1] = True
    cell = h3.str_to_int(h3.latlng_to_cell(lat, lon, 7))
    mx, my = to_merc.transform(lon, lat)
    # Pixel centres at the point itself (forest), and 30 ground metres east (outside the middle
    # sample square, so not forest).
    k = 1 / np.cos(np.radians(lat))
    xs = np.array([mx, mx + 30 * k])
    ys = np.array([my])
    out = forest_layer.tile_values(xs, ys, forest, gx0, gy0, {cell: 41})
    assert out.tolist() == [[42, 0]]
    # Forest outside every forest cell gets 0.
    assert forest_layer.tile_values(xs, ys, forest, gx0, gy0, {}).tolist() == [[0, 0]]
