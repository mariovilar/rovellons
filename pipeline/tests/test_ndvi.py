"""Monthly forest NDVI per cell: forest mask, kept observations and month assignment."""

import h3
import numpy as np
import pandas as pd
import pytest
import xarray as xr
from pyproj import Transformer
from shapely.geometry import Polygon

from rovellons import ndvi
from rovellons.ingest import ndvi as source

STEP = 0.0020833333
LAT = 41.70 - STEP * np.arange(6)  # north to south, as AppEEARS writes it
LON = 1.80 + STEP * np.arange(6)


def _forest_west_half():
    """A 3035 polygon covering the three western columns of the grid."""
    to = Transformer.from_crs("EPSG:4326", "EPSG:3035", always_xy=True)
    w, e = LON[0] - STEP / 2, LON[2] + STEP / 2
    s, n = LAT[-1] - STEP / 2, LAT[0] + STEP / 2
    return Polygon([to.transform(x, y) for x, y in ((w, s), (e, s), (e, n), (w, n))])


def _universe():
    lat2, lon2 = np.repeat(LAT, len(LON)), np.tile(LON, len(LAT))
    cells = [h3.str_to_int(h3.latlng_to_cell(a, o, 7)) for a, o in zip(lat2, lon2, strict=True)]
    return np.unique(cells).astype("uint64")


def _write(path, starts, ndvi_values, rel_values):
    dims = ("time", "lat", "lon")
    ds = xr.Dataset(
        {
            source.NDVI: (dims, np.asarray(ndvi_values, dtype="float32")),
            source.RELIABILITY: (dims, np.asarray(rel_values, dtype="float32")),
        },
        coords={"time": pd.to_datetime(starts), "lat": LAT, "lon": LON},
    )
    ds.to_netcdf(path, engine="h5netcdf")
    return path


def test_composite_month_uses_the_midpoint():
    years, months = ndvi.composite_month(np.array(["2001-01-25", "2001-12-19"], dtype="M8[D]"))
    assert years.tolist() == [2001, 2001] and months.tolist() == [2, 12]


def test_forest_pixels_keep_the_west_half_inside_the_study_cells():
    cell = h3.str_to_int(h3.latlng_to_cell(LAT[3], LON[1], 7))
    flat, cells = ndvi.forest_pixels(LAT, LON, [_forest_west_half()], np.array([cell], "uint64"))
    cols = flat % len(LON)
    assert set(cols.tolist()) <= {0, 1, 2} and len(flat) > 0
    assert set(cells.tolist()) == {cell}


def test_table_means_kept_observations_by_month(tmp_path):
    shape = (2, len(LAT), len(LON))
    values = np.full(shape, 0.5)
    values[1] = 0.7
    values[0, 0, 0] = 0.9  # good, kept
    values[0, 1, 0] = -0.5  # below the valid range: dropped
    rel = np.zeros(shape)
    rel[0, 0, 1] = 3  # cloudy: dropped
    rel[0, 0, 2] = 1  # marginal: kept
    rel[1, :, :] = 2  # snow everywhere in the second composite
    values[0, :, 3:] = 0.1  # east half is not forest and must not count
    f = _write(tmp_path / "a.nc", ["2001-01-01", "2001-01-25"], values, rel)
    out = ndvi.table([f], [_forest_west_half()], _universe())

    jan = out.filter(month=1)
    feb = out.filter(month=2)
    n_forest = int(out.filter(month=1)["n_forest_px"].sum())
    assert n_forest == 18  # 6 rows × 3 western columns
    # January: 18 forest pixels, minus one cloudy and one out of range
    assert int(jan["n_obs"].sum()) == 16
    weighted = (jan["ndvi_mean"] * jan["n_obs"]).sum() / jan["n_obs"].sum()
    assert weighted == pytest.approx((0.9 + 15 * 0.5) / 16)
    assert set(jan["n_composites"].to_list()) == {1}
    # February (midpoint of the 25 January composite): all snow, so no mean
    assert int(feb["n_obs"].sum()) == 0 and feb["ndvi_mean"].null_count() == feb.height


def test_table_rejects_files_on_different_grids(tmp_path):
    shape = (1, len(LAT), len(LON))
    a = _write(tmp_path / "a.nc", ["2001-01-01"], np.full(shape, 0.5), np.zeros(shape))
    b = tmp_path / "b.nc"
    xr.open_dataset(a, engine="h5netcdf").assign_coords(lat=LAT + STEP).to_netcdf(
        b, engine="h5netcdf"
    )
    with pytest.raises(ValueError, match="grid differs"):
        ndvi.table([a, b], [_forest_west_half()], _universe())
