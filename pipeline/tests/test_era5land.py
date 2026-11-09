"""Daily Tmax/Tmin from hourly Earth Data Hub t2m (ADR-0013)."""

from datetime import date

import numpy as np
import pandas as pd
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
