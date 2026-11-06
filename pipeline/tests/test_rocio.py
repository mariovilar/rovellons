"""ROCIO_IBEB ingestion: subset to the bounding box, time filter, one archive at a time."""

import tarfile

import numpy as np
import pandas as pd
import xarray as xr

from rovellons.ingest import rocio


def _rocio_nc(path, start, days):
    """A small rotated-grid file shaped like ROCIO_IBEB v2 (netCDF3, 2-D lat/lon)."""
    rlat, rlon = np.arange(6) * 0.5, np.arange(5) * 0.5
    lat = 40.0 + rlat[:, None] + 0.0 * rlon[None, :]
    lon = 0.0 + rlon[None, :] + 0.0 * rlat[:, None]
    time = pd.date_range(start, periods=days, freq="D") + pd.Timedelta(hours=6)
    precip = np.arange(days * 6 * 5, dtype="float32").reshape(days, 1, 6, 5)
    ds = xr.Dataset(
        {"precipitation": (("time", "height", "rlat", "rlon"), precip)},
        coords={
            "time": time,
            "height": [0.0],
            "rlat": rlat,
            "rlon": rlon,
            "lat": (("rlat", "rlon"), lat),
            "lon": (("rlat", "rlon"), lon),
        },
    )
    ds.to_netcdf(path, engine="scipy")


def test_subset_keeps_bbox_and_days_from_start(tmp_path):
    nc = tmp_path / "a.nc"
    _rocio_nc(nc, "1996-07-30", 5)
    out = rocio.subset(nc, (41.0, 0.5, 42.0, 1.5), "1996-08-01")
    assert out.precipitation.dims == ("time", "rlat", "rlon")
    assert out.sizes == {"time": 3, "rlat": 3, "rlon": 3}
    assert float(out.lat.min()) == 41.0 and float(out.lon.max()) == 1.5
    assert str(out.time.values[0])[:10] == "1996-08-01"


def test_fetch_saves_one_subset_per_archive_and_cleans_up(tmp_path, monkeypatch):
    monkeypatch.setattr(rocio.paths, "raw", lambda name: tmp_path / name)
    (tmp_path / "rocio").mkdir()
    monkeypatch.setattr(rocio, "ARCHIVES", ("2020",))
    monkeypatch.setattr(rocio.era5land, "bbox", lambda: (41.0, 0.5, 42.0, 1.5))
    src = tmp_path / "src"
    src.mkdir()
    _rocio_nc(src / "sfcan20200101a20201231_rot_mask.nc", "2020-01-01", 4)
    (src / "README.txt").write_text("readme")
    archive = tmp_path / "archive.tar.gz"
    with tarfile.open(archive, "w:gz") as tar:
        for f in src.iterdir():
            tar.add(f, arcname=f.name)
    calls = []

    def fake_download(url, dest):
        calls.append(url)
        dest.write_bytes(archive.read_bytes())

    monkeypatch.setattr(rocio, "_download", fake_download)
    saved = rocio.fetch()
    assert saved == [tmp_path / "rocio" / "2020.nc"]
    assert calls == [rocio.archive_url("2020")]
    assert [p.name for p in (tmp_path / "rocio").iterdir()] == ["2020.nc"]  # work dir removed
    with xr.open_dataset(saved[0], engine="h5netcdf") as ds:
        assert ds.precipitation.encoding["zlib"]
        assert ds.attrs["version"] == "v2" and ds.attrs["day_boundary"].startswith("07-07 UTC")
        assert ds.sizes["time"] == 4
    rocio.fetch()
    assert len(calls) == 1  # a saved subset is not downloaded again
