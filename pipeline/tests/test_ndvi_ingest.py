"""AppEEARS NDVI and CORINE ingest: request bodies, resumable downloads, all offline."""

import gzip
import hashlib
import json
from datetime import date

import h3
import pytest
from shapely.geometry import Polygon

from rovellons.ingest import corine, ndvi

CELLS = [h3.str_to_int(c) for c in h3.grid_disk(h3.latlng_to_cell(41.7, 1.8, 7), 2)]


class FakeResponse:
    def __init__(self, status=200, payload=None, content=b""):
        self.status_code, self._payload, self.content = status, payload, content
        self.text = json.dumps(payload) if payload is not None else ""

    def json(self):
        return self._payload

    def raise_for_status(self):
        if self.status_code >= 400:
            raise RuntimeError(self.status_code)

    def iter_content(self, size):
        yield self.content

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False


def test_study_polygon_covers_every_cell_with_a_margin():
    poly = ndvi.study_polygon(CELLS)
    for c in CELLS:
        hexagon = Polygon([(lo, la) for la, lo in h3.cell_to_boundary(h3.int_to_str(c))])
        assert poly.covers(hexagon.buffer(0.003))


def test_task_body_clamps_the_last_year_and_requests_both_layers():
    poly = ndvi.study_polygon(CELLS)
    body = ndvi.task_body(2026, date(2026, 11, 8), poly)
    assert body["task_type"] == "area"
    assert body["params"]["dates"] == [{"startDate": "01-01-2026", "endDate": "11-08-2026"}]
    assert [la["layer"] for la in body["params"]["layers"]] == [ndvi.NDVI, ndvi.RELIABILITY]
    assert {la["product"] for la in body["params"]["layers"]} == {"MOD13Q1.061"}
    assert body["params"]["output"] == {"format": {"type": "netcdf4"}, "projection": "geographic"}
    assert body["params"]["geo"]["features"][0]["geometry"]["type"] == "Polygon"
    full = ndvi.task_body(2005, date(2026, 11, 8), poly)
    assert full["params"]["dates"][0]["endDate"] == "12-31-2005"


def test_missing_credentials_fail_without_revealing_anything(monkeypatch):
    class NoEntry:
        def authenticators(self, host):
            return None

    monkeypatch.setattr(ndvi.netrc, "netrc", NoEntry)
    with pytest.raises(RuntimeError, match="no login and password"):
        ndvi._credentials()


def test_fetch_waits_downloads_once_and_checks_the_hash(tmp_path, monkeypatch):
    monkeypatch.setenv("ROVELLONS_DATA", str(tmp_path))
    content = b"netcdf bytes"
    tasks = {"2001": {"task_id": "T1", "end": "12-31-2001", "downloaded": False}}
    (tmp_path / "raw" / "ndvi").mkdir(parents=True)
    (tmp_path / "raw" / "ndvi" / "tasks.json").write_text(json.dumps(tasks))
    statuses = iter(["processing", "done"])
    calls = []

    class Session:
        headers = {"Authorization": "Bearer x"}

        def get(self, url, **kw):
            calls.append(url)
            if url.endswith("/task/T1"):
                return FakeResponse(payload={"status": next(statuses)})
            if url.endswith("/bundle/T1"):
                f = {"file_id": "F1", "file_name": "MOD13Q1.061_aid0001.nc"}
                return FakeResponse(payload={"files": [f | {"sha256": sha}]})
            return FakeResponse(content=content)

    sha = hashlib.sha256(content).hexdigest()
    saved = ndvi.fetch(Session(), poll=0)
    assert [p.read_bytes() for p in saved] == [content]
    assert saved[0].parent.name == "2001"
    stored = json.loads((tmp_path / "raw" / "ndvi" / "tasks.json").read_text())
    assert stored["2001"]["downloaded"] is True
    n = len(calls)
    assert ndvi.fetch(Session(), poll=0) == [] and len(calls) == n  # nothing fetched again


def test_fetch_rejects_a_corrupt_file(tmp_path, monkeypatch):
    monkeypatch.setenv("ROVELLONS_DATA", str(tmp_path))
    (tmp_path / "raw" / "ndvi").mkdir(parents=True)
    tasks = {"2001": {"task_id": "T1", "end": "12-31-2001", "downloaded": False}}
    (tmp_path / "raw" / "ndvi" / "tasks.json").write_text(json.dumps(tasks))

    class Session:
        headers = {"Authorization": "Bearer x"}

        def get(self, url, **kw):
            if url.endswith("/task/T1"):
                return FakeResponse(payload={"status": "done"})
            if url.endswith("/bundle/T1"):
                f = {"file_id": "F1", "file_name": "a.nc", "sha256": "0" * 64}
                return FakeResponse(payload={"files": [f]})
            return FakeResponse(content=b"other bytes")

    with pytest.raises(RuntimeError, match="SHA-256"):
        ndvi.fetch(Session(), poll=0)
    assert not list((tmp_path / "raw" / "ndvi" / "2001").iterdir())


def test_corine_halves_a_failing_page(tmp_path, monkeypatch):
    monkeypatch.setenv("ROVELLONS_DATA", str(tmp_path))
    monkeypatch.setattr(corine, "PAGE", 4)
    feats = [{"type": "Feature", "properties": {"Code_18": "312", "ID": i}} for i in range(5)]
    sizes = []

    class Session:
        def get(self, url, params, **kw):
            if params.get("returnCountOnly") == "true":
                return FakeResponse(payload={"count": 5})
            start, size = params["resultOffset"], params["resultRecordCount"]
            sizes.append((start, size))
            if start <= 3 < start + size and size > 1:  # feature 3 is too large to share a page
                return FakeResponse(status=500)
            return FakeResponse(payload={"features": feats[start : start + size]})

    data = json.loads(gzip.decompress(corine.fetch((1.0, 41.0, 2.0, 42.0), Session()).read_bytes()))
    assert [f["properties"]["ID"] for f in data["features"]] == [0, 1, 2, 3, 4]
    assert sizes == [(0, 4), (0, 2), (2, 4), (2, 2), (2, 1), (3, 4), (3, 2), (3, 1), (4, 4)]


def test_corine_pages_until_the_count_is_reached(tmp_path, monkeypatch):
    monkeypatch.setenv("ROVELLONS_DATA", str(tmp_path))
    monkeypatch.setattr(corine, "PAGE", 2)
    feats = [{"type": "Feature", "properties": {"Code_18": "312", "ID": i}} for i in range(3)]
    offsets = []

    class Session:
        def get(self, url, params, **kw):
            if params.get("returnCountOnly") == "true":
                assert "resultRecordCount" not in params  # it would cap the count
                return FakeResponse(payload={"count": 3})
            offsets.append(params["resultOffset"])
            start = params["resultOffset"]
            return FakeResponse(payload={"features": feats[start : start + 2]})

    out = corine.fetch((1.0, 41.0, 2.0, 42.0), Session())
    data = json.loads(gzip.decompress(out.read_bytes()))
    assert offsets == [0, 2]
    assert [f["properties"]["ID"] for f in data["features"]] == [0, 1, 2]
    assert data["crs"] == "EPSG:3035" and data["classes"] == ["312", "313"]
    assert corine.query_params((0, 0, 1, 1), 0)["where"] == "Code_18 IN ('312','313')"
