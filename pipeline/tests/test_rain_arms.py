"""Weekly rain features of the H10 arms (same definitions as the weekly table)."""

from datetime import date, timedelta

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

    from rovellons import frozen, paths, terrain

    rng = np.random.default_rng(3)
    names = [f"S{i}" for i in range(N_STATIONS)]
    st = pl.DataFrame(
        {
            "network": ["xema"] * N_STATIONS,
            "station": names,
            "lat": 41.62 + 0.03 * np.arange(N_STATIONS),
            "lon": 1.75 + 0.02 * np.arange(N_STATIONS),
            "altitude_m": 300.0 + 120.0 * np.arange(N_STATIONS),
        }
    )
    monkeypatch.setattr(terrain, "stations", lambda: st)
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


def test_chunked_build_equals_single_build(xema_root):
    rain_arms.build_xema(_day(120), stations=xema_root)
    single = _rain()
    rain_arms.build_xema(_day(120), stations=xema_root, chunk_days=25)
    np.testing.assert_allclose(_rain(), single, atol=1e-6)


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
