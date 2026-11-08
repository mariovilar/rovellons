"""Monthly forest NDVI per cell: forest mask, mosaic of parts, kept observations, months."""

import h3
import numpy as np
import pytest
import xarray as xr
from pyproj import Transformer
from shapely.geometry import Polygon

from rovellons import ndvi
from rovellons.ingest import ndvi as source

STEP = ndvi.STEP
LAT = 41.70 - STEP / 2 - STEP * np.arange(6)  # pixel centres, north to south as AppEEARS writes
LON = 1.80 + STEP / 2 + STEP * np.arange(6)


def _forest(cols=(0, 2)):
    """A 3035 polygon covering grid columns ``cols[0]``…``cols[1]``, all rows."""
    to = Transformer.from_crs("EPSG:4326", "EPSG:3035", always_xy=True)
    w, e = LON[cols[0]] - STEP / 2, LON[cols[1]] + STEP / 2
    s, n = LAT[-1] - STEP / 2, LAT[0] + STEP / 2
    return Polygon([to.transform(x, y) for x, y in ((w, s), (e, s), (e, n), (w, n))])


def _universe():
    lat2, lon2 = np.repeat(LAT, len(LON)), np.tile(LON, len(LAT))
    cells = [h3.str_to_int(h3.latlng_to_cell(a, o, 7)) for a, o in zip(lat2, lon2, strict=True)]
    return np.unique(cells).astype("uint64")


def _seconds(starts):
    """AppEEARS time coding: seconds since 2000-01-01, labelled with a julian calendar."""
    return (
        (np.array(starts, "M8[s]") - np.datetime64("2000-01-01", "s")) // np.timedelta64(1, "s")
    ).astype("int32")


def _write(path, starts, ndvi_values, rel_values, lat=LAT, lon=LON, layers=True):
    """A NetCDF file shaped like an AppEEARS area output (fill −3000 / −1, scale 0.0001)."""
    path.parent.mkdir(parents=True, exist_ok=True)
    dims = ("time", "lat", "lon")
    nd = np.where(np.isnan(ndvi_values), -3000, np.rint(np.asarray(ndvi_values) * 1e4))
    rel = np.where(np.isnan(rel_values), -1, rel_values)
    data = {"_250m_16_days_VI_Quality": (dims, np.zeros(nd.shape, "int32"))}
    if layers:
        data[source.NDVI] = (dims, nd.astype("int16"), {"scale_factor": 0.0001})
        data[source.RELIABILITY] = (dims, rel.astype("int32"))
    ds = xr.Dataset(
        data,
        coords={
            "time": ("time", _seconds(starts), ndvi.TIME_ATTRS),
            "lat": lat,
            "lon": lon,
        },
    )
    enc = {
        source.NDVI: {"_FillValue": np.int16(-3000)},
        source.RELIABILITY: {"_FillValue": np.int32(-1)},
    }
    ds.to_netcdf(path, engine="h5netcdf", encoding={k: v for k, v in enc.items() if layers})
    return path


def test_composite_month_uses_the_midpoint():
    years, months = ndvi.composite_month(np.array(["2001-01-25", "2001-12-19"], dtype="M8[D]"))
    assert years.tolist() == [2001, 2001] and months.tolist() == [2, 12]


def test_start_dates_count_plain_seconds_and_ignore_the_julian_label(tmp_path):
    f = _write(
        tmp_path / "a.nc",
        ["2004-12-18", "2005-01-01"],
        np.full((2, 6, 6), 0.5),
        np.zeros((2, 6, 6)),
    )
    with xr.open_dataset(f, engine="h5netcdf", decode_times=False) as ds:
        assert int(ds["time"][1]) == 157852800  # A2005001 in the 2005 AppEEARS output
        got = ndvi.start_dates(ds)
    assert got.astype("M8[D]").astype(str).tolist() == ["2004-12-18", "2005-01-01"]


def test_forest_pixels_keep_the_west_half_inside_the_study_cells():
    cell = h3.str_to_int(h3.latlng_to_cell(LAT[3], LON[1], 7))
    flat, cells = ndvi.forest_pixels(LAT, LON, [_forest()], np.array([cell], "uint64"))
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
    f = _write(tmp_path / "2001" / "a.nc", ["2001-01-01", "2001-01-25"], values, rel)
    out, skipped = ndvi.table([f], [_forest()], _universe())

    assert skipped == []
    jan = out.filter(month=1)
    feb = out.filter(month=2)
    assert int(jan["n_forest_px"].sum()) == 18  # 6 rows × 3 western columns
    # January: 18 forest pixels, minus one cloudy and one out of range
    assert int(jan["n_obs"].sum()) == 16
    weighted = (jan["ndvi_mean"] * jan["n_obs"]).sum() / jan["n_obs"].sum()
    assert weighted == pytest.approx((0.9 + 15 * 0.5) / 16)
    assert set(jan["n_composites"].to_list()) == {1}
    # February (midpoint of the 25 January composite): all snow, so no mean
    assert int(feb["n_obs"].sum()) == 0 and feb["ndvi_mean"].null_count() == feb.height


def _two_parts(tmp_path, year="2001", starts=("2001-03-06",), small_value=0.8):
    """Part 1 spans the grid with the 2×2 north-west corner masked; part 2 is that corner."""
    n = len(starts)
    big = np.full((n, 6, 6), 0.5)
    big_rel = np.zeros((n, 6, 6))
    big[:, :2, :2] = np.nan
    big_rel[:, :2, :2] = np.nan
    a = _write(tmp_path / year / "p1.nc", list(starts), big, big_rel)
    b = _write(
        tmp_path / year / "p2.nc",
        list(starts),
        np.full((n, 2, 2), small_value),
        np.zeros((n, 2, 2)),
        lat=LAT[:2],
        lon=LON[:2],
    )
    return a, b


def test_table_mosaics_parts_without_counting_pixels_twice(tmp_path):
    a, b = _two_parts(tmp_path)
    out, _ = ndvi.table([a, b], [_forest((0, 5))], _universe())
    assert int(out["n_forest_px"].sum()) == 36
    assert int(out["n_obs"].sum()) == 36
    mean = (out["ndvi_mean"] * out["n_obs"]).sum() / out["n_obs"].sum()
    assert mean == pytest.approx((32 * 0.5 + 4 * 0.8) / 36)


def test_table_counts_a_composite_repeated_in_two_years_once(tmp_path):
    files = [
        *_two_parts(tmp_path, "2004", ("2004-12-02", "2004-12-18")),
        *_two_parts(tmp_path, "2005", ("2004-12-18", "2005-01-01")),
    ]
    out, _ = ndvi.table(files, [_forest((0, 5))], _universe())
    dec = out.filter(year=2004, month=12)
    assert set(dec["n_composites"].to_list()) == {2}
    assert int(dec["n_obs"].sum()) == 72


def test_table_rejects_parts_with_overlapping_data(tmp_path):
    a, b = _two_parts(tmp_path)
    full = np.full((1, 6, 6), 0.5)
    _write(a, ["2001-03-06"], full, np.zeros((1, 6, 6)))
    with pytest.raises(ValueError, match="parts overlap"):
        ndvi.table([a, b], [_forest((0, 5))], _universe())


def test_table_rejects_a_grid_off_the_modis_lattice(tmp_path):
    a, b = _two_parts(tmp_path)
    _write(
        b,
        ["2001-03-06"],
        np.full((1, 2, 2), 0.8),
        np.zeros((1, 2, 2)),
        lat=LAT[:2] + STEP / 3,
        lon=LON[:2],
    )
    with pytest.raises(ValueError, match="not on the MOD13Q1 grid"):
        ndvi.table([a, b], [_forest((0, 5))], _universe())


def test_table_skips_and_reports_a_part_without_layers(tmp_path):
    a, b = _two_parts(tmp_path)
    _write(
        b,
        ["2001-03-06"],
        np.full((1, 2, 2), 0.8),
        np.zeros((1, 2, 2)),
        lat=LAT[:2],
        lon=LON[:2],
        layers=False,
    )
    out, skipped = ndvi.table([a, b], [_forest((0, 5))], _universe())
    assert skipped == [b]
    assert int(out["n_forest_px"].sum()) == 36  # the masked corner still holds forest pixels
    assert int(out["n_obs"].sum()) == 32
