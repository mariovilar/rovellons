"""Weekly rain features of the H10 arms (same definitions as the weekly table)."""

from datetime import UTC, date, datetime, timedelta

import numpy as np
import polars as pl
import pytest

from rovellons import rain_arms


def test_rain_features_on_a_known_series():
    start = date(2000, 8, 1)
    days = [start + timedelta(days=i) for i in range(120)]
    rain = np.zeros((len(days), 1))
    for i, d in enumerate(days):
        if d.month == 10 and d.day <= 3:
            rain[i] = 10.0  # 1–3 October
        if d == date(2000, 9, 15):
            rain[i] = 0.5  # below the 1 mm wet-day threshold
    week = date(2000, 10, 9)  # Monday; cutoff Sunday 8 October
    out = rain_arms.rain_features(days, rain, [week])
    assert out["p_28d"][0, 0] == pytest.approx(30.5)  # 11 Sep – 8 Oct includes 15 Sep
    assert out["wet_28d"][0, 0] == 3
    assert out["p_season"][0, 0] == pytest.approx(30.5)
    assert out["p_oct"][0, 0] == pytest.approx(30.0)


def test_rain_features_need_the_first_august():
    days = [date(2000, 9, 1) + timedelta(days=i) for i in range(60)]
    with pytest.raises(ValueError):
        rain_arms.rain_features(days, np.zeros((60, 1)), [date(2000, 10, 9)])


def test_rain_features_refuse_gaps_and_missing_rain():
    days = [date(2000, 8, 1) + timedelta(days=i) for i in range(90)]
    week = date(2000, 10, 9)
    with pytest.raises(ValueError, match="consecutive"):
        rain_arms.rain_features(days[:40] + days[41:], np.ones((89, 1)), [week])
    rain = np.ones((90, 1))
    rain[60] = np.nan  # 30 September, inside the 28-day window
    with pytest.raises(ValueError, match="missing"):
        rain_arms.rain_features(days, rain, [week])


def test_era5_at_allows_sites_sharing_a_point(monkeypatch):
    from rovellons.ingest import era5land

    days = [date(2000, 1, 1), date(2000, 1, 2)]
    daily = pl.DataFrame(
        {
            "point_id": [1, 1, 2, 2],
            "lat": [41.0, 41.0, 42.0, 42.0],
            "lon": [1.0, 1.0, 2.0, 2.0],
            "date": days * 2,
            "p_mm": [1.0, 2.0, 3.0, 4.0],
        }
    )
    monkeypatch.setattr(era5land, "load_daily", lambda: (daily, None))
    out = rain_arms.era5_at(np.array([41.0, 41.01, 42.0]), np.array([1.0, 1.01, 2.0]), days)
    assert out.tolist() == [[1.0, 1.0, 3.0], [2.0, 2.0, 4.0]]


# --- XEMA rain on a frozen station list (ADR-0021, ADR-0022) -------------------------------

START = date(1996, 8, 1)
N_STATIONS, N_CELLS = 5, 10


def _day(n: int) -> date:
    """Day ``n`` (1-based) of the synthetic period, which starts on the first XEMA day."""
    return START + timedelta(days=n - 1)


@pytest.fixture
def xema_root(frozen_dir, monkeypatch):
    """5 stations, 120 days of rain, 10 frozen cells, in a synthetic data root and frozen dir."""
    import h3

    from rovellons import frozen, paths

    rng = np.random.default_rng(3)
    names = [f"S{i}" for i in range(N_STATIONS)]
    # The XEMA inventory only: a rebuild root has no raw/aemet/stations.json (ADR-0022).
    pl.DataFrame(
        {
            "codi_estacio": names,
            "latitud": (41.62 + 0.03 * np.arange(N_STATIONS)).tolist(),
            "longitud": (1.75 + 0.02 * np.arange(N_STATIONS)).tolist(),
            "altitud": (300.0 + 120.0 * np.arange(N_STATIONS)).tolist(),
        }
    ).write_parquet(paths.raw("xema") / "stations.parquet")
    rows = []
    for n in range(1, 121):
        for s in names:
            rain = float(rng.gamma(0.6, 6.0)) * (rng.random() < 0.5)
            rows.append((s, _day(n), rain))
    obs = pl.DataFrame(rows, schema=["codi_estacio", "data_lectura", "valor"], orient="row")
    obs.with_columns(
        pl.lit("1300").alias("codi_variable"),
        pl.lit("mm").alias("unitat"),
        pl.lit(None, dtype=pl.String).alias("hora_tu"),
        pl.lit(None, dtype=pl.String).alias("estat"),
    ).write_parquet(paths.raw("xema") / "daily_1300.parquet")

    ids = [h3.latlng_to_cell(41.60 + 0.03 * i, 1.74 + 0.02 * i, 7) for i in range(N_CELLS)]
    cell = pl.Series("cell", [h3.str_to_int(i) for i in ids], dtype=pl.UInt64)
    pl.DataFrame(
        {
            "cell": cell,
            "cell_lat": [h3.cell_to_latlng(i)[0] for i in ids],
            "cell_lon": [h3.cell_to_latlng(i)[1] for i in ids],
        }
    ).write_parquet(paths.processed() / "h3r7_cell_point.parquet")
    pl.DataFrame({"cell": cell, "elev_mean_m": 250.0 + 90.0 * np.arange(N_CELLS)}).write_parquet(
        paths.processed() / "h3r7_elevation.parquet"
    )
    frozen._write("xema_stations", names)
    frozen._write("armb_calibration", {"variant": "x", "n_event": 3.0, "n_amount": 4.0})
    frozen.write_cells(
        pl.DataFrame(
            {
                "cell": cell,
                "clim_tmax": np.full(N_CELLS, 20.0),
                "forest_share": np.full(N_CELLS, 0.5),
            }
        )
    )
    monkeypatch.setattr(rain_arms, "FROZEN_END", _day(50))
    return names


def test_listed_inputs_need_no_aemet_inventory(xema_root):
    """A rebuild root has no raw/aemet/stations.json; the listed XEMA inputs do not read it."""
    from rovellons import paths

    assert not (paths.raw("aemet") / "stations.json").exists()
    days, P, st = rain_arms._listed_inputs(xema_root[:3], (START, _day(120)))
    assert st["station"].to_list() == xema_root[:3]
    assert set(st["network"]) == {"xema"}
    assert P.shape == (len(days), 3)


def test_stations_keep_the_xema_rows_then_the_aemet_rows(xema_root):
    """``terrain.stations`` is unchanged: the XEMA rows, then the Catalan AEMET ones."""
    import json

    from rovellons import paths, terrain

    inventory = [
        {"provincia": "GIRONA", "indicativo": "A1", "latitud": "414500N", "longitud": "024900E",
         "altitud": "120"},
        {"provincia": "MADRID", "indicativo": "M1", "latitud": "402500N", "longitud": "034100W",
         "altitud": "650"},
    ]  # fmt: skip
    (paths.raw("aemet") / "stations.json").write_text(json.dumps(inventory), encoding="utf-8")
    out = terrain.stations()
    assert out.columns == ["network", "station", "lat", "lon", "altitude_m"]
    assert out["network"].to_list() == ["xema"] * N_STATIONS + ["aemet"]
    assert out["station"].to_list() == [*xema_root, "A1"]
    aemet_row = out.filter(pl.col("network") == "aemet").row(0)
    assert aemet_row[:2] == ("aemet", "A1")
    assert aemet_row[2:] == pytest.approx((41.75, 2 + 49 / 60, 120.0))
    assert terrain.xema_stations().equals(out.filter(pl.col("network") == "xema"))
    assert out.schema == pl.Schema(
        {
            "network": pl.String,
            "station": pl.String,
            "lat": pl.Float64,
            "lon": pl.Float64,
            "altitude_m": pl.Float64,
        }
    )


def _rain() -> np.ndarray:
    import xarray as xr

    from rovellons import paths

    with xr.open_dataset(paths.processed() / "rain_xema.nc", engine="h5netcdf") as ds:
        return ds["p_mm"].values


def test_extend_equals_full_build(xema_root):
    from rovellons import paths

    rain_arms.build_xema(_day(90), stations=xema_root)
    out = rain_arms.extend_xema(_day(120))
    extended = _rain()
    (paths.processed() / "rain_xema.nc").unlink()
    rain_arms.build_xema(_day(120), stations=xema_root)
    full = _rain()
    assert full.shape == (120, N_CELLS) and (full > 0).any()
    np.testing.assert_allclose(extended, full, atol=1e-6)
    assert out == {"first_recomputed": _day(61), "last_day": _day(120), "days_added": 30}


def test_extend_with_nothing_to_add_keeps_the_file(xema_root):
    rain_arms.build_xema(_day(120), stations=xema_root)
    before = _rain()
    out = rain_arms.extend_xema(_day(100))  # an earlier end never shortens the file
    assert out == {"first_recomputed": _day(91), "last_day": _day(120), "days_added": 0}
    np.testing.assert_allclose(_rain(), before, atol=1e-6)


def test_extend_uses_frozen_params_and_cells(xema_root):
    import json

    import xarray as xr

    from rovellons import frozen, paths

    rain_arms.build_xema(_day(90), stations=xema_root)  # no h10_armb_calibration.json exists
    rain_arms.extend_xema(_day(100))
    with xr.open_dataset(paths.processed() / "rain_xema.nc", engine="h5netcdf") as ds:
        assert json.loads(ds.attrs["params"]) == frozen.armb_params().__dict__
        assert ds["cell"].values.tolist() == frozen.cells()["cell"].to_list()


def test_frozen_cell_without_coordinates_is_an_error(xema_root):
    from rovellons import paths

    cp = paths.processed() / "h3r7_cell_point.parquet"
    pl.read_parquet(cp).head(N_CELLS - 2).write_parquet(cp)
    with pytest.raises(ValueError, match="2 frozen cells"):
        rain_arms.build_xema(_day(90), stations=xema_root)


def test_extend_does_not_need_every_frozen_cell_in_the_cell_point_file(xema_root):
    """``extend_xema`` places the frozen cells at their H3 centres itself (the coordinates
    ``table.build`` writes): a cell → point file without a frozen buffer cell, or no file, gives
    the same rain (ADR-0023 open point 2)."""
    from rovellons import paths

    rain_arms.build_xema(_day(90), stations=xema_root)
    rain_arms.extend_xema(_day(120))
    expected = _rain().copy()
    cp = paths.processed() / "h3r7_cell_point.parquet"
    full_map = pl.read_parquet(cp)
    for drop in ("one cell", "the file"):
        full_map.write_parquet(cp)  # build_xema still reads the file (research path)
        rain_arms.build_xema(_day(90), stations=xema_root)
        if drop == "one cell":
            full_map.slice(1).write_parquet(cp)
        else:
            cp.unlink()
        rain_arms.extend_xema(_day(120))
        assert np.array_equal(_rain(), expected), drop


def test_chunked_build_equals_single_build(xema_root):
    rain_arms.build_xema(_day(120), stations=xema_root)
    single = _rain()
    rain_arms.build_xema(_day(120), stations=xema_root, chunk_days=25)
    np.testing.assert_allclose(_rain(), single, atol=1e-6)


def test_cells_per_call_do_not_change_the_output(xema_root):
    """Each cell is interpolated alone: any block size gives bit-identical rain [INF]."""
    rain_arms.build_xema(_day(120), stations=xema_root)
    default = _rain()
    assert default.shape[1] > 2
    for block in (1, 2, default.shape[1] - 1):
        rain_arms.build_xema(_day(120), stations=xema_root, cell_chunk=block, chunk_days=40)
        assert np.array_equal(_rain(), default), block


def test_extend_cells_per_call_do_not_change_the_output(xema_root, monkeypatch):
    """The frozen-station path interpolates ``FROZEN_CELL_CHUNK`` cells per call; any value gives
    bit-identical rain [INF]."""
    rain_arms.build_xema(_day(90), stations=xema_root)
    base = _rain().copy()
    outputs = {}
    for block in (1, 2, 10_000):
        monkeypatch.setattr(rain_arms, "FROZEN_CELL_CHUNK", block)
        rain_arms.build_xema(_day(90), stations=xema_root)
        assert np.array_equal(_rain(), base), block
        rain_arms.extend_xema(_day(120))
        outputs[block] = _rain().copy()
    assert outputs[1].shape[0] == 120
    assert np.array_equal(outputs[1], outputs[2])
    assert np.array_equal(outputs[1], outputs[10_000])


def test_frozen_station_paths_use_the_frozen_cell_chunk(xema_root, monkeypatch):
    seen = []
    original = rain_arms._interpolate

    def spy(*args, **kwargs):
        seen.append(kwargs.get("cell_chunk"))
        return original(*args, **kwargs)

    monkeypatch.setattr(rain_arms, "_interpolate", spy)
    rain_arms.build_xema(_day(90), stations=xema_root)
    rain_arms.extend_xema(_day(100))
    assert seen == [rain_arms.FROZEN_CELL_CHUNK] * 2
    assert rain_arms.FROZEN_CELL_CHUNK == 500 < rain_arms.CHUNK
    seen.clear()
    rain_arms.build_xema(_day(90), stations=xema_root, cell_chunk=7)
    assert seen == [7]


def test_research_paths_keep_the_default_chunk(xema_root, monkeypatch):
    """``build_xema(stations=None)`` and ``interpolate_cells`` do not take the frozen chunk."""
    import json

    from rovellons import h10, paths

    chosen = {"variant": "y", "n_event": 2.0, "n_amount": 3.0}
    (paths.processed() / "h10_armb_calibration.json").write_text(json.dumps({"chosen": chosen}))
    monkeypatch.setattr(h10, "MIN_DAYS", 100)
    seen = []
    original = rain_arms._interpolate

    def spy(*args, **kwargs):
        seen.append(kwargs.get("cell_chunk"))
        return original(*args, **kwargs)

    monkeypatch.setattr(rain_arms, "_interpolate", spy)
    rain_arms.build_xema(_day(120))
    assert seen == [None]  # _interpolate then uses CHUNK
    assert rain_arms.CHUNK == 1500 and rain_arms.FROZEN_CELL_CHUNK != rain_arms.CHUNK
    seen.clear()
    monkeypatch.setattr(rain_arms, "_cells", lambda: (None, np.zeros((1, 2)), np.zeros(1)))
    monkeypatch.setattr(
        rain_arms, "_station_inputs", lambda networks, period=None: ([], np.zeros((0, 1)), None)
    )
    monkeypatch.setattr(rain_arms, "calibrated_params", lambda: None)
    monkeypatch.setattr(
        rain_arms, "_interpolate", lambda *a, **kw: seen.append(kw.get("cell_chunk"))
    )
    rain_arms.interpolate_cells(("xema",))
    assert seen == [None]


def test_last_complete_day_ignores_thin_days(xema_root):
    from rovellons import paths

    path = paths.raw("xema") / "daily_1300.parquet"
    thin = (pl.col("data_lectura") > _day(100)) & pl.col("codi_estacio").is_in(["S3", "S4"])
    pl.read_parquet(path).filter(~thin & (pl.col("data_lectura") <= _day(103))).write_parquet(path)
    assert rain_arms.last_complete_day() == _day(100)


def test_last_complete_day_is_frozen_end_when_the_next_day_is_thin(xema_root):
    from rovellons import paths

    path = paths.raw("xema") / "daily_1300.parquet"
    thin = (pl.col("data_lectura") == _day(51)) & pl.col("codi_estacio").is_in(["S1", "S2", "S3"])
    pl.read_parquet(path).filter(~thin).write_parquet(path)
    assert rain_arms.last_complete_day() == _day(50)


def test_last_complete_day_counts_only_active_stations(xema_root, monkeypatch):
    from rovellons import paths

    # S3 and S4 stop after day 10: inactive from day 31 on (20 active days), so the 3 of 5 that
    # report are all the active ones, not 60% of them.
    monkeypatch.setattr(rain_arms, "ACTIVE_DAYS", 20)
    path = paths.raw("xema") / "daily_1300.parquet"
    gone = pl.col("codi_estacio").is_in(["S3", "S4"]) & (pl.col("data_lectura") > _day(10))
    pl.read_parquet(path).filter(~gone).write_parquet(path)
    assert rain_arms.last_complete_day() == _day(120)


def test_last_complete_day_never_passes_the_raw_data(xema_root):
    from rovellons import paths

    path = paths.raw("xema") / "daily_1300.parquet"
    pl.read_parquet(path).filter(pl.col("data_lectura") <= _day(100)).write_parquet(path)
    # Days after 100 are absent, not thin; even a share of 0 must not reach them.
    assert rain_arms.last_complete_day() == _day(100)
    assert rain_arms.last_complete_day(min_share=0.0) == _day(100)


def test_build_xema_default_rule_uses_calibrated_params_on_frozen_cells(xema_root, monkeypatch):
    import json

    import xarray as xr

    from rovellons import frozen, h10, paths

    chosen = {"variant": "y", "n_event": 2.0, "n_amount": 3.0}
    (paths.processed() / "h10_armb_calibration.json").write_text(json.dumps({"chosen": chosen}))
    monkeypatch.setattr(h10, "MIN_DAYS", 100)  # S4 has fewer valid days and is dropped
    path = paths.raw("xema") / "daily_1300.parquet"
    pl.read_parquet(path).filter(
        (pl.col("codi_estacio") != "S4") | (pl.col("data_lectura") <= _day(60))
    ).write_parquet(path)

    rain_arms.build_xema(_day(120))
    days, P, st = rain_arms._listed_inputs(xema_root[:4], (START, _day(120)))
    _, cxy, cz = rain_arms._frozen_cell_inputs()
    calibrated = rain_arms.calibrated_params()
    assert calibrated != frozen.armb_params()
    expected = rain_arms._interpolate(P, st, cxy, cz, calibrated)
    np.testing.assert_allclose(_rain(), expected, atol=1e-6)
    other = rain_arms._interpolate(P, st, cxy, cz, frozen.armb_params())
    assert not np.allclose(_rain(), other, atol=1e-6)
    with xr.open_dataset(paths.processed() / "rain_xema.nc", engine="h5netcdf") as ds:
        assert json.loads(ds.attrs["params"]) == calibrated.__dict__
        assert ds["cell"].values.tolist() == frozen.cells()["cell"].to_list()


# --- holes of the daily mirror filled from the sub-daily data (Task 13) ---------------------


def _shape_mirror(holes=(61, 62), thin=(71, 72), last=72) -> pl.DataFrame:
    """Empty the ``holes`` days, thin the ``thin`` days (S0 only) and cut after ``last``.
    Returns the mirror as it was before."""
    from rovellons import paths

    path = paths.raw("xema") / "daily_1300.parquet"
    full = pl.read_parquet(path)
    day = pl.col("data_lectura")
    gone = (
        day.is_in([_day(n) for n in holes])
        | (day.is_in([_day(n) for n in thin]) & (pl.col("codi_estacio") != "S0"))
        | (day > _day(last))
    )
    full.filter(~gone).write_parquet(path)
    return full


def _subdaily_api(monkeypatch, full: pl.DataFrame, bump: dict[int, float] | None = None):
    """Patch ``_get_json``: each station's readings of a day add up to the mirror's original
    value (plus ``bump[n]`` mm on day ``n``)."""
    from rovellons.ingest import xema

    extra = {_day(n): mm for n, mm in (bump or {}).items()}

    def fake(dataset, params):
        assert dataset == xema.SUBDAILY and "codi_variable='35'" in params["$where"]
        day = date.fromisoformat(params["$where"].split("data_lectura >= '")[1][:10])
        rows = []
        for station, value in (
            full.filter(pl.col("data_lectura") == day).select("codi_estacio", "valor").rows()
        ):
            for i in range(48):
                stamp = datetime(day.year, day.month, day.day) + timedelta(minutes=30 * i)
                rows.append(
                    {
                        "codi_estacio": station,
                        "codi_variable": "35",
                        "data_lectura": stamp.strftime("%Y-%m-%dT%H:%M:%S.000"),
                        "valor_lectura": str((value + extra.get(day, 0.0)) / 48),
                        "codi_estat": "V",
                        "codi_base": "SH",
                    }
                )
        return rows

    monkeypatch.setattr(xema, "_get_json", fake)


def _write_subdaily(rows: list[tuple[str, date, float]]) -> None:
    from rovellons import paths

    pl.DataFrame(
        {
            "station": [r[0] for r in rows],
            "date": [r[1] for r in rows],
            "p_mm": [r[2] for r in rows],
            "n_readings": [48] * len(rows),
            "retrieved": [datetime(2026, 11, 13, tzinfo=UTC)] * len(rows),
        }
    ).write_parquet(paths.raw("xema") / "subdaily_1300.parquet")


def test_station_rain_prefers_the_mirror(xema_root):
    from rovellons import paths

    path = paths.raw("xema") / "daily_1300.parquet"
    mirror = pl.read_parquet(path)
    drop = (
        (pl.col("codi_estacio") == "S0") & pl.col("data_lectura").is_in([_day(40), _day(80)])
    ) | ((pl.col("codi_estacio") == "S2") & (pl.col("data_lectura") == _day(80)))
    mirror.filter(~drop).write_parquet(path)
    kept = mirror.filter((pl.col("codi_estacio") == "S1") & (pl.col("data_lectura") == _day(80)))
    _write_subdaily(
        [
            ("S0", _day(40), 7.0),  # on or before FROZEN_END (day 50): never filled
            ("S0", _day(80), 8.0),  # missing in the mirror, after FROZEN_END: filled
            ("S1", _day(80), 99.0),  # in both: the mirror wins
            ("S2", _day(50), 5.0),  # FROZEN_END itself is not filled either
        ]
    )
    out = rain_arms.station_rain()
    assert out.columns == ["station", "date", "p_mm", "source"]
    assert out.select("station", "date").is_duplicated().sum() == 0

    def row(station, n):
        return out.filter((pl.col("station") == station) & (pl.col("date") == _day(n))).rows()

    assert row("S0", 40) == []
    assert row("S0", 80) == [("S0", _day(80), 8.0, "subdaily")]
    assert row("S1", 80) == [("S1", _day(80), kept["valor"][0], "daily")]
    assert row("S2", 50)[0][3] == "daily"
    assert row("S3", 10)[0][3] == "daily"


def test_station_rain_without_a_subdaily_file_is_the_mirror(xema_root):
    out = rain_arms.station_rain()
    assert out["source"].unique().to_list() == ["daily"]
    assert out.height == 120 * N_STATIONS


def test_holes_ignore_the_thin_tail(xema_root):
    _shape_mirror()
    assert rain_arms.holes() == [_day(61), _day(62)]
    assert rain_arms.last_complete_day() == _day(60)


def test_fill_holes_makes_the_days_complete(xema_root, monkeypatch):
    full = _shape_mirror()
    _subdaily_api(monkeypatch, full)
    out = rain_arms.fill_holes()
    assert out["holes"] == [_day(61), _day(62)]
    assert out["filled"] == [_day(61), _day(62)]
    assert out["check"] == {
        "day": _day(60),
        "stations": N_STATIONS,
        "share_within_tol": 1.0,
        "ok": True,
    }
    assert rain_arms.last_complete_day() == _day(70)
    assert rain_arms.holes() == []
    filled = rain_arms.station_rain().filter(pl.col("date") == _day(61)).sort("station")
    want = full.filter(pl.col("data_lectura") == _day(61)).sort("codi_estacio")
    assert filled["source"].unique().to_list() == ["subdaily"]
    np.testing.assert_allclose(filled["p_mm"].to_numpy(), want["valor"].to_numpy(), atol=1e-9)


def test_fill_holes_without_holes_fetches_nothing(xema_root, monkeypatch):
    from rovellons.ingest import xema

    def refuse(dataset, params):
        raise AssertionError("no fetch expected")

    monkeypatch.setattr(xema, "_get_json", refuse)
    assert rain_arms.fill_holes() == {"holes": [], "filled": [], "check": None}


def test_fill_holes_refuses_a_failed_check(xema_root, monkeypatch):
    from rovellons import paths

    full = _shape_mirror()
    _subdaily_api(monkeypatch, full, bump={60: 5.0})  # the reference day is 5 mm too high
    with pytest.raises(rain_arms.FillMismatch, match=r"1996-09-29.*5 stations.*share"):
        rain_arms.fill_holes()
    assert rain_arms.last_complete_day() == _day(60)
    assert rain_arms.holes() == [_day(61), _day(62)]
    sub = pl.read_parquet(paths.raw("xema") / "subdaily_1300.parquet")
    assert sub["date"].unique().to_list() == [_day(60)]  # no day of the holes is kept


def test_extend_records_subdaily_days(xema_root, monkeypatch):
    import json

    import xarray as xr

    from rovellons import paths

    rain_arms.build_xema(_day(60), stations=xema_root)
    full = _shape_mirror()
    _subdaily_api(monkeypatch, full)
    rain_arms.fill_holes()
    rain_arms.extend_xema(rain_arms.last_complete_day())
    with xr.open_dataset(paths.processed() / "rain_xema.nc", engine="h5netcdf") as ds:
        assert ds["date"].size == 70
        assert json.loads(ds.attrs["subdaily_days"]) == [
            _day(61).isoformat(),
            _day(62).isoformat(),
        ]
    # the filled days equal a build from the mirror before it was holed
    extended = _rain()
    full.write_parquet(paths.raw("xema") / "daily_1300.parquet")
    (paths.processed() / "rain_xema.nc").unlink()
    rain_arms.build_xema(_day(70), stations=xema_root)
    np.testing.assert_allclose(extended, _rain(), atol=1e-4)
    assert (extended[60:62] > 0).any()
