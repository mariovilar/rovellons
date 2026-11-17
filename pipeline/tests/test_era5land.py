"""Daily Tmax/Tmin from hourly Earth Data Hub t2m (ADR-0013)."""

import netrc
import os
import stat
import tempfile
from datetime import date
from pathlib import Path

import numpy as np
import pandas as pd
import polars as pl
import pytest
import xarray as xr

from rovellons.ingest import era5land


def hourly(start, end, lats=(42.0, 41.5, 41.0), lons=(0.5, 1.0, 1.5, 2.0), dim="valid_time"):
    """Hourly t2m = 250 + hours since ``start`` (+ 0.25 per longitude column)."""
    t = pd.date_range(start, end, freq="h")
    values = (
        250.0
        + np.arange(len(t))[:, None, None]
        + 0.25 * np.arange(len(lons))[None, None, :]
        + np.zeros((len(t), len(lats), len(lons)))
    )
    return xr.DataArray(
        values.astype("float32"),
        dims=(dim, "latitude", "longitude"),
        coords={dim: t, "latitude": list(lats), "longitude": list(lons)},
        name="t2m",
    )


def test_daily_extremes_max_min_per_utc_day():
    t2m = hourly("2000-01-01T00", "2000-01-02T23", lats=(41.7,), lons=(1.8, 1.9))
    t2m[:, 0, 1] = 300.0 - np.arange(48)  # second point: hour h -> 300 - h
    out = era5land.daily_extremes(t2m)
    assert list(out.data_vars) == ["tmax", "tmin"]
    assert out.tmax.dims == ("valid_time", "latitude", "longitude")
    assert list(out.valid_time.values) == list(pd.to_datetime(["2000-01-01", "2000-01-02"]))
    # point 0: 250 + h, so day 1 is 250..273 and day 2 is 274..297
    assert out.tmax.values[:, 0, 0].tolist() == [273.0, 297.0]
    assert out.tmin.values[:, 0, 0].tolist() == [250.0, 274.0]
    # point 1: 300 - h, so day 1 is 277..300 and day 2 is 253..276
    assert out.tmax.values[:, 0, 1].tolist() == [300.0, 276.0]
    assert out.tmin.values[:, 0, 1].tolist() == [277.0, 253.0]


def test_daily_extremes_drops_partial_days():
    out = era5land.daily_extremes(hourly("2000-01-01T05", "2000-01-03T23"))
    assert list(out.valid_time.values) == list(pd.to_datetime(["2000-01-02", "2000-01-03"]))


def test_daily_extremes_drops_incomplete_last_day_and_keeps_time_name():
    out = era5land.daily_extremes(hourly("2000-01-01T00", "2000-01-02T22", dim="time"))
    assert out.tmax.dims[0] == "time"
    assert list(out.time.values) == list(pd.to_datetime(["2000-01-01"]))


def test_daily_extremes_keeps_sea_nan():
    t2m = hourly("2000-01-01T00", "2000-01-01T23", lats=(41.7,), lons=(1.8, 1.9))
    t2m[:, 0, 1] = np.nan
    out = era5land.daily_extremes(t2m)
    assert np.isnan(out.tmax.values[:, 0, 1]).all()
    assert np.isnan(out.tmin.values[:, 0, 1]).all()
    assert not np.isnan(out.tmax.values[:, 0, 0]).any()


def test_fetch_temperature_years_and_file(tmp_path, monkeypatch):
    monkeypatch.setattr(era5land, "START", date(1999, 12, 30))
    monkeypatch.setattr(era5land, "bbox", lambda: (41.0, 0.1, 42.0, 2.0))
    monkeypatch.setattr(era5land.paths, "raw", lambda name: tmp_path / name)
    (tmp_path / "era5land").mkdir()
    store = hourly("1999-12-01T00", "2000-02-10T23").to_dataset()
    monkeypatch.setattr(era5land, "_open_hourly", lambda: store)
    years = []
    real = era5land.daily_extremes

    def spy(t2m):
        years.append(sorted({int(y) for y in t2m["valid_time"].dt.year}))
        return real(t2m)

    monkeypatch.setattr(era5land, "daily_extremes", spy)

    out = era5land.fetch_temperature(end=date(2000, 1, 2))

    assert out == tmp_path / "era5land" / "edh_t2m_daily.nc"
    assert years == [[1999], [2000]]  # one year at a time
    assert not list(out.parent.glob("*.part"))
    with xr.open_dataset(out, engine="h5netcdf") as ds:
        assert set(ds.data_vars) == {"tmax", "tmin"}
        assert list(ds.valid_time.values) == list(
            pd.date_range("1999-12-30", "2000-01-02", freq="D")
        )
        assert ds.latitude.values.tolist() == [42.0, 41.5, 41.0]
        assert ds.longitude.values.tolist() == [0.5, 1.0, 1.5, 2.0]
        assert ds.attrs["source"] == era5land.EDH_HOURLY_URL
        assert ds.attrs["licence"] == "CC-BY-4.0"
        assert ds.attrs["method"].startswith("daily max/min of hourly t2m over UTC days")
        pd.Timestamp(ds.attrs["retrieved"])
        # 1999-12-30 starts 29 days after the store's first hour: hours 696..719
        assert ds.tmax.values[0, 0, 0] == pytest.approx(250 + 719)
        assert ds.tmin.values[0, 0, 0] == pytest.approx(250 + 696)


def test_fetch_temperature_default_end_is_last_complete_day(tmp_path, monkeypatch):
    monkeypatch.setattr(era5land, "START", date(2000, 1, 1))
    monkeypatch.setattr(era5land, "bbox", lambda: (41.0, 0.1, 42.0, 2.0))
    monkeypatch.setattr(era5land.paths, "raw", lambda name: tmp_path / name)
    (tmp_path / "era5land").mkdir()
    store = hourly("1999-12-31T00", "2000-01-03T05").to_dataset()  # last day is partial
    monkeypatch.setattr(era5land, "_open_hourly", lambda: store)
    out = era5land.fetch_temperature()
    with xr.open_dataset(out, engine="h5netcdf") as ds:
        assert list(ds.valid_time.values) == list(pd.date_range("2000-01-01", "2000-01-02"))


def _temperature_setup(tmp_path, monkeypatch, start, store):
    monkeypatch.setattr(era5land, "START", start)
    monkeypatch.setattr(era5land, "bbox", lambda: (41.0, 0.1, 42.0, 2.0))
    monkeypatch.setattr(era5land.paths, "raw", lambda name: tmp_path / name)
    (tmp_path / "era5land").mkdir()
    monkeypatch.setattr(era5land, "_open_hourly", lambda: store)


def test_fetch_temperature_is_compressed_and_cleans_parts(tmp_path, monkeypatch):
    _temperature_setup(
        tmp_path,
        monkeypatch,
        date(2000, 1, 1),
        hourly("2000-01-01T00", "2000-01-03T23").to_dataset(),
    )
    out = era5land.fetch_temperature(end=date(2000, 1, 3))
    assert not (out.parent / "edh_t2m_parts").exists()
    with xr.open_dataset(out, engine="h5netcdf") as ds:
        assert ds.tmax.encoding["zlib"] and ds.tmax.encoding["shuffle"]
        assert ds.tmax.dtype == np.float32


def test_fetch_temperature_resumes_from_saved_years(tmp_path, monkeypatch):
    store = hourly("1999-12-01T00", "2000-01-03T23").to_dataset()
    _temperature_setup(tmp_path, monkeypatch, date(1999, 12, 30), store)
    # A previous run with the same period saved 1999, with a marker value, then died.
    parts = tmp_path / "era5land" / "edh_t2m_parts" / "1999-12-30_2000-01-02"
    parts.mkdir(parents=True)
    saved = era5land.daily_extremes(store.t2m.sel(valid_time=slice("1999-12-30", "1999-12-31")))
    saved["tmax"][:] = -1.0
    saved.to_netcdf(parts / "1999.nc", engine="h5netcdf")
    years = []
    real = era5land.daily_extremes

    def spy(t2m):
        years.append(sorted({int(y) for y in t2m["valid_time"].dt.year}))
        return real(t2m)

    monkeypatch.setattr(era5land, "daily_extremes", spy)
    out = era5land.fetch_temperature(end=date(2000, 1, 2))
    assert years == [[2000]]  # 1999 was not downloaded again
    with xr.open_dataset(out, engine="h5netcdf") as ds:
        assert (ds.tmax.sel(valid_time="1999-12-31").values == -1.0).all()
        assert (ds.tmax.sel(valid_time="2000-01-01").values > 0).all()


class Flaky:
    """A lazy array whose ``compute`` raises the given errors, then returns ``"data"``."""

    def __init__(self, *errors):
        self.errors = list(errors)
        self.calls = 0

    def compute(self):
        self.calls += 1
        if self.errors:
            raise self.errors.pop(0)
        return "data"


def test_load_retries_after_timeouts(monkeypatch):
    waits = []
    monkeypatch.setattr(era5land, "sleep", waits.append)
    lazy = Flaky(TimeoutError(), era5land.aiohttp.ServerDisconnectedError())
    assert era5land._load_with_retries(lazy) == "data"
    assert waits == [30, 60]


def test_load_gives_up_after_the_last_retry(monkeypatch):
    waits = []
    monkeypatch.setattr(era5land, "sleep", waits.append)
    lazy = Flaky(*[TimeoutError()] * 4)
    with pytest.raises(TimeoutError):
        era5land._load_with_retries(lazy)
    assert waits == [30, 60, 120] and lazy.calls == 4


def test_load_does_not_retry_missing_data(monkeypatch):
    monkeypatch.setattr(era5land, "sleep", lambda s: pytest.fail("retried"))
    with pytest.raises(FileNotFoundError):
        era5land._load_with_retries(Flaky(FileNotFoundError()))


def _dry_hourly(start, end):
    t = hourly(start, end, lats=(41.7,), lons=(1.8,))
    ds = xr.Dataset({"t2m": t})
    n = t.sizes["valid_time"]
    ds["t2m"] = t * 0 + 293.15  # 20 °C
    ds["d2m"] = t * 0 + 283.15  # 10 °C
    ds["u10"] = t * 0 + 3.0
    ds["v10"] = t * 0 + 4.0
    ds["u10"][n // 2, 0, 0] = -6.0  # one hour of 10 m/s from the other side
    ds["v10"][n // 2, 0, 0] = -8.0
    return ds


def test_daily_dryness_uses_hourly_speed_and_vpd():
    ds = _dry_hourly("2000-01-01T00", "2000-01-01T23")
    out = era5land.daily_dryness(ds)
    assert list(out.data_vars) == ["vpd_max", "ws_mean", "ws_max"]
    vpd = 0.6108 * (np.exp(17.27 * 20 / 257.3) - np.exp(17.27 * 10 / 247.3))
    assert float(out.vpd_max[0, 0, 0]) == pytest.approx(vpd, rel=1e-5)  # ≈ 1.11 kPa
    # speeds: 23 hours at 5 m/s and one at 10 m/s; averaging the components would give 4.375
    assert float(out.ws_mean[0, 0, 0]) == pytest.approx((23 * 5 + 10) / 24, rel=1e-6)
    assert float(out.ws_max[0, 0, 0]) == pytest.approx(10.0)


def test_daily_dryness_drops_partial_days():
    out = era5land.daily_dryness(_dry_hourly("2000-01-01T05", "2000-01-02T23"))
    assert list(out.valid_time.values) == list(pd.to_datetime(["2000-01-02"]))


def test_daily_soil_means_full_days_only():
    t = hourly("2000-06-01T05", "2000-06-02T23", lats=(41.7,), lons=(1.8,))
    ds = xr.Dataset({"stl1": t, "swvl1": t * 0 + 0.2})
    out = era5land.daily_soil(ds)
    assert list(out.valid_time.values) == list(pd.to_datetime(["2000-06-02"]))
    # hours 19..42 since the start: mean 250 + 30.5
    assert float(out.stl1[0, 0, 0]) == pytest.approx(280.5)
    assert float(out.swvl1[0, 0, 0]) == pytest.approx(0.2)


# --- live tail, catch-up and credentials (Task 3) ---


def _edh_grid(root):
    with xr.open_dataset(root / "raw" / "era5land" / "edh_t2m_daily.nc", engine="h5netcdf") as ds:
        return ds.latitude.values.copy(), ds.longitude.values.copy()


def _write_tail(root, first, last, dk=0.0, dtp=0.0, mutate=None):
    """A ``cds_tail.nc`` on the EDH grid: EDH values on shared days, else those of the last day."""
    raw = root / "raw" / "era5land"
    with (
        xr.open_dataset(raw / "edh_t2m_daily.nc", engine="h5netcdf") as t,
        xr.open_dataset(raw / "edh_tp_daily.nc", engine="h5netcdf") as p,
    ):
        days = pd.date_range(first, last, freq="D")
        source = pd.DatetimeIndex(t.valid_time.values)
        idx = [min(source.searchsorted(d), len(source) - 1) for d in days]
        ds = xr.Dataset(
            {
                "tmax": (t.tmax.dims, t.tmax.values[idx] + dk),
                "tmin": (t.tmin.dims, t.tmin.values[idx] + dk),
                "tp": (p.tp.dims, p.tp.values[idx] + dtp),
            },
            coords={
                "valid_time": days,
                "latitude": t.latitude.values,
                "longitude": t.longitude.values,
            },
        ).astype("float32")
    if mutate:
        mutate(ds)
    ds.to_netcdf(raw / "cds_tail.nc", engine="h5netcdf")
    return ds


def test_load_daily_without_tail_has_no_tail_entry(data_root):
    daily, prov = era5land.load_daily()
    assert "tail" not in prov
    assert prov["last_day"] == "1997-03-31"


def test_load_daily_appends_tail_after_edh_end(data_root):
    base, base_prov = era5land.load_daily()
    _write_tail(data_root, "1997-03-25", "1997-04-05", dk=0.2)
    daily, prov = era5land.load_daily()
    assert prov["last_day"] == "1997-04-05"
    assert prov["tail"] == {
        "source": "CDS reanalysis-era5-land",
        "first": "1997-04-01",
        "last": "1997-04-05",
    }
    assert prov["points"] == base_prov["points"]
    assert daily["date"].n_unique() == base["date"].n_unique() + 5
    # days up to edh_end() come from EDH untouched, even where the tail overlaps them
    assert daily.filter(pl.col("date") <= date(1997, 3, 31)).equals(base)
    new = daily.filter(pl.col("date") > date(1997, 3, 31))
    assert new["date"].min() == date(1997, 4, 1)
    # the tail was built from the EDH values of 03-31 plus 0.2 K, converted to degrees C
    ref = base.filter(pl.col("date") == date(1997, 3, 31)).sort("point_id")
    got = new.filter(pl.col("date") == date(1997, 4, 1)).sort("point_id")
    assert got["tmax_c"].to_list() == pytest.approx((ref["tmax_c"] + 0.2).to_list(), abs=1e-4)
    assert got["p_mm"].to_list() == pytest.approx(ref["p_mm"].to_list(), abs=1e-4)


def test_load_daily_tail_ending_inside_edh_adds_nothing(data_root):
    base, _ = era5land.load_daily()
    _write_tail(data_root, "1997-03-20", "1997-03-31")
    daily, prov = era5land.load_daily()
    assert daily.equals(base) and "tail" not in prov


def test_load_daily_fails_when_a_land_point_lacks_tail_values(data_root):
    def hole(ds):
        ds["tmax"][3, 1, 1] = np.nan  # 1997-04-03 at one land point

    _write_tail(data_root, "1997-03-31", "1997-04-05", mutate=hole)
    with pytest.raises(ValueError, match=r"1 grid point.*1997-04-03"):
        era5land.load_daily()


def test_load_daily_ignores_sea_points_without_tail_values(data_root):
    _write_tail(data_root, "1997-03-31", "1997-04-02")  # the sea point is NaN in the EDH files
    _, prov = era5land.load_daily()
    assert prov["tail"]["last"] == "1997-04-02"


def test_load_daily_fails_on_a_tail_on_another_grid(data_root):
    def shift(ds):
        ds.coords["longitude"] = ds.longitude + 0.1

    _write_tail(data_root, "1997-03-31", "1997-04-02", mutate=shift)
    with pytest.raises(ValueError, match="grid"):
        era5land.load_daily()


def test_load_daily_fails_on_a_gap_between_edh_and_tail(data_root):
    _write_tail(data_root, "1997-04-03", "1997-04-05")
    with pytest.raises(ValueError, match="1997-04-01"):
        era5land.load_daily()


# --- a window of days (plan 4, Task 1b: the forecast reads only the days it needs) ---


def _between(df: pl.DataFrame, first: date, last: date) -> pl.DataFrame:
    return df.filter(pl.col("date").is_between(first, last))


def test_load_daily_window_equals_the_whole_table_on_its_days(data_root):
    whole, _ = era5land.load_daily()
    first, last = date(1997, 1, 10), date(1997, 2, 20)
    part, prov = era5land.load_daily(first, last)
    assert part.height and part.equals(_between(whole, first, last))
    assert prov["first_day"] == "1997-01-10" and prov["last_day"] == "1997-02-20"
    assert prov["points"] == whole["point_id"].n_unique()


def test_load_daily_window_keeps_the_points_complete_over_the_whole_period(data_root):
    raw = data_root / "raw" / "era5land"
    with xr.open_dataset(raw / "edh_t2m_daily.nc", engine="h5netcdf") as ds:
        t = ds.load()
    t["tmin"][5, 1, 1] = np.nan  # 1996-08-06 at one land point, long before the window
    t.to_netcdf(raw / "edh_t2m_daily.nc", engine="h5netcdf")
    whole, _ = era5land.load_daily()
    first, last = date(1997, 2, 1), date(1997, 2, 28)
    part, _ = era5land.load_daily(first, last)
    assert part.equals(_between(whole, first, last))
    assert part["point_id"].n_unique() == whole["point_id"].n_unique()


def _edit_edh(root, name: str, edit) -> None:
    path = root / "raw" / "era5land" / name
    with xr.open_dataset(path, engine="h5netcdf") as ds:
        loaded = ds.load()
    edit(loaded).to_netcdf(path, engine="h5netcdf")


def test_load_daily_window_uses_only_the_days_both_files_share(data_root):
    """A day in one Earth Data Hub file only is dropped by the whole table's join, so a hole on
    that day does not make a point incomplete; nor does an extra day at the end."""
    dropped = np.datetime64("1997-01-15")

    def without_a_day(ds):
        return ds.sel(valid_time=ds.valid_time.values != dropped)

    def hole_and_extra_day(ds):
        ds["tmax"].loc[{"valid_time": dropped}] = np.nan  # every point, on the unshared day
        extra = ds.isel(valid_time=[-1]).assign_coords(valid_time=[np.datetime64("1997-04-01")])
        return xr.concat([ds, extra], dim="valid_time")

    n_points = era5land.load_daily()[0]["point_id"].n_unique()
    _edit_edh(data_root, "edh_tp_daily.nc", without_a_day)
    _edit_edh(data_root, "edh_t2m_daily.nc", hole_and_extra_day)
    whole, _ = era5land.load_daily()
    assert whole["point_id"].n_unique() == n_points
    assert whole["date"].max() == date(1997, 3, 31) and date(1997, 1, 15) not in whole["date"]
    for first, last in ((date(1997, 1, 1), date(1997, 1, 31)), (date(1997, 3, 1), None)):
        part, _ = era5land.load_daily(first, last)
        assert part.equals(_between(whole, first, last or date(2100, 1, 1))), (first, last)


def test_load_daily_window_without_shared_days_is_empty_as_the_whole_table(data_root):
    """Files without a common day give an empty whole table (its inner join keeps nothing); the
    window gives the same empty table instead of failing."""

    def later(ds):
        return ds.assign_coords(valid_time=ds.valid_time.values + np.timedelta64(400, "D"))

    _edit_edh(data_root, "edh_t2m_daily.nc", later)
    whole, _ = era5land.load_daily()
    part, _ = era5land.load_daily(date(1997, 1, 1), date(1997, 1, 31))
    assert whole.height == 0 and part.equals(whole)


def test_load_daily_window_takes_tail_days_and_still_checks_the_tail(data_root):
    _write_tail(data_root, "1997-03-25", "1997-04-05", dk=0.2)
    whole, _ = era5land.load_daily()
    first, last = date(1997, 3, 20), date(1997, 4, 3)
    part, prov = era5land.load_daily(first, last)
    assert part.equals(_between(whole, first, last))
    assert prov["tail"]["last"] == "1997-04-05"

    def hole(ds):
        ds["tmax"][3, 1, 1] = np.nan  # 1997-04-03 at one land point

    _write_tail(data_root, "1997-03-31", "1997-04-05", mutate=hole)
    with pytest.raises(ValueError, match=r"1 grid point.*1997-04-03"):
        era5land.load_daily(date(1997, 1, 1), date(1997, 1, 31))


def test_tail_overlap_flags_large_difference(data_root):
    _write_tail(data_root, "1997-03-25", "1997-04-05", dk=0.3, dtp=0.001)
    out = era5land.tail_overlap()
    assert out["ok"] is False and out["days"] == 7
    assert out["max_abs_tmax_k"] == pytest.approx(0.3, abs=1e-4)
    assert out["max_abs_tmin_k"] == pytest.approx(0.3, abs=1e-4)
    assert out["max_abs_tp_mm"] == pytest.approx(1.0, abs=1e-4)
    _write_tail(data_root, "1997-03-25", "1997-04-05", dk=0.2)
    assert era5land.tail_overlap()["ok"] is True
    assert era5land.tail_overlap(max_abs_k=0.1)["ok"] is False
    assert era5land.TEMP_OVERLAP_MAX_K == 0.25


def test_tail_overlap_precipitation_does_not_decide_ok(data_root):
    _write_tail(data_root, "1997-03-25", "1997-04-05", dtp=0.05)
    assert era5land.tail_overlap()["ok"] is True


def test_tail_overlap_without_shared_days_is_not_ok(data_root):
    _write_tail(data_root, "1997-04-01", "1997-04-05")
    out = era5land.tail_overlap()
    assert out["days"] == 0 and out["ok"] is False


def test_edh_end_is_the_last_day_of_the_local_files(data_root):
    assert era5land.edh_end() == date(1997, 3, 31)


def _remote(monkeypatch, tp_last, hourly_last, root=None):
    lats, lons = (tuple(v) for v in _edh_grid(root)) if root else ((41.7,), (1.8,))
    tp_t = pd.date_range("1997-03-01", tp_last, freq="D")
    shape = (len(tp_t), len(lats), len(lons))
    tp = xr.Dataset(
        {"tp": (("valid_time", "latitude", "longitude"), np.full(shape, 0.5, "float32"))},
        coords={"valid_time": tp_t, "latitude": list(lats), "longitude": list(lons)},
    )
    t2m = hourly("1997-03-01T00", hourly_last, lats=lats, lons=lons).to_dataset()
    monkeypatch.setattr(
        era5land, "_open", lambda url: tp if url == era5land.EDH_URL else pytest.fail(url)
    )
    monkeypatch.setattr(era5land, "_open_hourly", lambda: t2m)
    return tp, t2m


def test_edh_remote_end_is_the_earlier_of_the_two_stores(monkeypatch):
    _remote(monkeypatch, "1997-04-10", "1997-04-08T23")
    assert era5land.edh_remote_end() == date(1997, 4, 8)
    _remote(monkeypatch, "1997-04-06", "1997-04-08T23")
    assert era5land.edh_remote_end() == date(1997, 4, 6)


def test_edh_remote_end_needs_all_24_hours(monkeypatch):
    _remote(monkeypatch, "1997-04-10", "1997-04-08T22")  # 04-08 has 23 hours
    assert era5land.edh_remote_end() == date(1997, 4, 7)


def test_refresh_edh_keeps_earlier_days_and_replaces_later_ones(data_root, monkeypatch):
    monkeypatch.setattr(era5land, "bbox", lambda: (41.5, 1.6, 41.9, 2.0))
    raw = data_root / "raw" / "era5land"
    with xr.open_dataset(raw / "edh_tp_daily.nc", engine="h5netcdf") as p:
        tp_before = p.load()
    with xr.open_dataset(raw / "edh_t2m_daily.nc", engine="h5netcdf") as t:
        t_before = t.load()
    # the remote stores end on 04-04 (rain) and 04-06 05 UTC (hourly, partial last day)
    _remote(monkeypatch, "1997-04-04", "1997-04-06T05", root=data_root)

    end = era5land.refresh_edh(date(1997, 3, 20))

    assert end == date(1997, 4, 4)
    assert era5land.edh_end() == date(1997, 4, 4)
    assert not list(raw.glob("*.part"))
    with (
        xr.open_dataset(raw / "edh_tp_daily.nc", engine="h5netcdf") as p,
        xr.open_dataset(raw / "edh_t2m_daily.nc", engine="h5netcdf") as t,
    ):
        for after, before in ((p, tp_before), (t, t_before)):
            assert after.valid_time.values[-1] == np.datetime64("1997-04-04")
            assert after.sizes["valid_time"] == before.sizes["valid_time"] + 4
            xr.testing.assert_equal(
                after.sel(valid_time=slice(None, "1997-03-19")),
                before.sel(valid_time=slice(None, "1997-03-19")),
            )
            assert (after.latitude.values == before.latitude.values).all()
        assert float(p.tp.sel(valid_time="1997-03-25").isel(latitude=1, longitude=1)) == 0.5
        assert float(p.tp.sel(valid_time="1997-03-19").isel(latitude=1, longitude=1)) != 0.5
        # hourly t2m = 250 + hours since 03-01 (+ 0.25 per longitude column); 04-04 is hours
        # 816..839 and point (lat 1, lon 1) adds 0.25
        point = {"latitude": 1, "longitude": 1}
        assert float(t.tmax.sel(valid_time="1997-04-04").isel(point)) == pytest.approx(250.25 + 839)
        assert float(t.tmin.sel(valid_time="1997-03-20").isel(point)) == pytest.approx(250.25 + 456)


def test_refresh_edh_refuses_a_gap(data_root, monkeypatch):
    monkeypatch.setattr(era5land, "bbox", lambda: (41.5, 1.6, 41.9, 2.0))
    _remote(monkeypatch, "1997-04-04", "1997-04-06T23", root=data_root)
    with pytest.raises(ValueError, match="1997-04-02"):
        era5land.refresh_edh(date(1997, 4, 2))  # the local files end on 03-31


def test_refresh_edh_refuses_another_grid(data_root, monkeypatch):
    monkeypatch.setattr(era5land, "bbox", lambda: (41.5, 1.6, 41.9, 2.0))
    lats, lons = _edh_grid(data_root)
    _remote(monkeypatch, "1997-04-04", "1997-04-06T23", root=data_root)
    store = hourly("1997-03-01T00", "1997-04-06T23", lats=tuple(lats), lons=tuple(lons + 0.01))
    monkeypatch.setattr(era5land, "_open_hourly", lambda: store.to_dataset())
    with pytest.raises(ValueError, match="grid"):
        era5land.refresh_edh(date(1997, 3, 20))


NETRC_HOST = "api.earthdatahub.destine.eu"


def test_edh_key_from_env_writes_temp_netrc(tmp_path, monkeypatch):
    monkeypatch.setenv("HOME", str(tmp_path))  # no ~/.netrc
    monkeypatch.delenv("NETRC", raising=False)
    monkeypatch.setenv("EDH_API_KEY", "fake-key-for-test")
    with era5land.edh_credentials():
        path = Path(os.environ["NETRC"])
        assert path.exists() and stat.S_IMODE(path.stat().st_mode) == 0o600
        _, _, password = netrc.netrc(str(path)).authenticators(NETRC_HOST)
        assert password == "fake-key-for-test"
    assert not path.exists()
    assert "NETRC" not in os.environ


def test_edh_temp_netrc_is_removed_after_an_error(tmp_path, monkeypatch):
    monkeypatch.setenv("HOME", str(tmp_path))
    monkeypatch.delenv("NETRC", raising=False)
    monkeypatch.setenv("EDH_API_KEY", "fake-key-for-test")
    with pytest.raises(RuntimeError), era5land.edh_credentials():
        path = Path(os.environ["NETRC"])
        raise RuntimeError("boom")
    assert not path.exists() and "NETRC" not in os.environ


def test_edh_home_netrc_wins_over_the_env_key(tmp_path, monkeypatch):
    (tmp_path / ".netrc").write_text(f"machine {NETRC_HOST} login edh password x\n")
    monkeypatch.setenv("HOME", str(tmp_path))
    monkeypatch.delenv("NETRC", raising=False)
    monkeypatch.setenv("EDH_API_KEY", "fake-key-for-test")
    with era5land.edh_credentials():
        assert "NETRC" not in os.environ


def test_edh_credentials_do_nothing_without_a_key(tmp_path, monkeypatch):
    monkeypatch.setenv("HOME", str(tmp_path))
    monkeypatch.delenv("NETRC", raising=False)
    monkeypatch.delenv("EDH_API_KEY", raising=False)
    with era5land.edh_credentials():
        assert "NETRC" not in os.environ


def test_edh_credentials_nest(tmp_path, monkeypatch):
    monkeypatch.setenv("HOME", str(tmp_path))
    monkeypatch.delenv("NETRC", raising=False)
    monkeypatch.setenv("EDH_API_KEY", "fake-key-for-test")
    with era5land.edh_credentials():
        outer = os.environ["NETRC"]
        with era5land.edh_credentials():
            assert os.environ["NETRC"] == outer
        assert Path(outer).exists()  # the inner exit leaves it for the outer
    assert not Path(outer).exists()


def test_open_runs_under_the_credentials(tmp_path, monkeypatch):
    monkeypatch.setenv("HOME", str(tmp_path))
    monkeypatch.delenv("NETRC", raising=False)
    monkeypatch.setenv("EDH_API_KEY", "fake-key-for-test")
    seen = []
    monkeypatch.setattr(
        era5land.xr, "open_dataset", lambda *a, **k: seen.append(os.environ.get("NETRC")) or "ds"
    )
    assert era5land._open("https://example.invalid/x.zarr") == "ds"
    assert seen[0] is not None


def test_refresh_edh_failure_before_the_swap_leaves_both_files(data_root, monkeypatch):
    monkeypatch.setattr(era5land, "bbox", lambda: (41.5, 1.6, 41.9, 2.0))
    raw = data_root / "raw" / "era5land"
    before = {f: (raw / f).read_bytes() for f in ("edh_tp_daily.nc", "edh_t2m_daily.nc")}
    _remote(monkeypatch, "1997-04-04", "1997-04-06T23", root=data_root)
    real = era5land._write_part
    calls = []

    def flaky(ds, out):
        calls.append(out.name)
        if len(calls) == 2:
            raise OSError("disk full")
        return real(ds, out)

    monkeypatch.setattr(era5land, "_write_part", flaky)
    with pytest.raises(OSError, match="disk full"):
        era5land.refresh_edh(date(1997, 3, 20))
    assert {f: (raw / f).read_bytes() for f in before} == before  # still on the same day
    assert not list(raw.glob("*.part"))


def test_refresh_edh_refuses_a_local_file_longer_than_the_remote_end(data_root, monkeypatch):
    monkeypatch.setattr(era5land, "bbox", lambda: (41.5, 1.6, 41.9, 2.0))
    raw = data_root / "raw" / "era5land"
    with xr.open_dataset(raw / "edh_tp_daily.nc", engine="h5netcdf") as p:
        tp = p.load()
    longer = xr.concat(
        [
            tp,
            tp.isel(valid_time=[-1, -1]).assign_coords(
                valid_time=pd.to_datetime(["1997-04-01", "1997-04-02"])
            ),
        ],
        dim="valid_time",
    )
    longer.to_netcdf(raw / "edh_tp_daily.nc", engine="h5netcdf")  # tp ends 04-02, t2m 03-31
    before = (raw / "edh_tp_daily.nc").read_bytes()
    _remote(monkeypatch, "1997-04-04", "1997-04-01T23", root=data_root)  # remote end 04-01
    assert era5land.edh_end() == date(1997, 3, 31)
    with pytest.raises(ValueError, match="after"):
        era5land.refresh_edh(date(1997, 3, 20))
    assert (raw / "edh_tp_daily.nc").read_bytes() == before


def test_edh_key_is_stripped(tmp_path, monkeypatch):
    monkeypatch.setenv("HOME", str(tmp_path))
    monkeypatch.delenv("NETRC", raising=False)
    monkeypatch.setenv("EDH_API_KEY", "  fake-key-for-test\n")
    with era5land.edh_credentials():
        text = Path(os.environ["NETRC"]).read_text()
        assert text == f"machine {NETRC_HOST} login edh password fake-key-for-test\n"


@pytest.mark.parametrize(
    "key", ["zqxkeyone zqxkeytwo", "zqxkeyone\nmachine zqxevil login x", "zqxkeyone\tzqxkeytwo"]
)
def test_edh_key_with_whitespace_is_refused_without_echoing_it(tmp_path, monkeypatch, key):
    monkeypatch.setenv("HOME", str(tmp_path))
    monkeypatch.delenv("NETRC", raising=False)
    monkeypatch.setenv("EDH_API_KEY", key)
    with pytest.raises(ValueError) as err, era5land.edh_credentials():
        pass
    message = str(err.value) + repr(err.value.__cause__) + repr(err.value.__context__)
    assert "EDH_API_KEY" in message
    for part in key.split():
        assert part not in message.replace("EDH_API_KEY", "")
    assert "NETRC" not in os.environ and not list(Path(tempfile.gettempdir()).glob("edh-netrc-*"))
