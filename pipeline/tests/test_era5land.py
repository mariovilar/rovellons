"""CDS temperature requests: which months are (re)requested."""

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
