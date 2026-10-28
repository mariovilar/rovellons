"""XEMA open-data ingestion: paging, parsing and files, with the network patched out."""

import json
from datetime import date

import polars as pl

from rovellons.ingest import xema


def daily_row(code, variable, day, valor, **extra):
    return {
        "id": f"{code}{variable}{day}",
        "codi_estacio": code,
        "nom_estacio": "Raimat",
        "data_lectura": f"{day}T00:00:00.000",
        "codi_variable": variable,
        "nom_variable": "x",
        "valor": valor,
        "unitat": "mm",
    } | extra


def test_pages_stop_on_short_page(monkeypatch):
    monkeypatch.setattr(xema, "PAGE", 2)
    seen = []
    sizes = iter([2, 2, 1])

    def fake(dataset, params):
        seen.append(params)
        return [{"id": str(i)} for i in range(next(sizes))]

    monkeypatch.setattr(xema, "_get_json", fake)
    got = list(xema.pages("d", "codi_variable='1300'", "id"))
    assert [len(p) for p in got] == [2, 2, 1]
    assert [p["$offset"] for p in seen] == [0, 2, 4]
    assert all(p["$limit"] == 2 and p["$order"] == "id" for p in seen)
    assert all(p["$where"] == "codi_variable='1300'" for p in seen)


def test_pages_empty(monkeypatch):
    seen = []

    def fake(dataset, params):
        seen.append(params)
        return []

    monkeypatch.setattr(xema, "_get_json", fake)
    assert list(xema.pages("d", None, "id")) == []
    assert len(seen) == 1
    assert "$where" not in seen[0]


def test_daily_parsing_and_files(tmp_path, monkeypatch):
    monkeypatch.setenv("ROVELLONS_DATA", str(tmp_path))
    data = {
        "1300": [
            daily_row("VK", "1300", "1988-09-01", "0.0"),
            daily_row("VK", "1300", "1988-09-02", "3.4", estat="Representatiu"),
        ],
        "1001": [daily_row("VK", "1001", "1988-09-03", "31.2", hora_tu="14:30", unitat="°C")],
        "1002": [daily_row("VK", "1002", "1988-09-01", "-1.5", hora_tu="0:00", unitat="°C")],
    }

    def fake(dataset, params):
        assert dataset == xema.DAILY
        code = params["$where"].split("'")[1]
        return data[code] if params["$offset"] == 0 else []

    monkeypatch.setattr(xema, "_get_json", fake)
    out = xema.fetch_daily()
    assert out == tmp_path / "raw" / "xema"

    df = pl.read_parquet(out / "daily_1300.parquet")
    assert df.schema == {
        "codi_estacio": pl.String,
        "data_lectura": pl.Date,
        "codi_variable": pl.String,
        "valor": pl.Float64,
        "unitat": pl.String,
        "hora_tu": pl.String,
        "estat": pl.String,
    }
    first = df.row(0, named=True)
    assert first["data_lectura"] == date(1988, 9, 1)
    assert first["valor"] == 0.0
    assert first["hora_tu"] is None and first["estat"] is None
    assert df["estat"].to_list() == [None, "Representatiu"]
    tmin = pl.read_parquet(out / "daily_1002.parquet")
    assert tmin["valor"].to_list() == [-1.5] and tmin["hora_tu"].to_list() == ["0:00"]

    manifest = json.loads((out / "manifest.json").read_text())
    assert manifest["datasets"] == {"daily": xema.DAILY, "stations": xema.STATIONS}
    assert manifest["variables"]["1300"] == {"rows": 2, "max_date": "1988-09-02"}
    assert manifest["variables"]["1001"] == {"rows": 1, "max_date": "1988-09-03"}
    assert manifest["variables"]["1002"] == {"rows": 1, "max_date": "1988-09-01"}
    assert manifest["retrieved"].endswith("+00:00")
    assert not list(out.glob("*.part"))


def test_stations_drop_computed_columns(tmp_path, monkeypatch):
    monkeypatch.setenv("ROVELLONS_DATA", str(tmp_path))
    rows = [
        {
            "codi_estacio": "VK",
            "nom_estacio": "Raimat",
            "latitud": "41.65",
            "longitud": "0.51",
            "geocoded_column": {"type": "Point", "coordinates": [0.51, 41.65]},
            "data_inici": "1988-01-01T00:00:00.000",
            ":@computed_region_bh64_c7uy": "3",
        },
        {"codi_estacio": "X1", "nom_estacio": "Open", "data_fi": "2020-01-01T00:00:00.000"},
    ]
    monkeypatch.setattr(xema, "_get_json", lambda d, p: rows if p["$offset"] == 0 else [])
    out = xema.fetch_stations()
    assert out == tmp_path / "raw" / "xema" / "stations.parquet"
    df = pl.read_parquet(out)
    assert "geocoded_column" not in df.columns
    assert not [c for c in df.columns if c.startswith(":@")]
    assert df.height == 2
    assert set(df.schema.values()) == {pl.String}
    assert df["data_fi"].to_list() == [None, "2020-01-01T00:00:00.000"]
    assert not list(out.parent.glob("*.part"))


def test_get_json_retries_then_raises(monkeypatch):
    import requests

    calls = []

    class Resp:
        def __init__(self, status):
            self.status_code = status

        def raise_for_status(self):
            if self.status_code >= 400:
                raise requests.HTTPError(str(self.status_code))

        def json(self):
            return [{"ok": 1}]

    answers = iter([Resp(503), Resp(429), Resp(200)])
    monkeypatch.setattr(xema.time, "sleep", lambda s: None)
    monkeypatch.setattr(xema.requests, "get", lambda *a, **k: calls.append(1) or next(answers))
    assert xema._get_json("d", {}) == [{"ok": 1}]
    assert len(calls) == 3

    calls.clear()
    monkeypatch.setattr(xema.requests, "get", lambda *a, **k: calls.append(1) or Resp(500))
    try:
        xema._get_json("d", {})
    except requests.HTTPError:
        pass
    else:
        raise AssertionError("expected HTTPError")
    assert len(calls) == xema.RETRIES + 1
