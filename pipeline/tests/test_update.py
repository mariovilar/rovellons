"""``rovellons update``: the date-driven incremental forecast run (ADR-0021, ADR-0022).

The synthetic world: six frozen cells on two grid points (``test_forecast``'s helpers), daily
weather and XEMA rain from 2020, a small fitted M2, a hand-made AOA and two GBIF downloads on
disk. Weather and rain ends live in ``World`` and are read through monkeypatched functions;
every network function is a recording no-op. ``weather.FIRST_WEEK`` is moved to 2020-12-28
(season 2020) so a full run predicts seven seasons, not thirty-one, and stays fast.
"""

import gzip
import hashlib
import json
import pickle
from dataclasses import dataclass, field
from datetime import UTC, date, datetime, time, timedelta

import numpy as np
import pandas as pd
import polars as pl
import pytest
import xarray as xr

from rovellons import aoa, bundle, cli, forecast, frozen, paths, rain_arms, table, update, weather
from rovellons import forecast_store as fs
from rovellons.ingest import cds, era5land, gbif, openmeteo, xema

from .conftest import _write_gbif
from .test_forecast import CELLS, EXTRA, _cell_point, _model_rows, _write_rain

pytestmark = pytest.mark.filterwarnings("ignore:Bitwise inversion:DeprecationWarning:pygam")

FIRST_WEEK = date(2020, 12, 28)  # Monday of ISO week 53 of 2020, season 2020
DAILY = (date(2020, 7, 1), date(2026, 12, 31))
RAIN_START = date(2020, 8, 1)
THRESHOLDS = [1000, 2000, 3000, 4000]
NO_OVERLAP = {
    "days": 0,
    "max_abs_tmax_k": None,
    "max_abs_tmin_k": None,
    "max_abs_tp_mm": None,
    "ok": False,
}
AOA_MODEL = aoa.AOA(
    mean=np.array([18.0, 9.0, 60.0, 20.0, 0.0, 0.0, 18.0]),
    sd=np.array([4.0, 4.0, 40.0, 40.0, 0.7, 0.7, 2.0]),
    train=np.zeros((1, 7)),
    d_mean=1.0,
    threshold=2.0,
)
SEASONS = list(range(2020, 2027))


@dataclass
class World:
    rain_end: date = date(2026, 11, 15)  # rain_arms.last_complete_day
    weather_end: date = date(2026, 11, 15)  # era5land.weather_end
    edh_end: date = date(2026, 11, 15)
    remote_end: date | None = None  # era5land.edh_remote_end; None: equal to edh_end
    now: datetime = datetime(2026, 11, 16, 8, tzinfo=UTC)
    extra_finds: dict = field(default_factory=dict)  # (cell, week) -> presence observer-days
    calls: list = field(default_factory=list)


@pytest.fixture(scope="module")
def gam():
    fitted, _ = frozen.fit_m2(_model_rows(300, 1, date(2020, 9, 7)))
    return fitted


@pytest.fixture(scope="module")
def daily() -> pl.DataFrame:
    days = pl.date_range(*DAILY, "1d", eager=True)
    doy = days.dt.ordinal_day().to_numpy()
    rng = np.random.default_rng(4)
    frames = []
    for pid, lat in ((1, 41.1), (2, 41.2)):
        n = len(days)
        tmax = 18 + 8 * np.cos(2 * np.pi * (doy - 200) / 365) + rng.normal(0, 3, n)
        frames.append(
            pl.DataFrame(
                {
                    "point_id": pl.Series([pid] * n, dtype=pl.Int64),
                    "lat": [lat] * n,
                    "lon": [1.5] * n,
                    "date": days,
                    "p_mm": rng.gamma(0.5, 4.0, n),
                    "tmax_c": tmax,
                    "tmin_c": tmax - 9 + rng.normal(0, 1, n),
                }
            )
        )
    return pl.concat(frames)


def _fake_table(w: World):
    def build(today=None, gbif_keys=None):
        last = weather.last_complete_week(w.weather_end, today)
        weeks = pl.date_range(FIRST_WEEK, last, "1w", eager=True)
        cells = pl.DataFrame({"cell": pl.Series([*CELLS, EXTRA], dtype=pl.UInt64)})
        t = cells.join(pl.DataFrame({"week_start": weeks}), how="cross")
        k = (t["week_start"].dt.epoch("d").to_numpy() // 7) + (t["cell"].to_numpy() % 5)
        n_bg = k % 3
        n_pres = ((k % 7 == 0) & (n_bg > 0)).astype(int)
        for (cell, week), n in w.extra_finds.items():
            hit = ((t["cell"] == cell) & (t["week_start"] == week)).to_numpy()
            n_pres[hit], n_bg[hit] = n, np.maximum(n_bg[hit], n)
        t = t.with_columns(
            pl.Series("n_pres_obsdays", n_pres, dtype=pl.UInt32),
            pl.Series("n_bg_obsdays", n_bg, dtype=pl.UInt32),
        )
        out = paths.processed()
        t.write_parquet(out / "h3r7_week.parquet")
        _cell_point([*CELLS, EXTRA]).write_parquet(out / "h3r7_cell_point.parquet")
        keys = {"deliciosi": "K1", "fungi": "K2"}
        manifest = {"gbif": {q: {"doi": f"10.15468/dl.{k}", "key": k} for q, k in keys.items()}}
        (out / "h3r7_week.manifest.json").write_text(json.dumps(manifest))
        return manifest

    return build


def _mock_daily(monkeypatch, w: World, daily: pl.DataFrame) -> None:
    """``era5land.load_daily`` over ``daily`` up to ``w.weather_end``, on the days ``first`` …
    ``last`` when given."""

    def load(first=None, last=None):
        keep = pl.col("date") <= w.weather_end
        if first is not None:
            keep &= pl.col("date") >= first
        if last is not None:
            keep &= pl.col("date") <= last
        return daily.filter(keep), {}

    monkeypatch.setattr(era5land, "load_daily", load)


@pytest.fixture
def world(frozen_dir, monkeypatch, gam, daily) -> World:
    w = World()
    frozen.write_cells(
        pl.DataFrame(
            {
                "cell": pl.Series(CELLS, dtype=pl.UInt64),
                "clim_tmax": np.linspace(15, 21, len(CELLS)),
                "forest_share": np.linspace(0, 1, len(CELLS)),
            }
        )
    )
    model = frozen.model_path()
    model.parent.mkdir(parents=True, exist_ok=True)
    model.write_bytes(pickle.dumps(gam, protocol=5))
    frozen._write("reference", frozen._reference(gam, [_model_rows(50, 7, date(2021, 9, 6))]))
    dois = {
        q: {"doi": f"10.15468/dl.{k}", "key": k} for q, k in (("deliciosi", "K1"), ("fungi", "K2"))
    }
    frozen._write(
        "manifest",
        {
            "pickle_sha256": frozen._sha256(model),
            "smooth": list(frozen.SMOOTH),
            "lams": list(frozen.LAMS),
            "gbif": dois,
        },
    )
    frozen._write("bands", {"thresholds_e4": THRESHOLDS})
    aoa.save(AOA_MODEL)
    _write_gbif(paths.data_root(), "deliciosi", "K1", [])
    _write_gbif(paths.data_root(), "fungi", "K2", [])
    pl.DataFrame(
        {
            "codi_estacio": ["X1"],
            "data_lectura": [date(2026, 11, 1)],
            "valor": [0.0],
            "estat": pl.Series([None], dtype=pl.String),
        }
    ).write_parquet(paths.raw("xema") / "daily_1300.parquet")

    def extend(end, revise_days=rain_arms.REVISE_DAYS):
        w.calls.append(("extend", end))
        _write_rain(end, first_day=RAIN_START)
        return {"last_day": end}

    def record(name, result=None):
        def fn(*args, **kwargs):
            w.calls.append((name, *args))
            return result() if callable(result) else result

        return fn

    monkeypatch.setattr(weather, "FIRST_WEEK", FIRST_WEEK)
    monkeypatch.setattr(update, "_now", lambda: w.now)
    _mock_daily(monkeypatch, w, daily)
    monkeypatch.setattr(era5land, "weather_end", lambda: w.weather_end)
    monkeypatch.setattr(era5land, "edh_end", lambda: w.edh_end)
    monkeypatch.setattr(rain_arms, "last_complete_day", lambda *a, **k: w.rain_end)
    monkeypatch.setattr(rain_arms, "extend_xema", extend)
    monkeypatch.setattr(table, "build", _fake_table(w))
    monkeypatch.setattr(xema, "fetch_since", record("xema"))
    monkeypatch.setattr(
        rain_arms, "fill_holes", record("fill", lambda: {"holes": [], "filled": [], "check": None})
    )
    monkeypatch.setattr(cds, "fetch_tail", record("cds"))
    monkeypatch.setattr(
        era5land, "edh_remote_end", record("remote", lambda: w.remote_end or w.edh_end)
    )
    monkeypatch.setattr(era5land, "refresh_edh", record("refresh"))
    monkeypatch.setattr(openmeteo, "fetch_tail", record("openmeteo"))
    monkeypatch.setattr(era5land, "tail_overlap", record("overlap", lambda: dict(NO_OVERLAP)))
    return w


def _run(w: World, today: date | None, end: date | None = None, now=None, **kwargs) -> dict:
    """Run with all ends at ``end`` (when given) and the clock at ``now`` (default 08:00 UTC of
    ``today``)."""
    if end is not None:
        w.rain_end = w.weather_end = w.edh_end = end
    w.now = now or datetime.combine(today, time(8), UTC)
    return update.run(today=today, **kwargs)


def _live_bytes() -> dict[str, bytes]:
    directory = fs.root() / "live"
    return (
        {f.name: f.read_bytes() for f in sorted(directory.iterdir())} if directory.is_dir() else {}
    )


def _tail_file(last: date) -> None:
    """A CDS tail with only a time axis that ends on ``last`` (``update`` reads its end)."""
    times = pd.date_range(last - timedelta(days=10), last, freq="D")
    dims = ("valid_time", "latitude", "longitude")
    coords = {"valid_time": times, "latitude": [41.1], "longitude": [1.5]}
    xr.Dataset({"tmax": (dims, np.zeros((len(times), 1, 1)))}, coords=coords).to_netcdf(
        paths.raw("era5land") / era5land.TAIL_FILE, engine="h5netcdf"
    )


def _weeks(first: date, last: date) -> list[date]:
    return [first + timedelta(weeks=i) for i in range((last - first).days // 7 + 1)]


# --- the brief's tests -------------------------------------------------------------------------


def test_update_writes_live_for_new_weeks(world):
    first = _run(world, date(2026, 11, 9), end=date(2026, 11, 8))
    assert first["status"] == "published"
    assert fs.live_weeks()[-1] == date(2026, 11, 9)
    log = _run(world, date(2026, 11, 16), end=date(2026, 11, 15))
    assert log["live_written"] == ["2026-11-16"]
    assert log["weeks_added"] == ["2026-11-16"]
    assert log["seasons_recomputed"] == [2025, 2026]
    assert log["status"] == "published" and log["changed"] is True and log["reason"] is None
    live = pl.read_parquet(fs.live_path(date(2026, 11, 16)))
    assert set(live["label"]) == {"live"}
    assert live["cell"].to_list() == CELLS
    assert bundle.validate(bundle.bundle_dir()) == []
    saved = fs.read_runs()[-1]
    assert saved == log
    assert saved["inputs"]["gbif"] == {
        "deliciosi": {"key": "K1", "doi": "10.15468/dl.K1"},
        "fungi": {"key": "K2", "doi": "10.15468/dl.K2"},
    }


def test_update_twice_is_a_no_op(world):
    first = _run(world, date(2026, 11, 16), end=date(2026, 11, 15))
    before = _live_bytes()
    assert len(before) == 16
    second = _run(world, date(2026, 11, 16), end=date(2026, 11, 15))
    assert second["status"] == "no-change" and second["changed"] is False
    assert second["live_written"] == [] and second["weeks_added"] == []
    assert second["bundle_hash"] == first["bundle_hash"]
    assert second["run_id"] != first["run_id"]
    assert _live_bytes() == before
    assert [r["status"] for r in fs.read_runs()] == ["published", "no-change"]


def test_update_waits_for_temperature(world):
    _tail_file(date(2026, 11, 13))
    world.rain_end, world.weather_end, world.edh_end = (
        date(2026, 11, 16),
        date(2026, 11, 13),
        date(2026, 11, 6),
    )
    _run(world, date(2026, 11, 16))
    assert fs.live_weeks()[-1] == date(2026, 11, 9)
    world.calls.clear()
    log = _run(world, date(2026, 11, 17))
    assert not fs.live_path(date(2026, 11, 16)).exists()
    assert log["status"] == "no-change" and log["live_written"] == []
    assert "temperature" in log["reason"] and "2026-11-13" in log["reason"]
    assert log["inputs"]["tail_end"] == "2026-11-13"
    assert log["inputs"]["era5land_end"] == "2026-11-13"
    assert log["inputs"]["xema_last_complete"] == "2026-11-16"
    assert log["tail_overlap"] == NO_OVERLAP  # no shared day: recorded, not blocking
    # the CDS tail is fetched from max(edh_end + 1, tail_end − 6) to today
    assert ("cds", date(2026, 11, 7), date(2026, 11, 17)) in world.calls


def test_update_blocks_on_overlap_failure(world, monkeypatch):
    """The overlap gate sits in step 1, before any store file is written."""
    _run(world, date(2026, 11, 9), end=date(2026, 11, 8))
    before = _live_bytes()
    _tail_file(date(2026, 11, 15))
    world.rain_end = world.weather_end = date(2026, 11, 15)
    world.remote_end = date(2026, 11, 12)  # Earth Data Hub has newer days than the local files
    bad = {"days": 4, "max_abs_tmax_k": 0.9, "max_abs_tmin_k": 0.1, "max_abs_tp_mm": 1.0}
    monkeypatch.setattr(era5land, "tail_overlap", lambda: bad | {"ok": False})
    with pytest.raises(update.UpdateBlocked, match="temperature overlap") as blocked:
        _run(world, date(2026, 11, 16))
    run = fs.read_runs()[-1]
    assert blocked.value.log == run
    assert run["status"] == "blocked"
    assert run["reason"] == (
        "temperature overlap: 4 shared days, max |Δtmax| 0.90 K, max |Δtmin| 0.10 K "
        "(limit 0.25 K); check cds_tail.nc, then delete it so the tail is fetched again"
    )
    assert run["tail_overlap"]["ok"] is False and run["edh_refreshed"] is True
    assert ("refresh", date(2026, 11, 8) - timedelta(days=31)) in world.calls
    assert not fs.live_path(date(2026, 11, 16)).exists()
    assert _live_bytes() == before
    assert run["live_written"] == [] and run["bundle_hash"] is None


def test_backfill_weeks_are_retro(world):
    log = _run(world, date(2026, 11, 30), end=date(2026, 11, 15))
    weeks = _weeks(date(2026, 8, 3), date(2026, 11, 16))
    assert len(weeks) == 16
    assert log["live_written"] == [w.isoformat() for w in weeks]
    assert fs.live_weeks() == weeks
    for week in weeks:
        assert set(pl.read_parquet(fs.live_path(week))["label"]) == {"retro"}


# --- the controller's tests --------------------------------------------------------------------


def test_first_run_without_bands_blocks_late_and_the_next_publishes(world, frozen_dir):
    (frozen_dir / "bands.json").unlink()
    with pytest.raises(update.UpdateBlocked, match="bands missing: run rovellons freeze bands"):
        _run(world, date(2026, 11, 16), end=date(2026, 11, 15))
    assert all(fs.hindcast_path(s).is_file() for s in SEASONS)
    assert fs.live_weeks() == _weeks(date(2026, 8, 3), date(2026, 11, 16))
    blocked = fs.read_runs()[-1]
    assert blocked["status"] == "blocked" and blocked["bundle_hash"] is None
    assert len(blocked["live_written"]) == 16
    before = _live_bytes()
    frozen._write("bands", {"thresholds_e4": THRESHOLDS})
    log = _run(world, date(2026, 11, 16), end=date(2026, 11, 15))
    assert log["status"] == "published" and log["changed"] is True
    assert log["live_written"] == []
    assert _live_bytes() == before
    assert bundle.validate(bundle.bundle_dir()) == []


def test_a_failed_fetch_is_logged_and_nothing_past_the_data_on_disk_is_computed(world, monkeypatch):
    monkeypatch.setenv("CDSAPI_KEY", "s3cret-token-42")

    def down(start, end):
        raise RuntimeError("CDS is down for s3cret-token-42\nsecond line")

    monkeypatch.setattr(cds, "fetch_tail", down)
    world.rain_end, world.weather_end, world.edh_end = (
        date(2026, 11, 15),
        date(2026, 11, 13),
        date(2026, 11, 13),
    )
    log = _run(world, date(2026, 11, 16))
    assert log["fetch_errors"] == {"cds": "RuntimeError: CDS is down for [redacted]"}
    assert log["status"] == "published"
    assert fs.live_weeks()[-1] == date(2026, 11, 9)
    assert log["last_week"] == "2026-11-09"
    text = "".join(f.read_text() for f in (fs.root() / "runs").iterdir())
    assert "s3cret" not in text
    # the printed summary shows the failed source and what the run waits for
    short = update.summary(log)
    assert short["fetch_errors"] == ["cds"]
    assert "temperature" in short["waiting"] and "2026-11-13" in short["waiting"]


def test_no_fetch_calls_no_network_function(world, monkeypatch):
    called = []

    def forbidden(name):
        def fn(*args, **kwargs):
            called.append(name)
            raise AssertionError(f"{name} was called")

        return fn

    for module, name in (
        (xema, "fetch_since"),
        (xema, "fetch_subdaily_rain"),
        (rain_arms, "fill_holes"),
        (cds, "fetch_tail"),
        (era5land, "edh_remote_end"),
        (era5land, "refresh_edh"),
        (openmeteo, "fetch_tail"),
        (gbif, "request"),
        (gbif, "fetch"),
    ):
        monkeypatch.setattr(module, name, forbidden(name))
    world.rain_end = world.weather_end = world.edh_end = date(2026, 11, 15)
    log = _run(world, None, now=datetime(2026, 11, 16, 7, tzinfo=UTC), fetch=False)
    assert called == []
    assert log["fetch_errors"] == {} and log["edh_refreshed"] is False
    assert log["today"] == "2026-11-16"  # today defaults to the date of _now()
    assert log["inputs"]["xema_filled_days"] == []
    assert log["status"] == "published" and log["live_written"][-1] == "2026-11-16"


def test_computed_at_comes_from_now_not_from_today(world):
    now = datetime(2026, 11, 16, 6, 30, tzinfo=UTC)
    log = _run(world, date(2026, 11, 30), end=date(2026, 11, 15), now=now)
    live = pl.read_parquet(fs.live_path(date(2026, 11, 16)))
    assert live["computed_at"].unique().to_list() == [now]
    assert set(live["label"]) == {"live"}
    assert log["today"] == "2026-11-30"
    assert log["started"] == now.isoformat() and log["finished"] == now.isoformat()


def test_an_unexpected_failure_is_logged_and_keeps_live_files(world, monkeypatch):
    _run(world, date(2026, 11, 9), end=date(2026, 11, 8))
    before = _live_bytes()
    real = forecast.predict
    calls = []

    def flaky(rows, model):
        calls.append(1)
        if len(calls) == 2:
            raise RuntimeError("boom\nmore detail")
        return real(rows, model)

    monkeypatch.setattr(forecast, "predict", flaky)
    with pytest.raises(RuntimeError, match="boom"):
        _run(world, date(2026, 11, 16), end=date(2026, 11, 15))
    run = fs.read_runs()[-1]
    assert run["status"] == "failed" and run["reason"] == "RuntimeError: boom"
    assert run["finished"] is not None
    assert _live_bytes() == before


def test_incremental_run_predicts_two_seasons_and_refreshes_older_counts(world, monkeypatch):
    first = _run(world, date(2026, 11, 9), end=date(2026, 11, 8))
    assert first["seasons_recomputed"] == SEASONS
    assert len(first["weeks_added"]) == len(_weeks(FIRST_WEEK, date(2026, 11, 9)))
    assert (fs.root() / "model" / "push_baseline.parquet").is_file()
    old = pl.read_parquet(fs.hindcast_path(2021))
    cell, week = CELLS[2], date(2022, 1, 10)
    key = (pl.col("cell") == cell) & (pl.col("week_start") == week)
    assert old.filter(key)["n_pres_obsdays"].to_list() != [5]
    world.extra_finds[(cell, week)] = 5
    spans = []
    real_rows = forecast.rows

    def rows(first_week, last_week, fill=None):
        spans.append((first_week, last_week))
        return real_rows(first_week, last_week, fill=fill)

    def no_baseline(preds):
        raise AssertionError("an incremental run loads the saved baseline")

    monkeypatch.setattr(forecast, "rows", rows)
    monkeypatch.setattr(forecast, "push_baseline", no_baseline)
    log = _run(world, date(2026, 11, 16), end=date(2026, 11, 15))
    assert log["seasons_recomputed"] == [2025, 2026]
    assert spans == [
        (date(2025, 8, 4), date(2026, 7, 27)),
        (date(2026, 8, 3), date(2026, 11, 16)),
    ]
    new = pl.read_parquet(fs.hindcast_path(2021))
    assert new.drop(fs.COUNTS).equals(old.drop(fs.COUNTS))
    assert new.filter(key)["n_pres_obsdays"].to_list() == [5]


def test_a_missing_baseline_or_full_makes_a_full_run(world):
    _run(world, date(2026, 11, 9), end=date(2026, 11, 8))
    (fs.root() / "model" / "push_baseline.parquet").unlink()
    log = _run(world, date(2026, 11, 9), end=date(2026, 11, 8))
    assert log["seasons_recomputed"] == SEASONS
    assert (fs.root() / "model" / "push_baseline.parquet").is_file()
    log = _run(world, date(2026, 11, 9), end=date(2026, 11, 8), full=True)
    assert log["seasons_recomputed"] == SEASONS
    assert log["status"] == "no-change" and log["weeks_added"] == []


def _corrupt_pickle(frozen_dir, world, monkeypatch):
    frozen.model_path().write_bytes(b"not the frozen model")


def _remove_aoa(frozen_dir, world, monkeypatch):
    aoa.aoa_path().unlink()


def _fill_mismatch(frozen_dir, world, monkeypatch):
    def mismatch():
        raise rain_arms.FillMismatch("sub-daily and daily rain disagree")

    monkeypatch.setattr(rain_arms, "fill_holes", mismatch)


@pytest.mark.parametrize(
    ("setup", "reason"),
    [
        (_corrupt_pickle, "frozen model: "),
        (_remove_aoa, "aoa missing: run rovellons freeze aoa"),
        (_fill_mismatch, "xema fill check"),
    ],
)
def test_blocks_are_logged_before_any_store_write(world, frozen_dir, monkeypatch, setup, reason):
    setup(frozen_dir, world, monkeypatch)
    with pytest.raises(update.UpdateBlocked) as blocked:
        _run(world, date(2026, 11, 16), end=date(2026, 11, 15))
    run = fs.read_runs()[-1]
    assert run["status"] == "blocked" and run["reason"].startswith(reason)
    assert str(blocked.value) == run["reason"]
    assert fs.live_weeks() == []
    assert not (fs.root() / "hindcast").exists()


def test_cli_prints_a_summary_and_exits_2_when_blocked(world, frozen_dir, capsys):
    world.rain_end = world.weather_end = world.edh_end = date(2026, 11, 15)
    cli.main(["update", "--today", "2026-11-16", "--no-fetch"])
    out = json.loads(capsys.readouterr().out)
    assert set(out) == {
        "run_id",
        "status",
        "reason",
        "last_week",
        "weeks_added",
        "live_written",
        "bundle_hash",
        "waiting",
        "fetch_errors",
    }
    assert out["waiting"] is None and out["fetch_errors"] == []
    assert out["status"] == "published" and out["last_week"] == "2026-11-16"
    assert out["weeks_added"] == len(_weeks(FIRST_WEEK, date(2026, 11, 16)))
    assert out["live_written"] == 16
    assert out["bundle_hash"] == fs.read_runs()[-1]["bundle_hash"]
    (frozen_dir / "bands.json").unlink()
    with pytest.raises(SystemExit) as stop:
        cli.main(["update", "--today", "2026-11-16", "--no-fetch", "--full"])
    assert stop.value.code == 2
    out = json.loads(capsys.readouterr().out)
    assert out["status"] == "blocked" and out["reason"].startswith("bands missing")


# --- fix round 1 ------------------------------------------------------------------------------


def _bundle_bytes() -> dict:
    root = bundle.bundle_dir()
    return {f.relative_to(root): f.read_bytes() for f in sorted(root.rglob("*")) if f.is_file()}


def _store_bytes() -> dict:
    """Every file of the forecast store except the run logs."""
    root = fs.root()
    return {
        f.relative_to(root): f.read_bytes()
        for f in sorted(root.rglob("*"))
        if f.is_file() and "runs" not in f.relative_to(root).parts
    }


def _sha(path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


PROVENANCE = "store_provenance.json"


def test_update_waits_for_temperature_while_the_rain_moves_on(world):
    """Review Focus 4 with CDS down for days: XEMA keeps moving, the run still says it waits."""
    world.weather_end = world.edh_end = date(2026, 11, 13)
    world.rain_end = date(2026, 11, 15)
    first = _run(world, date(2026, 11, 16))
    assert first["status"] == "published"
    assert "temperature" in first["waiting"]  # recorded whatever the status
    world.rain_end = date(2026, 11, 17)
    log = _run(world, date(2026, 11, 18))
    assert not fs.live_path(date(2026, 11, 16)).exists()
    assert log["status"] == "no-change" and log["changed"] is False
    assert log["live_written"] == [] and log["weeks_added"] == []
    for text in (log["waiting"], log["reason"], update.summary(log)["waiting"]):
        assert "temperature" in text and "2026-11-13" in text and "2026-11-16" in text


def test_a_failed_log_has_no_bundle_hash(world, monkeypatch):
    _run(world, date(2026, 11, 16), end=date(2026, 11, 15))

    def unreadable():
        raise RuntimeError("runs unreadable")

    with monkeypatch.context() as m:
        m.setattr(fs, "read_runs", unreadable)  # fails after the bundle is written
        with pytest.raises(RuntimeError, match="runs unreadable"):
            _run(world, date(2026, 11, 16), end=date(2026, 11, 15))
    failed = fs.read_runs()[-1]
    assert failed["status"] == "failed" and failed["bundle_hash"] is None


def test_the_change_check_ignores_failed_and_blocked_logs(world):
    first = _run(world, date(2026, 11, 16), end=date(2026, 11, 15))
    later = first["run_id"] + "x"  # sorts after the first run and before the next one
    fs.write_run({"run_id": later, "status": "failed", "bundle_hash": "f" * 64})
    log = _run(world, date(2026, 11, 16), end=date(2026, 11, 15))
    assert log["status"] == "no-change" and log["bundle_hash"] == first["bundle_hash"]


def test_an_invalid_bundle_blocks_and_keeps_the_previous_one(world, monkeypatch):
    _run(world, date(2026, 11, 16), end=date(2026, 11, 15))
    before = _bundle_bytes()
    monkeypatch.setattr(bundle, "SEASON_MAX_GZIP_BYTES", 10)
    with pytest.raises(update.UpdateBlocked, match=r"^bundle invalid: seasons/") as blocked:
        _run(world, date(2026, 11, 16), end=date(2026, 11, 15))
    assert len(str(blocked.value)) <= update.BUNDLE_REASON_CHARS
    assert blocked.value.log["status"] == "blocked" and blocked.value.log["bundle_hash"] is None
    assert _bundle_bytes() == before
    assert [p.name for p in fs.root().iterdir() if p.name.startswith(".")] == []


def test_a_weather_end_that_moves_back_blocks_before_the_store(world):
    _run(world, date(2026, 11, 16), end=date(2026, 11, 15))
    before = _store_bytes()
    world.rain_end = date(2026, 11, 10)  # a XEMA revision thins the last days
    with pytest.raises(update.UpdateBlocked) as blocked:
        _run(world, date(2026, 11, 17))
    assert str(blocked.value) == (
        "weather end moved back: last computable week 2026-11-09, newest live week 2026-11-16 "
        "(rain complete to 2026-11-10, temperature to 2026-11-15)"
    )
    assert _store_bytes() == before


def test_a_full_run_records_provenance_and_a_changed_input_forces_a_full_run(world, frozen_dir):
    _run(world, date(2026, 11, 9), end=date(2026, 11, 8))
    path = fs.root() / "model" / PROVENANCE
    assert json.loads(path.read_text()) == {
        "pickle_sha256": frozen.manifest()["pickle_sha256"],
        "aoa_sha256": _sha(aoa.aoa_path()),
        "cells_sha256": _sha(frozen_dir / "cells.json"),
    }
    assert _run(world, date(2026, 11, 9))["seasons_recomputed"] == [2025, 2026]
    aoa.save(aoa.AOA(AOA_MODEL.mean, AOA_MODEL.sd, AOA_MODEL.train, 1.0, 2.5))
    log = _run(world, date(2026, 11, 9))
    assert log["seasons_recomputed"] == SEASONS
    assert json.loads(path.read_text())["aoa_sha256"] == _sha(aoa.aoa_path())


def test_a_full_run_that_crashes_leaves_no_provenance(world, monkeypatch):
    _run(world, date(2026, 11, 9), end=date(2026, 11, 8))
    path = fs.root() / "model" / PROVENANCE
    assert path.is_file()
    real, calls = forecast.predict, []

    def flaky(rows, model):
        calls.append(1)
        if len(calls) == 5:
            raise RuntimeError("boom")
        return real(rows, model)

    with monkeypatch.context() as m:
        m.setattr(forecast, "predict", flaky)
        with pytest.raises(RuntimeError, match="boom"):
            _run(world, date(2026, 11, 9), full=True)
    assert not path.exists()
    assert _run(world, date(2026, 11, 9))["seasons_recomputed"] == SEASONS
    assert path.is_file()


def test_url_user_info_is_redacted_from_fetch_errors(world, monkeypatch):
    def down(since):
        raise ConnectionError("cannot reach https://someone:pw123@host.example/x\nmore")

    monkeypatch.setattr(xema, "fetch_since", down)
    log = _run(world, date(2026, 11, 16), end=date(2026, 11, 15))
    assert log["fetch_errors"] == {
        "xema": "ConnectionError: cannot reach https://[redacted]@host.example/x"
    }


def test_an_overlap_that_agrees_goes_through(world, monkeypatch):
    _tail_file(date(2026, 11, 15))
    good = {"days": 3, "max_abs_tmax_k": 0.1, "max_abs_tmin_k": 0.05, "max_abs_tp_mm": 0.2}
    monkeypatch.setattr(era5land, "tail_overlap", lambda: good | {"ok": True})
    log = _run(world, date(2026, 11, 16), end=date(2026, 11, 15))
    assert log["status"] == "published" and log["tail_overlap"] == good | {"ok": True}
    assert log["live_written"][-1] == "2026-11-16"
    assert log["checks"]["tail_overlap"] == good | {"ok": True}


# --- final review: the live archive guard (I3) ---------------------------------------------------


def _manifest() -> dict:
    return json.loads((bundle.bundle_dir() / "manifest.json").read_text())


def test_a_deleted_live_file_blocks_and_is_not_rewritten(world):
    _run(world, date(2026, 11, 16), end=date(2026, 11, 15))
    fs.live_path(date(2026, 8, 10)).unlink()
    before, bundle_before = _store_bytes(), _bundle_bytes()
    with pytest.raises(update.UpdateBlocked) as blocked:
        _run(world, date(2026, 11, 16), end=date(2026, 11, 15))
    assert str(blocked.value) == (
        "live archive changed: 1 week(s) missing or different, first 2026-08-10"
    )
    run = fs.read_runs()[-1]
    assert run["status"] == "blocked" and run["live_written"] == []
    assert run["checks"]["live_archive"] is None
    assert not fs.live_path(date(2026, 8, 10)).exists()
    assert _store_bytes() == before and _bundle_bytes() == bundle_before


def test_a_changed_live_file_blocks(world):
    _run(world, date(2026, 11, 16), end=date(2026, 11, 15))
    for week in (date(2026, 9, 7), date(2026, 10, 5)):
        path = fs.live_path(week)
        path.write_bytes(path.read_bytes() + b"x")
    before = _store_bytes()
    with pytest.raises(
        update.UpdateBlocked, match=r"2 week\(s\) missing or different, first 2026-09-07"
    ):
        _run(world, date(2026, 11, 16), end=date(2026, 11, 15))
    assert _store_bytes() == before


def test_a_run_that_adds_a_week_passes_the_live_archive_check(world):
    first = _run(world, date(2026, 11, 9), end=date(2026, 11, 8))
    assert first["checks"]["live_archive"] == "no previous bundle"
    log = _run(world, date(2026, 11, 16), end=date(2026, 11, 15))
    assert log["status"] == "published" and log["live_written"] == ["2026-11-16"]
    assert log["checks"]["live_archive"] == "ok"
    assert len(_manifest()["live_sha256"]) == 16


def test_a_live_file_keeps_its_bytes_when_its_hindcast_changes(world, daily, monkeypatch):
    _run(world, date(2026, 11, 16), end=date(2026, 11, 15))
    week = date(2026, 11, 9)
    live_before = _live_bytes()
    old_hind = pl.read_parquet(fs.hindcast_path(2026)).filter(pl.col("week_start") == week)
    warmer = daily.with_columns(
        pl.when(pl.col("date") >= date(2026, 8, 1))
        .then(pl.col("tmax_c") + 4)
        .otherwise(pl.col("tmax_c"))
        .alias("tmax_c")
    )
    _mock_daily(monkeypatch, world, warmer)
    log = _run(world, date(2026, 11, 16), end=date(2026, 11, 15))
    assert 2026 in log["seasons_recomputed"] and log["live_written"] == []
    new_hind = pl.read_parquet(fs.hindcast_path(2026)).filter(pl.col("week_start") == week)
    assert not np.allclose(new_hind.sort("cell")["p"], old_hind.sort("cell")["p"])
    assert _live_bytes() == live_before
    # the bundle shows the live values of that week, not the re-predicted hindcast
    live = pl.read_parquet(fs.live_path(week))
    forest = frozen.forest_cells().sort("h3")
    p_live = live.join(forest.select("cell", "h3"), on="cell").sort("h3")["p"].to_numpy()
    season = json.loads(
        gzip.decompress((bundle.bundle_dir() / "seasons/2026.json.gz").read_bytes())
    )
    row = [w["week_start"] for w in season["weeks"]].index(week.isoformat())
    assert season["p_e4"][row] == bundle.encode_p(p_live).tolist()


# --- final review: the loaded model's identity (I4), missing files (M4), checks (M5) ------------


def _sidecar_pickle(gam, accepted: bool = False) -> str:
    """Replace the pickle by one with other bytes and a valid sidecar, as ``rebuild`` writes."""
    path = frozen.model_path()
    path.write_bytes(pickle.dumps(gam, protocol=4))
    digest = _sha(path)
    side = {
        "pickle_sha256": digest,
        "reference_max_abs": 0.0,
        "clim_tmax_max_abs": 0.0,
        "stations_equal": True,
        "accepted_differences": accepted,
    }
    frozen.sidecar_path().write_text(json.dumps(side))
    return digest


def test_the_store_and_bundle_name_the_pickle_actually_loaded(world, gam):
    first = _run(world, date(2026, 11, 9), end=date(2026, 11, 8))
    committed = frozen.manifest()["pickle_sha256"]
    assert _manifest()["model"] == {
        "name": "M2",
        "adr": "ADR-0021",
        "pickle_sha256": committed,
        "frozen_sha256": committed,
        "accepted_differences": False,
    }
    assert first["checks"]["reference_max_abs"] == 0.0
    digest = _sidecar_pickle(gam, accepted=True)
    assert digest != committed
    log = _run(world, date(2026, 11, 9))
    assert log["seasons_recomputed"] == SEASONS  # another pickle: a full run
    provenance = json.loads((fs.root() / "model" / PROVENANCE).read_text())
    assert provenance["pickle_sha256"] == digest
    assert _manifest()["model"] == {
        "name": "M2",
        "adr": "ADR-0021",
        "pickle_sha256": digest,
        "frozen_sha256": committed,
        "accepted_differences": True,
    }
    assert log["status"] == "published"


def test_a_committed_pickle_keeps_an_existing_provenance_incremental(world):
    _run(world, date(2026, 11, 9), end=date(2026, 11, 8))
    path = fs.root() / "model" / PROVENANCE
    before = path.read_bytes()
    log = _run(world, date(2026, 11, 16), end=date(2026, 11, 15))
    assert log["seasons_recomputed"] == [2025, 2026]
    assert path.read_bytes() == before


def _remove_pickle(frozen_dir, world, monkeypatch):
    frozen.model_path().unlink()


def _garbage_aoa(frozen_dir, world, monkeypatch):
    aoa.aoa_path().write_bytes(b"not an npz file")


def _truncated_aoa(frozen_dir, world, monkeypatch):
    path = aoa.aoa_path()
    path.write_bytes(path.read_bytes()[:200])


def _aoa_directory(frozen_dir, world, monkeypatch):
    path = aoa.aoa_path()
    path.unlink()
    path.mkdir()


def _aoa_other_vars(frozen_dir, world, monkeypatch):
    path = aoa.aoa_path()
    with np.load(path) as f:
        data = dict(f)
    data["vars"] = np.array(["a", "b"])
    with open(path, "wb") as out:
        np.savez(out, **data)


def _aoa_missing_key(frozen_dir, world, monkeypatch):
    path = aoa.aoa_path()
    with np.load(path) as f:
        data = {k: v for k, v in f.items() if k != "threshold"}
    with open(path, "wb") as out:
        np.savez(out, **data)


@pytest.mark.parametrize(
    ("setup", "reason"),
    [
        (_remove_pickle, "frozen model missing: m2_model.pkl"),
        (_garbage_aoa, "aoa unreadable: "),
        (_truncated_aoa, "aoa unreadable: "),
        (_aoa_directory, "aoa missing: run rovellons freeze aoa"),
        (_aoa_other_vars, "aoa unreadable: "),
        (_aoa_missing_key, "aoa unreadable: "),
    ],
)
def test_missing_or_unreadable_frozen_files_block(world, frozen_dir, monkeypatch, setup, reason):
    setup(frozen_dir, world, monkeypatch)
    with pytest.raises(update.UpdateBlocked) as blocked:
        _run(world, date(2026, 11, 16), end=date(2026, 11, 15))
    run = fs.read_runs()[-1]
    assert run["status"] == "blocked" and run["reason"].startswith(reason)
    assert str(blocked.value) == run["reason"]
    assert fs.live_weeks() == [] and not (fs.root() / "hindcast").exists()


def test_the_run_log_records_the_checks_that_passed(world, monkeypatch):
    check = {"day": date(2026, 11, 3), "stations": 41, "share_within_tol": 0.95, "ok": True}
    filled = {"holes": [date(2026, 11, 3)], "filled": [date(2026, 11, 3)], "check": check}
    monkeypatch.setattr(rain_arms, "fill_holes", lambda: filled)
    log = _run(world, date(2026, 11, 16), end=date(2026, 11, 15))
    assert log["checks"] == {
        "reference_max_abs": 0.0,
        "xema_fill": {"day": "2026-11-03", "stations": 41, "share_within_tol": 0.95, "ok": True},
        "tail_overlap": None,  # no CDS tail on disk
        "live_archive": "no previous bundle",
    }
    assert log["inputs"]["xema_filled_days"] == ["2026-11-03"]
    assert fs.read_runs()[-1] == log
    assert "tail_overlap" in log  # the top-level field of the earlier logs stays


def test_a_blocked_log_keeps_the_checks_that_passed_before_it(world, frozen_dir):
    (frozen_dir / "bands.json").unlink()
    with pytest.raises(update.UpdateBlocked):
        _run(world, date(2026, 11, 16), end=date(2026, 11, 15))
    checks = fs.read_runs()[-1]["checks"]
    assert checks["reference_max_abs"] == 0.0 and checks["live_archive"] == "no previous bundle"


# --- the Open-Meteo temperature fill (ADR-0024) ---------------------------------------------------


def _om_tail(daily: pl.DataFrame, first: date, last: date, shift: float = 0.0) -> None:
    """An Open-Meteo tail file holding ``daily``'s temperatures (+ ``shift``) on ``first`` …
    ``last`` for both points."""
    tail = daily.filter(pl.col("date").is_between(first, last)).select(
        "point_id",
        "date",
        pl.col("tmax_c") + shift,
        pl.col("tmin_c") + shift,
        pl.lit(None).alias("fetched_at"),
    )
    tail.cast(openmeteo.TAIL_SCHEMA).write_parquet(openmeteo.tail_path())


def test_the_fill_publishes_a_week_early_and_records_its_days(world, daily):
    _run(world, date(2026, 11, 13), end=date(2026, 11, 12))
    assert fs.live_weeks()[-1] == date(2026, 11, 9)
    # Tuesday 17: rain complete to Sunday 15, ERA5-Land still ends on Thursday 12
    world.rain_end = date(2026, 11, 15)
    _om_tail(daily, date(2026, 11, 13), date(2026, 11, 16))
    log = _run(world, date(2026, 11, 17))
    assert log["status"] == "published" and log["live_written"] == ["2026-11-16"]
    assert log["waiting"] is None
    assert log["inputs"]["temp_fill"] == {
        "source": openmeteo.SOURCE,
        "first": "2026-11-13",
        "last": "2026-11-15",
        "days": 3,
    }
    live = pl.read_parquet(fs.live_path(date(2026, 11, 16)))
    assert set(live["temp_filled_days"]) == {3}
    assert set(live["temp_fill_source"]) == {openmeteo.SOURCE}
    earlier = pl.read_parquet(fs.live_path(date(2026, 11, 9)))
    assert set(earlier["temp_filled_days"]) == {0}
    assert earlier["temp_fill_source"].null_count() == earlier.height
    manifest = json.loads((bundle.bundle_dir() / "manifest.json").read_text())
    assert manifest["data_through"]["temperature_fill"] == "2026-11-15"
    assert manifest["data_through"]["era5land"] == "2026-11-12"
    assert any("Open-Meteo" in a for a in manifest["attribution"])
    assert bundle.validate(bundle.bundle_dir()) == []


def test_era5land_replaces_the_filled_days_but_the_live_file_stays(world, daily):
    world.rain_end, world.weather_end, world.edh_end = (
        date(2026, 11, 15),
        date(2026, 11, 12),
        date(2026, 11, 12),
    )
    _om_tail(daily, date(2026, 11, 13), date(2026, 11, 15), shift=2.0)  # IFS 2 K warmer
    _run(world, date(2026, 11, 17))
    week = date(2026, 11, 16)
    before = fs.live_path(week).read_bytes()
    filled = pl.read_parquet(fs.hindcast_path(2026)).filter(pl.col("week_start") == week)
    # ERA5-Land arrives: the hindcast takes its values, the live file keeps the filled ones
    world.weather_end = world.edh_end = date(2026, 11, 15)
    log = _run(world, date(2026, 11, 18))
    assert log["inputs"]["temp_fill"] is None
    hind = pl.read_parquet(fs.hindcast_path(2026)).filter(pl.col("week_start") == week)
    assert not np.allclose(hind["c_tmax"].to_numpy(), filled["c_tmax"].to_numpy())
    assert fs.live_path(week).read_bytes() == before
    live = pl.read_parquet(fs.live_path(week))
    assert np.allclose(live["c_tmax"].to_numpy(), filled["c_tmax"].to_numpy())


def test_a_fill_error_leaves_the_run_on_era5land(world, daily, monkeypatch):
    world.rain_end, world.weather_end, world.edh_end = (
        date(2026, 11, 15),
        date(2026, 11, 12),
        date(2026, 11, 12),
    )
    _om_tail(daily, date(2026, 11, 13), date(2026, 11, 15))

    def broken(*args, **kwargs):
        raise OSError("tail unreadable")

    def down(today):
        raise RuntimeError("Open-Meteo is down")

    monkeypatch.setattr(openmeteo, "fill", broken)
    monkeypatch.setattr(openmeteo, "fetch_tail", down)
    log = _run(world, date(2026, 11, 17))
    assert log["status"] == "published" and log["last_week"] == "2026-11-09"
    assert log["fetch_errors"] == {
        "openmeteo": "RuntimeError: Open-Meteo is down",
        "openmeteo_fill": "OSError: tail unreadable",
    }
    assert log["inputs"]["temp_fill"] is None
    assert "temperature (ERA5-Land) ends 2026-11-12" in log["waiting"]
