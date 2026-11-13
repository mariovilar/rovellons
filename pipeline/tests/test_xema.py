"""XEMA open-data ingestion: paging, parsing and files, with the network patched out."""

import json
from datetime import date, datetime, timedelta

import polars as pl
import pytest
import requests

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


def _seed_daily(out, rows):
    out.mkdir(parents=True)
    for code in xema.VARIABLES:
        xema._daily_page([daily_row("VK", code, d, v) for d, v in rows]).write_parquet(
            out / f"daily_{code}.parquet"
        )


def test_fetch_since_replaces_only_new_dates(tmp_path, monkeypatch):
    monkeypatch.setenv("ROVELLONS_DATA", str(tmp_path))
    out = tmp_path / "raw" / "xema"
    _seed_daily(out, [("2026-10-01", "1.0"), ("2026-10-02", "2.0"), ("2026-10-03", "3.0")])
    seen = []

    def fake(dataset, params):
        seen.append(params["$where"])
        code = params["$where"].split("'")[1]
        if params["$offset"]:
            return []
        return [
            daily_row("VK", code, "2026-10-03", "30.0"),
            daily_row("VK", code, "2026-10-05", "50.0"),
        ]

    monkeypatch.setattr(xema, "_get_json", fake)
    assert xema.fetch_since(date(2026, 10, 3)) == out
    assert all("data_lectura >= '2026-10-03T00:00:00.000'" in w for w in seen)
    df = pl.read_parquet(out / "daily_1300.parquet")
    assert df["data_lectura"].dt.day().to_list() == [1, 2, 3, 5]
    assert df["valor"].to_list() == [1.0, 2.0, 30.0, 50.0]
    manifest = json.loads((out / "manifest.json").read_text())
    assert manifest["variables"]["1001"] == {"rows": 4, "max_date": "2026-10-05"}
    assert not list(out.glob("*.part"))


def test_fetch_since_failure_changes_nothing(tmp_path, monkeypatch):
    monkeypatch.setenv("ROVELLONS_DATA", str(tmp_path))
    out = tmp_path / "raw" / "xema"
    _seed_daily(out, [("2026-10-01", "1.0")])
    before = {p.name: p.read_bytes() for p in out.glob("*.parquet")}

    def fake(dataset, params):
        if "'1002'" in params["$where"]:
            raise OSError("down")
        return [daily_row("VK", params["$where"].split("'")[1], "2026-10-02", "2.0")]

    monkeypatch.setattr(xema, "_get_json", fake)
    with pytest.raises(OSError):
        xema.fetch_since(date(2026, 10, 2))
    assert {p.name: p.read_bytes() for p in out.glob("*.parquet")} == before


# --- sub-daily rain (nzvn-apee, variable 35) ------------------------------------------------


def _readings(station, day, n=48, value=0.5, estat="V", base="SH"):
    t0 = datetime(day.year, day.month, day.day)
    return [
        {
            "codi_estacio": station,
            "data_lectura": t0 + timedelta(minutes=30 * i),
            "valor_lectura": value,
            "codi_estat": estat,
            "codi_base": base,
        }
        for i in range(n)
    ]


def test_subdaily_day_totals_sums_the_utc_day():
    d = date(2026, 10, 25)
    rows = _readings("VK", d) + _readings("VK", date(2026, 10, 26), n=1, value=9.0)
    out = xema.subdaily_day_totals(pl.DataFrame(rows))
    assert out.columns == ["station", "date", "p_mm", "n_readings"]
    assert out.rows() == [("VK", d, 24.0, 48)]  # D+1 has 1 of 48 readings


def test_subdaily_day_totals_drops_incomplete_and_invalid():
    d = date(2026, 10, 25)
    invalid = _readings("B", d)
    invalid[3]["codi_estat"] = "N"
    rows = _readings("A", d, n=47) + invalid + _readings("C", d) + _readings("H", d, 24, base="HO")
    rows += _readings("X", d, 48, base="XX")
    out = xema.subdaily_day_totals(pl.DataFrame(rows))
    assert sorted(out["station"].to_list()) == ["C", "H"]
    assert out.filter(pl.col("station") == "H")["n_readings"].to_list() == [24]


def _subdaily_api(monkeypatch, per_day, calls=None):
    """Patch ``_get_json``: 48 readings of ``per_day[day]`` mm / 48 for station ``S``."""

    def fake(dataset, params):
        assert dataset == xema.SUBDAILY
        where = params["$where"]
        assert "codi_variable='35'" in where
        day = date.fromisoformat(where.split("data_lectura >= '")[1][:10])
        assert f"data_lectura < '{(day + timedelta(days=1)).isoformat()}T00:00:00.000'" in where
        if calls is not None:
            calls.append(day)
        if day not in per_day:
            raise requests.ConnectionError("down")
        return [
            {
                "codi_estacio": "S",
                "codi_variable": "35",
                "data_lectura": r["data_lectura"].strftime("%Y-%m-%dT%H:%M:%S.000"),
                "valor_lectura": str(r["valor_lectura"]),
                "codi_estat": "V",
                "codi_base": "SH",
            }
            for r in _readings("S", day, value=per_day[day] / 48)
        ]

    monkeypatch.setattr(xema, "_get_json", fake)


def test_fetch_subdaily_rain_replaces_days_and_writes_manifest(tmp_path, monkeypatch):
    monkeypatch.setenv("ROVELLONS_DATA", str(tmp_path))
    d1, d2 = date(2026, 10, 25), date(2026, 10, 26)
    calls = []
    _subdaily_api(monkeypatch, {d1: 2.4, d2: 4.8}, calls)
    xema.fetch_subdaily_rain([d1, d2])
    dest = xema.fetch_subdaily_rain([d2])
    assert calls == [d1, d2, d2]
    got = pl.read_parquet(dest).sort("date")
    assert got["date"].to_list() == [d1, d2]
    assert got["p_mm"].to_list() == pytest.approx([2.4, 4.8])
    assert {"station", "date", "p_mm", "n_readings", "retrieved"} == set(got.columns)
    sub = json.loads((dest.parent / "manifest.json").read_text())["subdaily"]
    assert sub == {"dataset": xema.SUBDAILY, "rows": 2, "days": 2}


def test_fetch_subdaily_rain_fails_whole(tmp_path, monkeypatch):
    monkeypatch.setenv("ROVELLONS_DATA", str(tmp_path))
    d1, d2 = date(2026, 10, 25), date(2026, 10, 26)
    _subdaily_api(monkeypatch, {d1: 2.4, d2: 4.8})
    dest = xema.fetch_subdaily_rain([d1])
    before = dest.read_bytes()
    _subdaily_api(monkeypatch, {d1: 9.9})  # d2 fails
    with pytest.raises(requests.ConnectionError):
        xema.fetch_subdaily_rain([d1, d2])
    assert dest.read_bytes() == before


def test_daily_refresh_keeps_the_subdaily_manifest_entry(tmp_path, monkeypatch):
    monkeypatch.setenv("ROVELLONS_DATA", str(tmp_path))
    out = tmp_path / "raw" / "xema"
    out.mkdir(parents=True)
    xema._write_manifest(out, {})
    manifest = json.loads((out / "manifest.json").read_text())
    manifest["subdaily"] = {"dataset": xema.SUBDAILY, "rows": 1, "days": 1}
    (out / "manifest.json").write_text(json.dumps(manifest))
    xema._write_manifest(out, {})
    assert json.loads((out / "manifest.json").read_text())["subdaily"]["rows"] == 1
