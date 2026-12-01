"""Forecast rows, M2 predictions, term contributions and pushes (ADR-0021, ADR-0022)."""

from datetime import date, timedelta

import h3
import numpy as np
import polars as pl
import pytest
import xarray as xr
from pygam import LogisticGAM, l, s

from rovellons import forecast, frozen, grid, m2, models, paths, rain_arms, weather
from rovellons.ingest import era5land

pytestmark = pytest.mark.filterwarnings("ignore:Bitwise inversion:DeprecationWarning:pygam")

CELLS = sorted(h3.str_to_int(h3.latlng_to_cell(41.0 + 0.05 * i, 1.5, 7)) for i in range(6))
EXTRA = h3.str_to_int(h3.latlng_to_cell(41.5, 1.9, 7))  # in the table and the map, not frozen
POINTS = {1: (41.1, 1.5), 2: (41.2, 1.5)}
WEATHER = (date(2026, 7, 1), date(2026, 11, 15))
TABLE_WEEKS = (date(2026, 9, 7), date(2026, 11, 9))
FIRST = date(2026, 9, 7)


# --- a small fitted M2 --------------------------------------------------------------------


def _model_rows(n: int, seed: int, first_week: date) -> pl.DataFrame:
    rng = np.random.default_rng(seed)
    weeks = [first_week + timedelta(weeks=int(i)) for i in rng.integers(0, 14, n)]
    tmax = rng.normal(18, 4, n)
    k = rng.binomial(3, 1 / (1 + np.exp(-(tmax - 18) / 4 + 1.5)))
    return pl.DataFrame(
        {
            "cell": pl.Series(rng.choice(CELLS, n), dtype=pl.UInt64),
            "week_start": weeks,
            "tmax_14d": tmax,
            "tmin_14d": tmax - 8 + rng.normal(0, 1, n),
            "clim_tmax": rng.normal(20, 2, n),
            "p_28d": rng.gamma(2, 20, n),
            "p_oct": rng.gamma(2, 30, n),
            "pres": k > 0,
            "n_pres_obsdays": k.astype("uint32"),
            "n_bg_obsdays": np.full(n, 3, dtype="uint32"),
        }
    )


@pytest.fixture(scope="module")
def model() -> frozen.FrozenM2:
    gam, _ = frozen.fit_m2(_model_rows(300, 1, date(2020, 9, 7)))
    return frozen.FrozenM2(gam, list(frozen.SMOOTH), frozen.LAMS, {})


@pytest.fixture(scope="module")
def new_rows() -> pl.DataFrame:
    """Rows of a later season, weeks September to December (October rain active)."""
    return _model_rows(60, 2, date(2021, 9, 6)).sort("week_start", "cell")


# --- a synthetic data root for ``rows`` -----------------------------------------------------


def _write_rain(last_day: date, first_day: date = WEATHER[0], cells: list[int] = CELLS) -> None:
    days = pl.date_range(first_day, last_day, "1d", eager=True).to_numpy()
    rng = np.random.default_rng(3)
    p = rng.gamma(0.5, 4.0, (len(days), len(cells))).astype("float32")
    ds = xr.Dataset(
        {"p_mm": (("date", "cell"), p)},
        coords={"date": days.astype("datetime64[D]"), "cell": np.array(cells, dtype="uint64")},
    )
    ds.to_netcdf(paths.processed() / rain_arms.XEMA_FILE, engine="h5netcdf")


def _daily() -> pl.DataFrame:
    days = pl.date_range(*WEATHER, "1d", eager=True)
    rng = np.random.default_rng(4)
    frames = []
    for pid, (lat, lon) in POINTS.items():
        n = len(days)
        frames.append(
            pl.DataFrame(
                {
                    "point_id": pl.Series([pid] * n, dtype=pl.Int64),
                    "lat": [lat] * n,
                    "lon": [lon] * n,
                    "date": days,
                    "p_mm": rng.gamma(0.5, 4.0, n),
                    "tmax_c": rng.normal(20, 3, n),
                    "tmin_c": rng.normal(10, 3, n),
                }
            )
        )
    return pl.concat(frames)


def _cell_point(cells: list[int]) -> pl.DataFrame:
    """The cell → point map ``table.build`` writes for ``cells`` and the points ``POINTS``."""
    points = pl.DataFrame(
        {
            "point_id": pl.Series(list(POINTS), dtype=pl.Int64),
            "lat": [lat for lat, _ in POINTS.values()],
            "lon": [lon for _, lon in POINTS.values()],
        }
    )
    return grid.cell_point_map(np.array(cells, dtype=np.uint64), points)


def _point_of(cell: int) -> int:
    return _cell_point([cell])["point_id"].item()


@pytest.fixture
def inputs(frozen_dir, monkeypatch):
    frozen.write_cells(
        pl.DataFrame(
            {
                "cell": pl.Series(CELLS, dtype=pl.UInt64),
                "clim_tmax": np.linspace(15, 21, len(CELLS)),
                "forest_share": np.linspace(0, 1, len(CELLS)),
            }
        )
    )
    out = paths.processed()
    _cell_point([*CELLS, EXTRA]).write_parquet(out / "h3r7_cell_point.parquet")
    weeks = pl.date_range(*TABLE_WEEKS, "1w", eager=True)
    table = pl.DataFrame({"cell": pl.Series([*CELLS, EXTRA], dtype=pl.UInt64)}).join(
        pl.DataFrame({"week_start": weeks}), how="cross"
    )
    rng = np.random.default_rng(5)
    table = table.with_columns(
        pl.Series("n_pres_obsdays", rng.integers(0, 2, table.height), dtype=pl.UInt32),
        pl.Series("n_bg_obsdays", rng.integers(2, 5, table.height), dtype=pl.UInt32),
    )
    table.write_parquet(out / "h3r7_week.parquet")
    _write_rain(WEATHER[1])
    _mock_daily(monkeypatch, _daily())
    return table


def _mock_daily(monkeypatch, daily: pl.DataFrame, calls: list | None = None) -> None:
    """``era5land.load_daily`` over ``daily``: the days ``first`` … ``last`` (each optional)."""

    def load(first=None, last=None):
        if calls is not None:
            calls.append((first, last))
        keep = pl.lit(True)
        if first is not None:
            keep &= pl.col("date") >= first
        if last is not None:
            keep &= pl.col("date") <= last
        return daily.filter(keep), {}

    monkeypatch.setattr(era5land, "load_daily", load)


# --- weeks ----------------------------------------------------------------------------------


def test_last_forecast_week():
    assert forecast.last_forecast_week(date(2026, 11, 15)) == date(2026, 11, 16)
    assert forecast.last_forecast_week(date(2026, 11, 14)) == date(2026, 11, 9)


# --- rows -----------------------------------------------------------------------------------


def test_rows_extend_past_the_table(inputs):
    rows = forecast.rows(FIRST, date(2026, 11, 16))
    last = rows.filter(pl.col("week_start") == date(2026, 11, 16))
    assert last.height == len(CELLS)
    assert last["n_pres_obsdays"].to_list() == [0] * len(CELLS)
    assert last["n_bg_obsdays"].to_list() == [0] * len(CELLS)
    assert rows.null_count().row(0) == (0,) * rows.width
    for col in forecast.INPUTS:
        assert not rows[col].is_nan().any()
    assert rows["n_pres_obsdays"].dtype.is_integer() and rows["n_bg_obsdays"].dtype.is_integer()
    # counts of the table's weeks come from the table
    got = rows.join(inputs, on=["cell", "week_start"], suffix="_t")
    assert got.height == len(CELLS) * 10
    assert (got["n_bg_obsdays"] == got["n_bg_obsdays_t"]).all()
    assert (got["n_pres_obsdays"] == got["n_pres_obsdays_t"]).all()
    assert set(forecast.ROW_COLUMNS) <= set(rows.columns)
    assert rows["season"].unique().to_list() == [2026]


def test_rows_inputs_follow_weather_and_rain(inputs):
    rows = forecast.rows(FIRST, date(2026, 11, 16))
    week = date(2026, 11, 16)
    cell = CELLS[0]
    point = _point_of(cell)
    assert point == 2  # nearest to (41.2, 1.5)
    row = rows.filter((pl.col("cell") == cell) & (pl.col("week_start") == week)).row(0, named=True)
    with xr.open_dataset(paths.processed() / rain_arms.XEMA_FILE, engine="h5netcdf") as ds:
        p = ds.p_mm.sel(cell=cell, date=slice("2026-10-19", "2026-11-15")).values.astype(float)
        oct_p = ds.p_mm.sel(cell=cell, date=slice("2026-10-01", "2026-10-31")).values.astype(float)
    assert row["p_28d"] == pytest.approx(p.sum(), abs=1e-9)
    assert row["p_oct"] == pytest.approx(oct_p.sum(), abs=1e-9)
    daily = _daily().filter(
        (pl.col("point_id") == point)
        & pl.col("date").is_between(date(2026, 11, 2), date(2026, 11, 15))
    )
    assert row["tmax_14d"] == pytest.approx(daily["tmax_c"].mean(), abs=1e-5)
    assert row["clim_tmax"] == frozen.cells()["clim_tmax"][0]


def test_rows_keep_only_frozen_cells(inputs):
    rows = forecast.rows(FIRST, date(2026, 11, 16))
    assert EXTRA not in rows["cell"].to_list()
    for _, g in rows.group_by("week_start"):
        assert g["cell"].to_list() == CELLS
    assert rows["week_start"].is_sorted()


def test_rows_fail_on_missing_input(inputs, monkeypatch):
    real = weather.point_week_features

    def with_hole(daily, first, last):
        out = real(daily, first, last)
        bad = (pl.col("point_id") == 1) & (pl.col("week_start") == date(2026, 10, 5))
        return out.with_columns(
            pl.when(bad).then(None).otherwise(pl.col("tmax_14d")).alias("tmax_14d")
        )

    monkeypatch.setattr(weather, "point_week_features", with_hole)
    with pytest.raises(ValueError, match=r"tmax_14d.*2026-10-05"):
        forecast.rows(FIRST, date(2026, 11, 16))


def _drop_point_weeks(monkeypatch, keep: pl.Expr) -> None:
    real = weather.point_week_features
    monkeypatch.setattr(
        weather, "point_week_features", lambda daily, a, b: real(daily, a, b).filter(keep)
    )


def test_rows_fail_on_a_point_missing_one_sunday(inputs, monkeypatch):
    hole = (pl.col("point_id") == 1) & (pl.col("week_start") == date(2026, 10, 5))
    _drop_point_weeks(monkeypatch, ~hole)
    assert sum(_point_of(c) == 1 for c in CELLS) == 4
    with pytest.raises(ValueError, match=r"4 cell-weeks.*2026-10-05"):
        forecast.rows(FIRST, date(2026, 11, 16))


def test_rows_fail_on_a_point_without_weather(inputs, monkeypatch):
    _drop_point_weeks(monkeypatch, pl.col("point_id") != 2)
    with pytest.raises(ValueError, match="1 grid points of frozen cells have no weather"):
        forecast.rows(FIRST, date(2026, 11, 16))


def test_rows_fail_when_rain_starts_less_than_28_days_before_the_first_cutoff(inputs):
    _write_rain(WEATHER[1], first_day=date(2026, 7, 20))  # before 1 August, so only our guard
    with pytest.raises(ValueError, match="starts on 2026-07-20"):
        forecast.rows(date(2026, 8, 3), date(2026, 11, 16))


def test_rows_fail_on_frozen_cells_absent_from_the_rain(inputs):
    _write_rain(WEATHER[1], cells=CELLS[:-1])
    with pytest.raises(ValueError, match="1 frozen cells are absent from rain_xema.nc"):
        forecast.rows(FIRST, date(2026, 11, 16))


def test_cell_points_equal_the_map_table_build_writes(data_root):
    """On the synthetic ERA5-Land files (with a sea point and the real ``load_daily``), the frozen
    path's map from a window of days equals ``grid.cell_point_map`` on the whole table's points,
    as ``table.build`` computes it, for the same cells."""
    whole, _ = era5land.load_daily()
    lats, lons = np.meshgrid(np.arange(41.47, 41.93, 0.035), np.arange(1.57, 2.03, 0.035))
    cells = sorted(
        {
            h3.str_to_int(h3.latlng_to_cell(a, b, 7))
            for a, b in zip(lats.ravel(), lons.ravel(), strict=True)
        }
    )
    points = whole.select("point_id", "lat", "lon").unique().sort("point_id")
    expected = grid.cell_point_map(np.array(cells, dtype=np.uint64), points)
    frozen_cells = pl.DataFrame({"cell": pl.Series(cells, dtype=pl.UInt64)})
    window, _ = era5land.load_daily(date(1997, 2, 1), date(1997, 2, 28))
    got = forecast._cell_points(frozen_cells, window)
    assert got.height == len(cells) > 100
    assert got.equals(expected.select("cell", "point_id"))
    assert expected["point_id"].n_unique() == points.height  # every land point is someone's


def test_rows_do_not_need_every_frozen_cell_in_the_cell_point_file(inputs):
    """The frozen path maps its cells itself, as ``table.build`` does (``grid.cell_point_map``
    on the points with weather): a cell → point file without a frozen buffer cell, or no file,
    changes nothing (ADR-0023 open point 2)."""
    whole = forecast.rows(FIRST, date(2026, 11, 16))
    path = paths.processed() / "h3r7_cell_point.parquet"
    _cell_point([*CELLS[1:], EXTRA]).write_parquet(path)
    assert forecast.rows(FIRST, date(2026, 11, 16)).equals(whole)
    path.unlink()
    assert forecast.rows(FIRST, date(2026, 11, 16)).equals(whole)


def test_rows_read_only_the_days_their_weeks_need(inputs, monkeypatch):
    """Weather from 14 days before the first week (the 14-day temperature means) and rain from 1
    August of the first cutoff's season (season and October totals) to the last cutoff: days
    outside are never read, so holes there change nothing."""
    last = date(2026, 11, 16)
    clean = forecast.rows(FIRST, last)
    reference = m2.with_xema_rain(clean.select("cell", "week_start"))  # the training code's
    for col in ("p_28d", "p_oct"):
        assert np.max(np.abs(clean[col].to_numpy() - reference[col].to_numpy())) <= 1e-9

    weather_calls, rain_calls = [], []
    holed = _daily().with_columns(
        pl.when(pl.col("date") < date(2026, 8, 24)).then(None).otherwise("tmax_c").alias("tmax_c")
    )
    _mock_daily(monkeypatch, holed, weather_calls)
    path = paths.processed() / rain_arms.XEMA_FILE
    with xr.open_dataset(path, engine="h5netcdf") as ds:
        rain = ds.load()
    rain["p_mm"].loc[{"date": slice("2026-07-01", "2026-07-31")}] = np.nan
    rain.to_netcdf(path, engine="h5netcdf")
    real = m2.xema_daily
    monkeypatch.setattr(m2, "xema_daily", lambda *a: rain_calls.append(a) or real(*a))

    rows = forecast.rows(FIRST, last)
    assert weather_calls == [(date(2026, 8, 24), date(2026, 11, 15))]
    assert rain_calls == [(date(2026, 8, 1), date(2026, 11, 15))]
    assert rows.drop("p_28d", "p_oct").equals(clean.drop("p_28d", "p_oct"))
    for col in ("p_28d", "p_oct"):
        assert np.max(np.abs(rows[col].to_numpy() - clean[col].to_numpy())) <= 1e-9


def test_rain_window_reaches_back_to_the_season_of_the_first_cutoff():
    # the cutoff of a week starting on 1 August is 31 July, in the season before
    assert forecast._rain_days(date(2022, 8, 1), date(2022, 8, 8)) == (
        date(2021, 8, 1),
        date(2022, 8, 7),
    )
    # 28 days before the first week is earlier than 1 August
    assert forecast._rain_days(date(2026, 8, 3), date(2026, 8, 3)) == (
        date(2026, 7, 6),
        date(2026, 8, 2),
    )
    assert forecast._rain_days(date(2026, 9, 7), date(2026, 11, 16)) == (
        date(2026, 8, 1),
        date(2026, 11, 15),
    )


def test_xema_daily_reads_a_window(inputs):
    days, rain, cells = m2.xema_daily()
    first, last = date(2026, 8, 1), date(2026, 8, 31)
    w_days, w_rain, w_cells = m2.xema_daily(first, last)
    i, j = days.index(first), days.index(last) + 1
    assert w_days == days[i:j]
    assert np.array_equal(w_rain, rain[i:j]) and w_rain.dtype == np.float64
    assert np.array_equal(w_cells, cells)


def test_rows_fail_when_rain_ends_before_the_last_cutoff(inputs):
    _write_rain(date(2026, 11, 8))
    with pytest.raises(ValueError, match="2026-11-08"):
        forecast.rows(FIRST, date(2026, 11, 16))


def test_rows_fail_when_weather_ends_before_the_last_cutoff(inputs):
    with pytest.raises(ValueError, match="weather data do not cover"):
        forecast.rows(FIRST, date(2026, 11, 23))
    with pytest.raises(ValueError, match="weather data do not cover"):
        forecast.rows(date(2026, 11, 30), date(2026, 11, 30))  # no day of the window


def _fill_from(daily: pl.DataFrame, first: date, last: date, shift: float = 0.0) -> pl.DataFrame:
    return daily.filter(pl.col("date").is_between(first, last)).select(
        "point_id",
        "date",
        pl.col("tmax_c") + shift,
        pl.col("tmin_c") + shift,
    )


def test_rows_with_a_fill_equal_rows_with_the_same_days_from_era5land(inputs, monkeypatch):
    """ADR-0024: Open-Meteo days after ERA5-Land's last day enter the 14-day means as ERA5-Land
    days would; ERA5-Land rain is not an input, so the fill's p_mm = 0 changes nothing."""
    full = forecast.rows(FIRST, date(2026, 11, 16))
    daily = _daily()
    _mock_daily(monkeypatch, daily.filter(pl.col("date") <= date(2026, 11, 12)))
    with pytest.raises(ValueError, match="weather data do not cover"):
        forecast.rows(FIRST, date(2026, 11, 16))
    fill = _fill_from(daily, date(2026, 11, 13), date(2026, 11, 20))  # days past need are ignored
    filled = forecast.rows(FIRST, date(2026, 11, 16), fill=fill)
    assert filled.equals(full)
    warmer = forecast.rows(
        FIRST,
        date(2026, 11, 16),
        fill=_fill_from(daily, date(2026, 11, 13), date(2026, 11, 15), 1.4),
    )
    last = pl.col("week_start") == date(2026, 11, 16)
    diff = warmer.filter(last)["tmax_14d"] - full.filter(last)["tmax_14d"]
    assert np.allclose(diff.to_numpy(), 1.4 * 3 / 14)  # 3 of 14 days filled, 1.4 K warmer
    assert warmer.filter(~last).equals(full.filter(~last))


def test_rows_refuse_a_fill_with_a_gap_or_a_missing_point(inputs, monkeypatch):
    daily = _daily()
    _mock_daily(monkeypatch, daily.filter(pl.col("date") <= date(2026, 11, 12)))
    gap = _fill_from(daily, date(2026, 11, 14), date(2026, 11, 15))
    with pytest.raises(ValueError, match="does not continue"):
        forecast.rows(FIRST, date(2026, 11, 16), fill=gap)
    one_point = _fill_from(daily, date(2026, 11, 13), date(2026, 11, 15)).filter(
        pl.col("point_id") == 1
    )
    with pytest.raises(ValueError, match="lacks points"):
        forecast.rows(FIRST, date(2026, 11, 16), fill=one_point)


# --- predictions ----------------------------------------------------------------------------


def test_predict_matches_pygam(model, new_rows):
    pred = forecast.predict(new_rows, model)
    X = models.features(new_rows, frozen.SMOOTH)
    assert np.array_equal(pred["p"].to_numpy(), model.gam.predict_proba(X))
    ci = model.gam.confidence_intervals(X, width=0.95)
    assert np.array_equal(pred["p_lo"].to_numpy(), ci[:, 0])
    assert np.array_equal(pred["p_hi"].to_numpy(), ci[:, 1])
    assert pred.select(new_rows.columns).equals(new_rows)


def test_contributions_sum_to_logit(model, new_rows):
    pred = forecast.predict(new_rows, model)
    p = pred["p"].to_numpy()
    total = pred.select(pl.sum_horizontal(forecast.CONTRIBUTIONS)).to_series().to_numpy()
    assert np.max(np.abs(np.log(p / (1 - p)) - total)) <= 1e-9
    late = pred["week_start"].dt.month().is_in([11, 12])
    assert (pred.filter(~late)["c_october"] == 0.0).all()
    assert (pred.filter(late)["c_october"] != 0.0).any()
    assert pred["c_intercept"].n_unique() == 1


def test_interval_brackets_p(model, new_rows):
    pred = forecast.predict(new_rows, model)
    assert ((pred["p_lo"] <= pred["p"]) & (pred["p"] <= pred["p_hi"])).all()
    assert (pred["p_lo"] > 0).all() and (pred["p_hi"] < 1).all()


def test_interval_crossing_is_clipped_only_within_float_noise(model, new_rows, monkeypatch):
    real = forecast._predict_chunk

    def crossing(by):
        def chunk(gam, X):
            out = real(gam, X)
            return out | {"p_lo": out["p"] + by}

        return chunk

    monkeypatch.setattr(forecast, "_predict_chunk", crossing(1e-14))
    pred = forecast.predict(new_rows, model)
    assert pred["p_lo"].equals(pred["p"].alias("p_lo"))
    monkeypatch.setattr(forecast, "_predict_chunk", crossing(1e-6))
    with pytest.raises(ValueError, match="interval"):
        forecast.predict(new_rows, model)


def test_predict_refuses_nan_probabilities(model, new_rows, monkeypatch):
    real = forecast._predict_chunk

    def with_nan(gam, X):
        out = real(gam, X)
        out["p"][0] = np.nan
        return out

    monkeypatch.setattr(forecast, "_predict_chunk", with_nan)
    with pytest.raises(ValueError, match="NaN"):
        forecast.predict(new_rows, model)


def test_chunking_does_not_change_predictions(model, new_rows, monkeypatch):
    whole = forecast.predict(new_rows, model)
    monkeypatch.setattr(forecast, "PRED_CHUNK_ROWS", 7)
    chunked = forecast.predict(new_rows, model)
    assert chunked["p"].equals(whole["p"])
    assert chunked.equals(whole)
    p = chunked["p"].to_numpy()
    total = chunked.select(pl.sum_horizontal(forecast.CONTRIBUTIONS)).to_series().to_numpy()
    assert np.max(np.abs(np.log(p / (1 - p)) - total)) <= 1e-9


def test_predict_refuses_another_term_structure(new_rows):
    X = models.features(new_rows, frozen.SMOOTH)
    y = new_rows["pres"].to_numpy().astype(float)
    other = LogisticGAM(s(0) + l(1)).fit(X[:, :2], y)
    with pytest.raises(ValueError, match="terms"):
        forecast.predict(new_rows, frozen.FrozenM2(other, list(frozen.SMOOTH), frozen.LAMS, {}))


# --- pushes ---------------------------------------------------------------------------------


def _preds(rows: list[dict]) -> pl.DataFrame:
    return pl.DataFrame(rows).with_columns(
        pl.col("cell").cast(pl.UInt64), pl.col("iso_week").cast(pl.Int8)
    )


def _baseline(cell: int, iso_week: int, rain=0.0, october=0.0, tmax=0.0, tmin=0.0):
    base = {"cell": cell, "iso_week": iso_week, "season": 2010}
    return base | {"c_rain": rain, "c_october": october, "c_tmax": tmax, "c_tmin": tmin}


def test_push_code():
    baseline = forecast.push_baseline(_preds([_baseline(1, 45, 0.5, 0.1, -0.4, 0.2)]))
    preds = _preds([_baseline(1, 45, 0.8, 0.1, -0.65, 0.3) | {"season": 2026}])
    out = forecast.pushes(preds, baseline)
    assert out["push"].dtype == pl.UInt8
    assert out["push"].to_list() == [(2) * 1 + (1) * 3 + (0) * 9 + (1) * 27]
    assert out["push"].to_list() == [32]


def test_push_threshold_is_strict():
    baseline = forecast.push_baseline(_preds([_baseline(1, 45)]))
    edge = forecast.PUSH_LOGIT
    preds = _preds([_baseline(1, 45, edge, -edge, edge + 1e-6, -edge - 1e-6) | {"season": 2026}])
    assert forecast.pushes(preds, baseline)["push"].to_list() == [1 + 1 * 3 + 2 * 9 + 0 * 27]


def test_push_baseline_uses_training_seasons_only():
    preds = _preds(
        [
            _baseline(1, 45, rain=1.0) | {"season": 2021},
            _baseline(1, 45, rain=3.0) | {"season": 2022},
            _baseline(1, 45, rain=100.0) | {"season": 2023},
        ]
    )
    base = forecast.push_baseline(preds)
    assert base.height == 1
    assert base["c_rain"].to_list() == [2.0]


def test_pushes_week_53_falls_back_to_weeks_52_and_1():
    baseline = forecast.push_baseline(
        _preds([_baseline(1, 52, rain=0.0), _baseline(1, 1, rain=1.0)])
    )
    preds = _preds([_baseline(1, 53, rain=0.75) | {"season": 2026}])
    # baseline 0.5: 0.75 − 0.5 = 0.25 > 0.2
    assert forecast.pushes(preds, baseline)["push"].to_list() == [2 + 3 + 9 + 27]


def test_pushes_refuse_rows_without_baseline():
    baseline = forecast.push_baseline(_preds([_baseline(1, 45)]))
    preds = _preds([_baseline(2, 45) | {"season": 2026}])
    with pytest.raises(ValueError, match="baseline"):
        forecast.pushes(preds, baseline)
