"""A synthetic data root: boundary, two GBIF archives and ERA5-Land files, all offline."""

import json
import zipfile
from datetime import date

import numpy as np
import pandas as pd
import pytest
import xarray as xr
from pyproj import Transformer
from shapely.geometry import box, mapping

from rovellons import occurrences
from rovellons.ingest import boundary

AREA = box(1.70, 41.60, 1.94, 41.78)  # ≈20 × 20 km around 41.7 N 1.8 E
WEATHER_START, WEATHER_END = date(1996, 8, 1), date(1997, 3, 31)
LATS = np.round(np.arange(41.9, 41.45, -0.1), 1)  # descending, as in ERA5
LONS = np.round(np.arange(1.6, 2.05, 0.1), 1)
SEA = (41.9, 2.0)  # a point without land data


def _utm(x, y):
    lon, lat = Transformer.from_crs("EPSG:25831", "EPSG:4326", always_xy=True).transform(x, y)
    return round(lat, 6), round(lon, 6)


def _record(gbif_id, event_date, lat=41.7012, lon=1.8034, **kw):
    row = {c: "" for c in occurrences.COLUMNS}
    row |= {
        "gbifID": str(gbif_id),
        "datasetKey": "ds-obs",
        "class": "Agaricomycetes",
        "species": "Lactarius deliciosus",
        "taxonKey": "5248629",
        "decimalLatitude": str(lat),
        "decimalLongitude": str(lon),
        "coordinateUncertaintyInMeters": "707.0",
        "eventDate": event_date,
        "year": event_date[:4],
        "basisOfRecord": "HUMAN_OBSERVATION",
        "recordedBy": "Ana",
        "occurrenceStatus": "PRESENT",
    }
    return row | {k: str(v) for k, v in kw.items()}


def _write_gbif(root, query, key, rows):
    dest = root / "raw" / "gbif" / query / key
    dest.mkdir(parents=True)
    cols = occurrences.COLUMNS + ["locality"]  # an extra column, as in real downloads
    lines = ["\t".join(cols)] + ["\t".join(r.get(c, "") for c in cols) for r in rows]
    with zipfile.ZipFile(dest / f"{key}.zip", "w") as z:
        z.writestr(f"{key}.csv", "\n".join(lines) + "\n")
    meta = {"key": key, "doi": f"10.15468/dl.{key}", "created": "2026-10-20T10:00:00.000+00:00"}
    meta["totalRecords"] = len(rows)
    (dest / "metadata.json").write_text(json.dumps(meta))
    (dest.parent / "latest.json").write_text(json.dumps({"key": key, "doi": meta["doi"]}))


def _write_weather(root):
    raw = root / "raw" / "era5land"
    raw.mkdir(parents=True)
    times = pd.date_range(WEATHER_START, WEATHER_END, freq="D")
    shape = (len(times), len(LATS), len(LONS))
    rng = np.random.default_rng(1)
    sea = np.outer(np.isclose(LATS, SEA[0]), np.isclose(LONS, SEA[1]))

    def field(values):
        values = values.astype("float32")
        values[:, sea] = np.nan
        return values

    coords = {"valid_time": times, "latitude": LATS, "longitude": LONS}
    dims = ("valid_time", "latitude", "longitude")
    tp = field(rng.gamma(0.5, 0.004, shape))  # metres per day
    xr.Dataset({"tp": (dims, tp)}, coords=coords).to_netcdf(
        raw / "edh_tp_daily.nc", engine="h5netcdf"
    )
    tmax = field(293.15 + rng.normal(0, 2, shape))
    tmin = field(283.15 + rng.normal(0, 2, shape))
    xr.Dataset({"tmax": (dims, tmax), "tmin": (dims, tmin)}, coords=coords).assign_attrs(
        source="fixture"
    ).to_netcdf(raw / "edh_t2m_daily.nc", engine="h5netcdf")


@pytest.fixture
def frozen_dir(tmp_path, monkeypatch):
    """A temporary frozen-M2 directory and data root; the real ``pipeline/frozen/m2`` stays."""
    from rovellons import frozen

    path = tmp_path / "frozen_m2"
    monkeypatch.setattr(frozen, "frozen_dir", lambda: path)
    monkeypatch.setenv("ROVELLONS_DATA", str(tmp_path / "root"))
    return path


@pytest.fixture
def data_root(tmp_path, monkeypatch):
    monkeypatch.setenv("ROVELLONS_DATA", str(tmp_path))
    bdir = tmp_path / "raw" / "boundary"
    bdir.mkdir(parents=True)
    feature = {"type": "Feature", "properties": {}, "geometry": mapping(AREA)}
    (bdir / boundary.MEMBER).write_text(
        json.dumps({"type": "FeatureCollection", "features": [feature]})
    )

    lat10, lon10 = _utm(405_000.0, 4_615_000.0)  # centre of a 10 km UTM square
    presences = [
        _record(1, "1997-01-14", occurrenceID="o1"),
        _record(2, "1997-01-15"),  # same cell and week, another day: 2 observer-days
        _record(3, "1997-01-15", datasetKey="ds-other"),  # copy of 2 in another dataset
        _record(4, "1996-11-10"),  # before 1997
        _record(5, "1997-02", recordedBy=""),  # month only
        _record(6, "1997-02-04", coordinateUncertaintyInMeters="", lat=lat10, lon=lon10),
        _record(7, "1997-02-05", lat=41.785, lon=1.80),  # ~550 m north of the edge: buffer cell
        _record(8, "1997-01-14", occurrenceID="o8"),  # Ana again, same spot and day: kept
        _record(9, "1997-02-11", occurrenceID="o1"),  # occurrenceID of record 1 again
    ]
    background = presences[:3] + [
        _record(20, "1997-01-16", **{"class": "Lecanoromycetes", "datasetKey": "ds-lichen"}),
        _record(21, "1997-01-16", recordedBy="", datasetKey="ds-herb"),
        _record(22, "1997-01-16", recordedBy="", datasetKey="ds-herb", decimalLongitude="1.8035"),
    ]
    _write_gbif(tmp_path, "deliciosi", "K1", presences)
    _write_gbif(tmp_path, "fungi", "K2", background)
    _write_weather(tmp_path)
    return tmp_path
