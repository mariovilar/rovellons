"""CDS temperature requests: which years and months are (re)requested."""

import calendar
import sys
import types
from datetime import date

import numpy as np
import pandas as pd
import xarray as xr

from rovellons.ingest import era5land


def month_file(path, start, days):
    t = pd.date_range(start, periods=days, freq="D")
    da = xr.DataArray(
        np.full((days, 1, 1), 290.0),
        dims=("valid_time", "latitude", "longitude"),
        coords={"valid_time": t, "latitude": [41.7], "longitude": [1.8]},
    )
    da.to_dataset(name="t2m").to_netcdf(path, engine="h5netcdf")


def test_partial_month_is_requested_again(tmp_path, monkeypatch):
    monkeypatch.setattr(era5land, "START", date(2026, 9, 1))
    monkeypatch.setattr(era5land, "bbox", lambda: (41.0, 0.1, 42.0, 2.0))
    monkeypatch.setattr(era5land.paths, "raw", lambda name: tmp_path / name)
    dest = tmp_path / "era5land" / "cds_t2m"
    dest.mkdir(parents=True)
    for short in era5land.STATISTICS:
        month_file(dest / f"{short}_202609.nc", "2026-09-01", 30)  # complete
        month_file(dest / f"{short}_202610.nc", "2026-10-01", 18)  # cut at an earlier end

    requested = []

    class Client:
        def retrieve(self, dataset, request, target):
            requested.append((request["month"], len(request["day"])))
            month_file(target, f"2026-{request['month']}-01", len(request["day"]))

    monkeypatch.setitem(sys.modules, "cdsapi", types.SimpleNamespace(Client=Client))
    era5land.fetch_temperature(date(2026, 10, 25), workers=1)
    assert requested == [("10", 25), ("10", 25)]  # Tmax and Tmin; September untouched


def setup_dest(tmp_path, monkeypatch, start):
    monkeypatch.setattr(era5land, "START", start)
    monkeypatch.setattr(era5land, "bbox", lambda: (41.0, 0.1, 42.0, 2.0))
    monkeypatch.setattr(era5land.paths, "raw", lambda name: tmp_path / name)
    dest = tmp_path / "era5land" / "cds_t2m"
    dest.mkdir(parents=True)
    return dest


def fake_cds(monkeypatch):
    """Fake cdsapi whose files hold the real days of the requested months."""
    requested = []

    class Client:
        def retrieve(self, dataset, request, target):
            year = int(request["year"])
            months = request["month"]
            months = [months] if isinstance(months, str) else months
            days = sum(
                1
                for m in months
                for d in request["day"]
                if int(d) <= calendar.monthrange(year, int(m))[1]
            )
            requested.append((request["year"], tuple(months), days))
            month_file(target, f"{year}-{months[0]}-01", days)

    monkeypatch.setitem(sys.modules, "cdsapi", types.SimpleNamespace(Client=Client))
    return requested


def test_past_years_are_requested_yearly(tmp_path, monkeypatch):
    dest = setup_dest(tmp_path, monkeypatch, date(2024, 11, 1))
    requested = fake_cds(monkeypatch)
    era5land.fetch_temperature(date(2026, 2, 10), workers=1)
    all_months = tuple(f"{m:02d}" for m in range(1, 13))
    assert sorted(requested) == sorted(
        [
            ("2024", ("11", "12"), 61),
            ("2025", all_months, 365),
            ("2026", ("01",), 31),
            ("2026", ("02",), 10),
        ]
        * 2
    )
    assert sorted(f.name for f in dest.glob("*.nc")) == sorted(
        f"{short}_{tag}.nc"
        for short in era5land.STATISTICS
        for tag in ("2024", "2025", "202601", "202602")
    )
    assert era5land._n_days(dest / "tmax_2024.nc") == 61
    assert era5land._n_days(dest / "tmin_2025.nc") == 365


def test_year_complete_in_monthly_files_is_skipped(tmp_path, monkeypatch):
    dest = setup_dest(tmp_path, monkeypatch, date(2025, 11, 1))
    for short in era5land.STATISTICS:
        month_file(dest / f"{short}_202511.nc", "2025-11-01", 30)
        month_file(dest / f"{short}_202512.nc", "2025-12-01", 31)
    requested = fake_cds(monkeypatch)
    era5land.fetch_temperature(date(2026, 1, 5), workers=1)
    assert requested == [("2026", ("01",), 5)] * 2
    assert not list(dest.glob("*_2025.nc"))


def test_yearly_file_replaces_monthly_files(tmp_path, monkeypatch):
    dest = setup_dest(tmp_path, monkeypatch, date(2025, 1, 1))
    for short in era5land.STATISTICS:
        month_file(dest / f"{short}_202501.nc", "2025-01-01", 31)
    requested = fake_cds(monkeypatch)
    era5land.fetch_temperature(date(2026, 1, 5), workers=1)
    assert sorted(r[0] for r in requested) == ["2025", "2025", "2026", "2026"]
    assert not list(dest.glob("t*_2025[0-9][0-9].nc"))
    assert sorted(f.name for f in dest.glob("*.nc")) == [
        "tmax_2025.nc",
        "tmax_202601.nc",
        "tmin_2025.nc",
        "tmin_202601.nc",
    ]


def test_complete_yearly_file_is_not_requested_again(tmp_path, monkeypatch):
    dest = setup_dest(tmp_path, monkeypatch, date(2025, 1, 1))
    for short in era5land.STATISTICS:
        month_file(dest / f"{short}_2025.nc", "2025-01-01", 365)
    requested = fake_cds(monkeypatch)
    era5land.fetch_temperature(date(2026, 1, 5), workers=1)
    assert requested == [("2026", ("01",), 5)] * 2
