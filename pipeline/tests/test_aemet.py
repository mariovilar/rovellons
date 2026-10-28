"""AEMET OpenData ingestion: windows, province filter, resume and retries, network patched out."""

import json
from datetime import date, timedelta

import polars as pl
import pytest
import requests

from rovellons.ingest import aemet

SECRET = "SECRET-KEY-123"


def read_window(path):
    return pl.read_parquet(path).to_dicts()


def row(day, provincia, code="0002I", **extra):
    return {"fecha": day, "indicativo": code, "provincia": provincia, "tmax": "21,3"} | extra


class FakeResponse:
    def __init__(self, status=200, payload=None, content=None):
        self.status_code = status
        self._payload = payload
        self.content = content if content is not None else b""

    def json(self):
        return self._payload


def step1(estado, descripcion="exito", datos="https://opendata.aemet.es/opendata/sh/abc"):
    body = {"descripcion": descripcion, "estado": estado}
    if estado == 200:
        body |= {"datos": datos, "metadatos": "https://opendata.aemet.es/opendata/sh/meta"}
    return FakeResponse(200, body)


def step2(rows):
    return FakeResponse(200, content=json.dumps(rows, ensure_ascii=False).encode("latin-1"))


@pytest.fixture
def no_sleep(monkeypatch):
    sleeps = []
    monkeypatch.setattr(aemet.time, "sleep", sleeps.append)
    return sleeps


@pytest.fixture
def key(monkeypatch):
    monkeypatch.setenv("AEMET_API_KEY", SECRET)


def script(monkeypatch, responses):
    """Patch requests.get with a queue of responses or exceptions; return the call log."""
    calls = []
    queue = iter(responses)

    def fake(url, params=None, timeout=None):
        calls.append((url, params))
        item = next(queue)
        if isinstance(item, Exception):
            raise item
        return item

    monkeypatch.setattr(aemet.requests, "get", fake)
    return calls


def test_windows_cover_range_without_gaps():
    w = aemet.windows(date(2005, 1, 1), date(2005, 2, 10))
    assert w[0][0] == date(2005, 1, 1) and w[-1][1] == date(2005, 2, 10)
    assert all((b - a).days + 1 <= 15 for a, b in w)
    assert all(w[i + 1][0] == w[i][1] + timedelta(days=1) for i in range(len(w) - 1))
    assert w[0] == (date(2005, 1, 1), date(2005, 1, 15))


def test_windows_single_day_and_empty():
    assert aemet.windows(date(2005, 1, 1), date(2005, 1, 1)) == [(date(2005, 1, 1),) * 2]
    assert aemet.windows(date(2005, 1, 2), date(2005, 1, 1)) == []


def test_daily_keeps_catalonia_and_skips_existing(tmp_path, monkeypatch):
    monkeypatch.setenv("ROVELLONS_DATA", str(tmp_path))
    calls = []

    def fake(path):
        calls.append(path)
        return [
            row("2005-01-01", "LLEIDA", "9771C"),
            row("2005-01-01", "MADRID", "3195"),
            row("2005-01-01", "TARRAGONA", "9981A", prec="Ip"),
            {"fecha": "2005-01-01", "indicativo": "X"},  # no province
        ]

    monkeypatch.setattr(aemet, "_get", fake)
    monkeypatch.setattr(aemet.era5land, "START", date(2005, 1, 1))
    out = aemet.fetch_daily(date(2005, 1, 20))

    assert out == tmp_path / "raw" / "aemet" / "daily"
    assert sorted(p.name for p in out.iterdir()) == [
        "20050101_20050115.parquet",
        "20050116_20050120.parquet",
    ]
    kept = read_window(out / "20050101_20050115.parquet")
    assert [r["indicativo"] for r in kept] == ["9771C", "9981A"]
    assert kept[1]["prec"] == "Ip"  # values unchanged
    assert calls[0] == (
        "/api/valores/climatologicos/diarios/datos/fechaini/2005-01-01T00:00:00UTC"
        "/fechafin/2005-01-15T23:59:59UTC/todasestaciones"
    )
    assert len(calls) == 2

    aemet.fetch_daily(date(2005, 1, 20))
    assert len(calls) == 2  # nothing re-requested


def test_window_written_as_parquet_strings(tmp_path, monkeypatch):
    monkeypatch.setenv("ROVELLONS_DATA", str(tmp_path))
    monkeypatch.setattr(aemet.era5land, "START", date(2005, 1, 1))
    rows = [
        row("2005-01-01", "TARRAGONA", "0002I", nombre="VANDELLÒS", prec="0,4"),
        row("2005-01-02", "LLEIDA", "9771C", nombre="ALGUAIRE"),  # no prec
    ]
    monkeypatch.setattr(aemet, "_get", lambda path: rows)
    out = aemet.fetch_daily(date(2005, 1, 10))
    df = pl.read_parquet(out / "20050101_20050110.parquet")
    assert set(df.columns) == {"fecha", "indicativo", "provincia", "tmax", "nombre", "prec"}
    assert all(dtype == pl.String for dtype in df.schema.values())
    got = df.sort("fecha").to_dicts()
    assert got[0]["prec"] == "0,4" and got[0]["nombre"] == "VANDELLÒS"
    assert got[1]["prec"] is None and got[1]["nombre"] == "ALGUAIRE"
    assert [p.name for p in out.iterdir()] == ["20050101_20050110.parquet"]  # no .part left


def test_empty_window_is_zero_row_parquet_and_not_refetched(tmp_path, monkeypatch):
    monkeypatch.setenv("ROVELLONS_DATA", str(tmp_path))
    calls = []
    monkeypatch.setattr(aemet, "_get", lambda path: calls.append(path) or [])
    monkeypatch.setattr(aemet.era5land, "START", date(2005, 1, 1))
    out = aemet.fetch_daily(date(2005, 1, 10))
    assert pl.read_parquet(out / "20050101_20050110.parquet").height == 0
    aemet.fetch_daily(date(2005, 1, 10))
    assert len(calls) == 1


def _no_network(path):
    raise AssertionError("finished windows must not be requested")


def test_existing_json_windows_are_migrated(tmp_path, monkeypatch):
    monkeypatch.setenv("ROVELLONS_DATA", str(tmp_path))
    monkeypatch.setattr(aemet.era5land, "START", date(2005, 1, 1))
    out = tmp_path / "raw" / "aemet" / "daily"
    out.mkdir(parents=True)
    rows = [
        row("2005-01-01", "TARRAGONA", "0002I", nombre="VANDELLÒS", prec="0,4"),
        row("2005-01-02", "LLEIDA", "9771C"),
    ]
    (out / "20050101_20050115.json").write_text(json.dumps(rows, ensure_ascii=False), "utf-8")
    (out / "20050116_20050130.json").write_text("[]", "utf-8")
    monkeypatch.setattr(aemet, "_get", _no_network)
    aemet.fetch_daily(date(2005, 1, 30))
    assert sorted(p.name for p in out.iterdir()) == [
        "20050101_20050115.parquet",
        "20050116_20050130.parquet",
    ]
    got = pl.read_parquet(out / "20050101_20050115.parquet")
    assert all(dtype == pl.String for dtype in got.schema.values())
    assert got.sort("fecha").to_dicts() == [
        {**r, "nombre": r.get("nombre"), "prec": r.get("prec")} for r in rows
    ]
    assert pl.read_parquet(out / "20050116_20050130.parquet").height == 0


def test_json_with_existing_parquet_is_deleted(tmp_path, monkeypatch):
    monkeypatch.setenv("ROVELLONS_DATA", str(tmp_path))
    monkeypatch.setattr(aemet.era5land, "START", date(2005, 1, 1))
    out = tmp_path / "raw" / "aemet" / "daily"
    out.mkdir(parents=True)
    pl.DataFrame({"fecha": ["2005-01-01"]}).write_parquet(out / "20050101_20050115.parquet")
    (out / "20050101_20050115.json").write_text('[{"fecha": "other"}]', "utf-8")
    monkeypatch.setattr(aemet, "_get", _no_network)
    aemet.fetch_daily(date(2005, 1, 15))
    assert [p.name for p in out.iterdir()] == ["20050101_20050115.parquet"]
    assert pl.read_parquet(out / "20050101_20050115.parquet")["fecha"].to_list() == ["2005-01-01"]


def test_partial_last_window_is_replaced(tmp_path, monkeypatch):
    monkeypatch.setenv("ROVELLONS_DATA", str(tmp_path))
    monkeypatch.setattr(aemet.era5land, "START", date(2005, 1, 1))
    monkeypatch.setattr(aemet, "_get", lambda path: [row("2005-01-01", "GIRONA")])
    out = aemet.fetch_daily(date(2005, 1, 10))
    assert [p.name for p in out.iterdir()] == ["20050101_20050110.parquet"]

    aemet.fetch_daily(date(2005, 1, 20))
    assert sorted(p.name for p in out.iterdir()) == [
        "20050101_20050115.parquet",
        "20050116_20050120.parquet",
    ]


def test_interrupted_run_keeps_finished_windows(tmp_path, monkeypatch):
    monkeypatch.setenv("ROVELLONS_DATA", str(tmp_path))
    monkeypatch.setattr(aemet.era5land, "START", date(2005, 1, 1))
    results = iter([[row("2005-01-01", "GIRONA")], RuntimeError("boom")])

    def fake(path):
        item = next(results)
        if isinstance(item, Exception):
            raise item
        return item

    monkeypatch.setattr(aemet, "_get", fake)
    with pytest.raises(RuntimeError):
        aemet.fetch_daily(date(2005, 1, 20))
    names = sorted(p.name for p in (tmp_path / "raw" / "aemet" / "daily").iterdir())
    assert names == ["20050101_20050115.parquet"]  # no .part left


def test_inventory_written_as_returned(tmp_path, monkeypatch):
    monkeypatch.setenv("ROVELLONS_DATA", str(tmp_path))
    stations = [
        {"indicativo": "0002I", "nombre": "VANDELLÒS", "provincia": "TARRAGONA", "altitud": "32"},
        {"indicativo": "3195", "nombre": "MADRID", "provincia": "MADRID"},
    ]
    paths = []
    monkeypatch.setattr(aemet, "_get", lambda p: paths.append(p) or stations)
    dest = aemet.fetch_inventory()
    assert dest == tmp_path / "raw" / "aemet" / "stations.json"
    assert json.loads(dest.read_text(encoding="utf-8")) == stations
    assert paths == ["/api/valores/climatologicos/inventarioestaciones/todasestaciones"]


def test_fetch_runs_both(tmp_path, monkeypatch):
    monkeypatch.setenv("ROVELLONS_DATA", str(tmp_path))
    monkeypatch.setattr(aemet.era5land, "START", date(2005, 1, 1))
    monkeypatch.setattr(aemet, "_get", lambda path: [])
    out = aemet.fetch(date(2005, 1, 5))
    assert (tmp_path / "raw" / "aemet" / "stations.json").exists()
    assert out == tmp_path / "raw" / "aemet" / "daily"


def test_estado_404_is_empty(monkeypatch, key, no_sleep):
    calls = script(monkeypatch, [step1(404, "No hay datos que satisfagan esos criterios")])
    assert aemet._get("/x") == []
    assert len(calls) == 1
    assert calls[0][1] == {"api_key": SECRET}


def test_429_retries_with_backoff(monkeypatch, key, no_sleep):
    calls = script(
        monkeypatch,
        [
            FakeResponse(429),  # HTTP 429
            step1(429, "Límite de peticiones"),  # JSON estado 429
            step1(200),
            step2([row("2005-01-01", "LLEIDA")]),
        ],
    )
    assert aemet._get("/x") == [row("2005-01-01", "LLEIDA")]
    assert len(calls) == 4
    assert calls[3][0] == "https://opendata.aemet.es/opendata/sh/abc"
    assert calls[3][1] is None  # the key is not sent to the data URL
    assert no_sleep[:2] == [30, 60]
    assert no_sleep[-1] == 1  # courtesy pause after a successful call


def test_429_gives_up_after_three_backoffs(monkeypatch, key, no_sleep):
    script(monkeypatch, [FakeResponse(429)] * 4)
    with pytest.raises(RuntimeError, match="429"):
        aemet._get("/x")
    assert no_sleep == [30, 60, 120]


def test_estado_429_gives_up(monkeypatch, key, no_sleep):
    script(monkeypatch, [step1(429, "Demasiadas")] * 4)
    with pytest.raises(RuntimeError, match="429"):
        aemet._get("/x")
    assert no_sleep == [30, 60, 120]


def test_other_estado_raises_without_key(monkeypatch, key, no_sleep):
    script(monkeypatch, [step1(400, "El rango de fechas no puede ser superior a 15 dias")])
    with pytest.raises(RuntimeError) as e:
        aemet._get("/x")
    assert "400" in str(e.value) and "15 dias" in str(e.value)
    assert SECRET not in str(e.value)


def test_connection_error_retries_and_hides_key(monkeypatch, key, no_sleep):
    leaky = requests.ConnectionError(f"Max retries exceeded with url: /x?api_key={SECRET}")
    script(monkeypatch, [leaky, leaky, step1(404)])
    assert aemet._get("/x") == []
    assert no_sleep[:2] == [30, 60]

    script(monkeypatch, [leaky] * 4)
    with pytest.raises(RuntimeError) as e:
        aemet._get("/x")
    assert SECRET not in str(e.value)
    assert e.value.__cause__ is None and e.value.__suppress_context__


def test_http_error_status_raises_without_key(monkeypatch, key, no_sleep):
    script(monkeypatch, [FakeResponse(500)])
    with pytest.raises(RuntimeError) as e:
        aemet._get("/x")
    assert "500" in str(e.value) and SECRET not in str(e.value)


def test_latin1_payload(monkeypatch, key, no_sleep):
    rows = [
        {"indicativo": "9771C", "nombre": "ALGUAIRE", "provincia": "LLEIDA"},
        {"indicativo": "1", "nombre": "Montseny, Turó de l'Home", "provincia": "BARCELONA"},
        {"indicativo": "0002I", "nombre": "VANDELLÒS", "provincia": "TARRAGONA"},
    ]
    script(monkeypatch, [step1(200), step2(rows)])
    got = aemet._get("/x")
    assert got[1]["nombre"] == "Montseny, Turó de l'Home"
    assert got[2]["nombre"] == "VANDELLÒS"


def test_missing_key_exits(monkeypatch):
    monkeypatch.delenv("AEMET_API_KEY", raising=False)
    with pytest.raises(SystemExit, match=r"\.env\.example"):
        aemet._key()
    monkeypatch.setenv("AEMET_API_KEY", "")
    with pytest.raises(SystemExit):
        aemet._key()
