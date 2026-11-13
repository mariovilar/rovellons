"""The CDS live tail of ERA5-Land: request shape, day definitions, merge and step-back."""

from datetime import date, datetime

import numpy as np
import pandas as pd
import pytest
import xarray as xr

from rovellons.ingest import cds, era5land

BBOX = (41.5, 0.1, 41.7, 0.3)  # south, west, north, east: 3 x 3 points
T0 = datetime(2026, 1, 1)


def t2m_value(ts):
    return 270.0 + (ts - T0).total_seconds() / 3600 / 100


def tp_value(ts):
    return 0.001 * ts.day


class FakeCds:
    """Stands in for ``cdsapi.Client``: writes a file shaped like the real answer.

    The real file (2026-11-13) is HDF5 NetCDF4 with ``valid_time``, ``latitude`` (descending),
    ``longitude`` in -180..180, an ``expver`` coordinate along time and a scalar ``number``.
    """

    def __init__(self, available_until=datetime(2100, 1, 1), mode="error", error=None):
        self.available_until = available_until
        self.mode = mode  # "error": raise for unavailable hours; "short": return what exists
        self.error = error
        self.requests = []

    def retrieve(self, name, request, target):
        assert name == "reanalysis-era5-land"
        self.requests.append(request)
        (variable,) = request["variable"]
        stamps = [
            datetime(int(request["year"]), int(request["month"]), int(d), int(t[:2]))
            for d in request["day"]
            for t in request["time"]
        ]
        if self.error is not None:
            raise self.error
        if self.mode == "error" and any(ts > self.available_until for ts in stamps):
            raise Exception("None of the data you have requested is available yet, try later")
        stamps = sorted(ts for ts in stamps if ts <= self.available_until)
        n, w, s, e = request["area"]
        lat = np.round(np.arange(n, s - 0.05, -0.1), 1)
        lon = np.round(np.arange(w, e + 0.05, 0.1), 1)
        short, fn = ("t2m", t2m_value) if variable == "2m_temperature" else ("tp", tp_value)
        values = np.array([fn(ts) for ts in stamps], dtype="float32")[:, None, None]
        field = values + np.zeros((len(stamps), len(lat), len(lon)), dtype="float32")
        ds = xr.Dataset(
            {short: (("valid_time", "latitude", "longitude"), field)},
            coords={
                "valid_time": pd.DatetimeIndex(stamps),
                "latitude": lat,
                "longitude": lon,
                "expver": ("valid_time", np.array(["0001"] * len(stamps))),
                "number": 0,
            },
        )
        ds.to_netcdf(target, engine="h5netcdf")
        return target


@pytest.fixture
def tail_env(tmp_path, monkeypatch):
    monkeypatch.setenv("ROVELLONS_DATA", str(tmp_path))
    monkeypatch.setattr(era5land, "bbox", lambda: BBOX)

    def install(client):
        monkeypatch.setattr(cds, "_client", lambda: client)
        return client

    return install


def read_tail(tmp_path):
    return xr.open_dataset(tmp_path / "raw" / "era5land" / "cds_tail.nc", engine="h5netcdf").load()


def test_daily_tp_takes_next_midnight():
    t = pd.to_datetime(["2000-01-02T00", "2000-01-03T00"])
    tp = xr.DataArray(
        [[[0.004]], [[0.007]]],
        dims=("valid_time", "latitude", "longitude"),
        coords={"valid_time": t, "latitude": [41.7], "longitude": [1.8]},
    )
    out = cds.daily_tp(tp)
    assert list(out.valid_time.values) == list(pd.to_datetime(["2000-01-01", "2000-01-02"]))
    assert out.values[:, 0, 0].tolist() == [0.004, 0.007]


def test_daily_tp_ignores_other_hours():
    t = pd.to_datetime(["2000-01-01T12", "2000-01-02T00"])
    tp = xr.DataArray(
        [[[9.0]], [[0.004]]],
        dims=("valid_time", "latitude", "longitude"),
        coords={"valid_time": t, "latitude": [41.7], "longitude": [1.8]},
    )
    out = cds.daily_tp(tp)
    assert list(out.valid_time.values) == list(pd.to_datetime(["2000-01-01"]))
    assert out.values[0, 0, 0] == 0.004


def test_to_edh_grid_longitudes():
    ds = xr.Dataset(
        {"t2m": (("valid_time", "latitude", "longitude"), np.zeros((1, 2, 2)))},
        coords={
            "valid_time": pd.to_datetime(["2000-01-01"]),
            "latitude": [41.0, 42.0],
            "longitude": [-0.5, 3.5],
            "expver": ("valid_time", ["0001"]),
            "number": 0,
        },
    )
    ds["t2m"][0, :, 0] = [1.0, 2.0]  # the -0.5 column
    out = cds.to_edh_grid(ds)
    # 0-360 degrees, ascending as in the Earth Data Hub Zarr: -0.5 becomes 359.5 and sorts last
    assert out.longitude.values.tolist() == [3.5, 359.5]
    assert out.latitude.values.tolist() == [42.0, 41.0]
    assert out.t2m.values[0, :, 1].tolist() == [2.0, 1.0]  # data moved with their coordinates
    assert "expver" not in out.coords and "number" not in out.coords
    assert out.t2m.dims == ("valid_time", "latitude", "longitude")


def test_fetch_tail_writes_the_edh_layout(tmp_path, tail_env):
    tail_env(FakeCds())
    last = cds.fetch_tail(date(2026, 3, 5), date(2026, 3, 7))
    assert last == date(2026, 3, 7)
    ds = read_tail(tmp_path)
    assert set(ds.data_vars) == {"tmax", "tmin", "tp"}
    assert ds.tmax.dims == ("valid_time", "latitude", "longitude")
    assert list(ds.valid_time.values) == list(pd.date_range("2026-03-05", "2026-03-07"))
    assert ds.latitude.values.tolist() == [41.7, 41.6, 41.5]
    assert ds.longitude.values.tolist() == [0.1, 0.2, 0.3]
    d = datetime(2026, 3, 5)
    assert float(ds.tmax.sel(valid_time=d)[0, 0]) == pytest.approx(t2m_value(d.replace(hour=23)))
    assert float(ds.tmin.sel(valid_time=d)[0, 0]) == pytest.approx(t2m_value(d))
    assert float(ds.tp.sel(valid_time=d)[0, 0]) == pytest.approx(tp_value(datetime(2026, 3, 6)))
    assert ds.tp.dtype == np.float32
    assert ds.attrs["source"].startswith("CDS reanalysis-era5-land")
    assert not list((tmp_path / "raw" / "era5land").glob("*.part"))


def test_fetch_tail_requests_month_by_month(tmp_path, tail_env):
    client = tail_env(FakeCds())
    last = cds.fetch_tail(date(2026, 1, 30), date(2026, 2, 2))
    assert last == date(2026, 2, 2)
    by_var = {}
    for r in client.requests:
        by_var.setdefault(r["variable"][0], []).append(r)
    t2m, tp = by_var["2m_temperature"], by_var["total_precipitation"]
    assert [(r["year"], r["month"], r["day"]) for r in t2m] == [
        ("2026", "01", ["30", "31"]),
        ("2026", "02", ["01", "02"]),
    ]
    assert all(r["time"] == [f"{h:02d}:00" for h in range(24)] for r in t2m)
    # day D's rain is read at 00 UTC of D + 1
    assert [(r["year"], r["month"], r["day"]) for r in tp] == [
        ("2026", "01", ["31"]),
        ("2026", "02", ["01", "02", "03"]),
    ]
    assert all(r["time"] == ["00:00"] for r in tp)
    for r in client.requests:
        assert r["area"] == [41.7, 0.1, 41.5, 0.3]  # north, west, south, east
        assert r["data_format"] == "netcdf" and r["download_format"] == "unarchived"
    assert [p.name for p in tmp_path.rglob("*") if p.is_file()] == ["cds_tail.nc"]  # no leftovers


def test_incomplete_day_dropped(tmp_path, tail_env):
    # the data end at 22 UTC on 03-07 and the service returns what it has instead of failing
    tail_env(FakeCds(available_until=datetime(2026, 3, 7, 22), mode="short"))
    last = cds.fetch_tail(date(2026, 3, 5), date(2026, 3, 7))
    assert last == date(2026, 3, 6)
    assert list(read_tail(tmp_path).valid_time.values) == list(
        pd.date_range("2026-03-05", "2026-03-06")
    )


def test_day_without_the_next_midnight_rain_dropped(tmp_path, tail_env):
    # all 24 hours of 03-07 exist but rain at 00 UTC of 03-08 does not
    tail_env(FakeCds(available_until=datetime(2026, 3, 7, 23), mode="short"))
    last = cds.fetch_tail(date(2026, 3, 5), date(2026, 3, 7))
    assert last == date(2026, 3, 6)


def test_fetch_tail_merges_with_the_existing_file(tmp_path, tail_env):
    tail_env(FakeCds())
    cds.fetch_tail(date(2026, 3, 1), date(2026, 3, 6))
    before = read_tail(tmp_path)
    # a later run starts a few days before the end and ends later
    cds.fetch_tail(date(2026, 3, 5), date(2026, 3, 9))
    after = read_tail(tmp_path)
    assert list(after.valid_time.values) == list(pd.date_range("2026-03-01", "2026-03-09"))
    kept = before.sel(valid_time=slice("2026-03-01", "2026-03-04"))
    xr.testing.assert_equal(after.sel(valid_time=slice("2026-03-01", "2026-03-04")), kept)


def test_fetch_tail_replaces_overlapping_days(tmp_path, tail_env):
    tail_env(FakeCds())
    cds.fetch_tail(date(2026, 3, 1), date(2026, 3, 3))
    path = tmp_path / "raw" / "era5land" / "cds_tail.nc"
    stale = read_tail(tmp_path)
    stale["tmax"][:] = -1.0
    era5land._write_nc(stale, path)
    cds.fetch_tail(date(2026, 3, 2), date(2026, 3, 3))
    after = read_tail(tmp_path)
    assert (after.tmax.sel(valid_time="2026-03-01") == -1.0).all()  # not fetched: kept
    assert (after.tmax.sel(valid_time="2026-03-02") > 0).all()  # fetched: replaced


def test_fetch_tail_steps_back_when_the_newest_days_are_not_published(tmp_path, tail_env):
    client = tail_env(FakeCds(available_until=datetime(2026, 3, 6, 23)))
    last = cds.fetch_tail(date(2026, 3, 1), date(2026, 3, 9))
    # day 03-06 needs the rain of 03-07 00 UTC: not published, so the last complete day is 03-05
    assert last == date(2026, 3, 5)
    assert list(read_tail(tmp_path).valid_time.values) == list(
        pd.date_range("2026-03-01", "2026-03-05")
    )
    # ends 03-09, 03-08 and 03-07 failed on the temperature request, 03-06 on the rain request;
    # 03-05 succeeded: its rain request is the last and reaches 03-06 00 UTC
    assert len(client.requests) == 7
    assert client.requests[-1]["variable"] == ["total_precipitation"]
    assert client.requests[-1]["day"][-1] == "06"


def test_fetch_tail_gives_up_after_ten_steps(tail_env):
    client = tail_env(FakeCds(available_until=datetime(2026, 1, 1)))
    with pytest.raises(Exception, match="available yet"):
        cds.fetch_tail(date(2026, 3, 1), date(2026, 3, 30))
    # the first try and ten steps back; each fails on its first (temperature) request
    assert len(client.requests) == 11


def test_fetch_tail_raises_other_errors_at_once(tail_env):
    client = tail_env(FakeCds(error=RuntimeError("licence not accepted")))
    with pytest.raises(RuntimeError, match="licence"):
        cds.fetch_tail(date(2026, 3, 1), date(2026, 3, 5))
    assert len(client.requests) == 1


def test_fetch_tail_without_a_complete_day_fails(tail_env):
    tail_env(FakeCds(available_until=datetime(2026, 3, 1, 5), mode="short"))
    with pytest.raises(ValueError, match="no complete day"):
        cds.fetch_tail(date(2026, 3, 1), date(2026, 3, 2))


def test_client_is_built_without_arguments(monkeypatch):
    calls = []
    monkeypatch.setattr(cds.cdsapi, "Client", lambda *a, **k: calls.append((a, k)) or "client")
    assert cds._client() == "client"
    assert calls == [((), {})]  # URL and key come from the environment or ~/.cdsapirc


def test_a_day_range_in_reverse_is_refused(tail_env):
    tail_env(FakeCds())
    with pytest.raises(ValueError, match="start"):
        cds.fetch_tail(date(2026, 3, 5), date(2026, 3, 1))


def _write_edh_file(tmp_path, lats, lons):
    raw = tmp_path / "raw" / "era5land"
    raw.mkdir(parents=True, exist_ok=True)
    times = pd.date_range("2026-02-01", "2026-02-28")
    shape = (len(times), len(lats), len(lons))
    ds = xr.Dataset(
        {"tmax": (("valid_time", "latitude", "longitude"), np.zeros(shape, "float32"))},
        coords={"valid_time": times, "latitude": lats, "longitude": lons},
    )
    ds.to_netcdf(raw / "edh_t2m_daily.nc", engine="h5netcdf")
    ds[["tmax"]].rename(tmax="tp").to_netcdf(raw / "edh_tp_daily.nc", engine="h5netcdf")


def test_tail_is_cropped_to_the_local_edh_grid(tmp_path, tail_env):
    # the EDH Zarr has float noise in its coordinates (43.10000000000118), so a slice ending at
    # 43.1 left out the last row and column of the bbox: the local files are 2 x 2, the bbox 3 x 3
    _write_edh_file(tmp_path, [41.6, 41.5], [0.1, 0.2])
    tail_env(FakeCds())
    cds.fetch_tail(date(2026, 3, 5), date(2026, 3, 6))
    ds = read_tail(tmp_path)
    assert ds.latitude.values.tolist() == [41.6, 41.5]
    assert ds.longitude.values.tolist() == [0.1, 0.2]


def test_tail_fails_when_the_cds_lacks_a_local_edh_point(tmp_path, tail_env):
    _write_edh_file(tmp_path, [41.7, 41.6, 41.5, 41.4], [0.1, 0.2])  # 41.4 is outside the bbox
    tail_env(FakeCds())
    with pytest.raises(ValueError, match="grid"):
        cds.fetch_tail(date(2026, 3, 5), date(2026, 3, 6))
