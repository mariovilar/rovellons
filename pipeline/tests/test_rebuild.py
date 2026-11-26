"""``rovellons rebuild`` (ADR-0021, ADR-0022): the offline orchestration test.

The world is the one of ``test_update`` (six frozen cells, a small fitted M2, a hand-made AOA).
Every ingest and network function is replaced by a recorder that writes the small synthetic file
the next step needs, so the whole chain runs in a fresh data root without a network.
"""

import hashlib
import json
import os
import re
import shutil
from datetime import UTC, date, datetime
from pathlib import Path

import numpy as np
import polars as pl
import pytest

from rovellons import (
    aoa,
    bundle,
    cli,
    frozen,
    paths,
    rain_arms,
    rebuild,
    splits,
    table,
    terrain,
    update,
)
from rovellons import forecast_store as fs
from rovellons.ingest import boundary, dem, era5land, gbif, xema

from . import test_update as tu
from .conftest import _write_gbif
from .test_forecast import _model_rows, _write_rain

# Fixtures of test_update, under the same names, so pytest finds them in this module too.
world, gam, daily = tu.world, tu.gam, tu.daily

pytestmark = pytest.mark.filterwarnings("ignore:Bitwise inversion:DeprecationWarning:pygam")

ORDER = [
    "boundary",
    "dem",
    "gbif_fetch deliciosi K1",
    "gbif_fetch fungi K2",
    "precip",
    "temp",
    "xema",
    "table",
    "elevation",
    "folds",
    "rain",
    "fit",
    "aoa_fit",
    "gbif_request deliciosi",
    "gbif_request fungi",
    "gbif_fetch deliciosi NEW-deliciosi",
    "gbif_fetch fungi NEW-fungi",
    "update",
    "table",  # the update's own table build, with the newest downloads
]


def _spy(monkeypatch, calls, module, name, label, then=None, result=None):
    original = getattr(module, name)

    def fn(*args, **kwargs):
        calls.append(label(*args, **kwargs) if callable(label) else label)
        if then is not None:
            then(*args, **kwargs)
        return original(*args, **kwargs) if result is None else result(*args, **kwargs)

    monkeypatch.setattr(module, name, fn)


def _write_xema_raw(*_a, **_k):
    pl.DataFrame(
        {
            "codi_estacio": ["X1"],
            "data_lectura": [date(2026, 11, 1)],
            "valor": [0.0],
            "estat": pl.Series([None], dtype=pl.String),
        }
    ).write_parquet(paths.raw("xema") / "daily_1300.parquet")


def _write_gbif_archive(query, key):
    if not (paths.data_root() / "raw" / "gbif" / query / key).exists():
        _write_gbif(paths.data_root(), query, key, [])


def _write_folds(*_a, **_k):
    cells = frozen.cells().select("cell", "clim_tmax")
    cells.write_parquet(paths.processed() / "h3r7_folds.parquet")


def _write_rain_file(end, **_k):
    _write_rain(end, first_day=tu.RAIN_START)


@pytest.fixture
def stations(world):
    frozen._write("xema_stations", ["a", "b"])


@pytest.fixture
def rb(world, stations, monkeypatch, tmp_path):
    """The world plus recorders for every step of the rebuild; ``rb.root`` is a new data root."""
    world.root = tmp_path / "rebuilt"
    world.rebuilt_calls = calls = []
    rows = _model_rows(300, 1, date(2020, 9, 7))
    monkeypatch.setattr(frozen, "_training_rows", lambda: rows)
    training = {"seasons_max": 2022, "rows": 300, "presence_cell_weeks": int(rows["pres"].sum())}
    frozen._write("manifest", frozen.manifest() | {"training": training})
    monkeypatch.setattr(frozen, "_stations", lambda: ["b", "a"])
    spy = lambda module, name, label, **kw: _spy(  # noqa: E731
        monkeypatch, calls, module, name, label, **kw
    )
    none = lambda *a, **k: None  # noqa: E731
    spy(boundary, "download", "boundary", result=none)
    spy(dem, "fetch", "dem", result=none)
    spy(
        gbif, "fetch", lambda q, key: f"gbif_fetch {q} {key}", then=_write_gbif_archive, result=none
    )
    spy(gbif, "request", lambda q: f"gbif_request {q}", result=lambda q: f"NEW-{q}")
    spy(era5land, "fetch_precip", "precip", result=none)
    spy(era5land, "fetch_temperature", "temp", result=none)
    spy(xema, "fetch", "xema", then=_write_xema_raw, result=none)
    spy(table, "build", "table")
    spy(terrain, "build", "elevation", result=none)
    spy(splits, "build", "folds", then=_write_folds, result=none)
    spy(rain_arms, "build_xema", "rain", then=_write_rain_file, result=none)
    spy(frozen, "fit_m2", "fit")
    spy(aoa, "fit", "aoa_fit", result=lambda rows: tu.AOA_MODEL)
    spy(update, "run", "update")
    return world


def _logs(root: Path) -> list[dict]:
    files = sorted((root / "forecast" / "runs").glob("rebuild-*.json"))
    return [json.loads(f.read_text()) for f in files]


def _different_model(monkeypatch):
    other, _ = frozen.fit_m2(_model_rows(300, 2, date(2020, 9, 7)))
    monkeypatch.setattr(frozen, "fit_m2", lambda rows=None: (other, {"rows": 300, "pres": 1}))


# --- compare ----------------------------------------------------------------------------------


def test_compare_ok_and_mismatch(world, gam, stations):
    cells = frozen.cells().select("cell", "clim_tmax")
    ok = rebuild.compare(gam, cells, ["b", "a"])
    assert ok == {
        "reference_max_abs": 0.0,
        "clim_tmax_max_abs": 0.0,
        "stations_equal": True,
        "ok": True,
    }

    path = frozen.frozen_dir() / "reference.json"
    ref = json.loads(path.read_text())
    ref["rows"][0]["p"] += 1e-6
    path.write_text(json.dumps(ref))
    off = rebuild.compare(gam, cells, ["a", "b"])
    assert off["ok"] is False and 9e-7 < off["reference_max_abs"] < 1.1e-6

    shifted = cells.with_columns(
        pl.col("clim_tmax") + np.where(np.arange(cells.height) == 0, 1e-6, 0)
    )
    assert rebuild.compare(gam, shifted, ["a", "b"])["ok"] is False
    assert rebuild.compare(gam, shifted, ["a", "b"])["clim_tmax_max_abs"] == pytest.approx(1e-6)


def test_compare_flags_stations_and_cells(world, gam, stations):
    cells = frozen.cells().select("cell", "clim_tmax")
    assert rebuild.compare(gam, cells, ["a"])["stations_equal"] is False
    assert rebuild.compare(gam, cells, ["a"])["ok"] is False
    fewer = rebuild.compare(gam, cells.head(3), ["a", "b"])
    assert fewer["ok"] is False and fewer["clim_tmax_max_abs"] is None
    assert "cell sets differ" in fewer["clim_tmax_note"]


# --- the run ----------------------------------------------------------------------------------


def test_rebuild_runs_the_steps_in_order(rb, monkeypatch):
    before = os.environ["ROVELLONS_DATA"]
    chunk = 77
    log = rebuild.run(rb.root, chunk_days=chunk)
    assert rb.rebuilt_calls == ORDER
    assert os.environ["ROVELLONS_DATA"] == before
    assert log["status"] == "ok" and log["accepted_differences"] is False
    assert log["comparison"]["ok"] is True
    assert log["update"]["status"] == "published" and log["update"]["run_id"]
    assert [s["step"] for s in log["steps"]] == [
        "boundary_dem",
        "gbif_frozen",
        "era5land",
        "xema",
        "table",
        "elevation",
        "folds",
        "rain",
        "refit",
        "model_and_aoa",
        "gbif_newest",
        "update",
    ]
    assert all(s["seconds"] >= 0 and s["peak_rss_bytes_so_far"] > 1e6 for s in log["steps"])
    assert all("peak_rss_bytes" not in s for s in log["steps"])

    saved = _logs(rb.root)
    assert len(saved) == 1 and saved[0]["run_id"] == log["run_id"]
    assert saved[0]["update"] == log["update"]
    model = rb.root / "forecast" / "model"
    side = json.loads((model / "m2_model.rebuilt.json").read_text())
    assert side["pickle_sha256"] == frozen._sha256(model / "m2_model.pkl")
    assert side["accepted_differences"] is False and side["stations_equal"] is True
    assert (model / "aoa.npz").is_file()
    update_log = rb.root / "forecast" / "runs" / f"{log['update']['run_id']}.json"
    assert json.loads(update_log.read_text())["status"] == "published"


def test_rebuild_uses_the_frozen_keys_stations_and_end(rb, monkeypatch):
    seen = {}
    original = table.build

    def build(today=None, gbif_keys=None):
        seen.setdefault("keys", gbif_keys)
        return original(today, gbif_keys)

    monkeypatch.setattr(table, "build", build)

    def rain(end, stations=None, chunk_days=None, cell_chunk=None):
        seen["rain"] = (end, stations, chunk_days, cell_chunk)
        _write_rain_file(end)

    monkeypatch.setattr(rain_arms, "build_xema", rain)
    rebuild.run(rb.root)
    assert seen["keys"] == {"deliciosi": "K1", "fungi": "K2"}
    assert seen["rain"] == (date(2026, 7, 31), ["a", "b"], 1500, rebuild.CELL_CHUNK)
    assert rebuild.CELL_CHUNK == rain_arms.FROZEN_CELL_CHUNK  # one number, not two


def test_rebuild_refuses_a_data_root_that_holds_state(rb, tmp_path):
    before = os.environ["ROVELLONS_DATA"]
    (rb.root / "raw").mkdir(parents=True)
    with pytest.raises(ValueError, match="not empty"):
        rebuild.run(rb.root)
    assert rb.rebuilt_calls == [] and os.environ["ROVELLONS_DATA"] == before
    empty = tmp_path / "empty"
    empty.mkdir()
    assert rebuild.run(empty)["status"] == "ok"


def test_rebuild_restores_the_data_root_after_an_error_and_logs_it(rb, monkeypatch):
    before = os.environ["ROVELLONS_DATA"]
    monkeypatch.setenv("GBIF_PWD", "hunter2-secret")

    def boom():
        raise RuntimeError("cannot reach https://user:hunter2-secret@example.org")

    monkeypatch.setattr(dem, "fetch", boom)
    with pytest.raises(RuntimeError):
        rebuild.run(rb.root)
    assert os.environ["ROVELLONS_DATA"] == before
    (log,) = _logs(rb.root)
    assert log["status"] == "failed" and log["failed_step"] == "boundary_dem"
    assert "hunter2" not in json.dumps(log)
    assert "update" not in rb.rebuilt_calls


def _small_reference_shift(delta: float = 1e-5) -> None:
    path = frozen.frozen_dir() / "reference.json"
    ref = json.loads(path.read_text())
    ref["rows"][0]["p"] += delta
    path.write_text(json.dumps(ref))


def _strict(text: str):
    """Parse strict JSON: NaN and Infinity are errors."""

    def refuse(constant):
        raise ValueError(f"not strict JSON: {constant}")

    return json.loads(text, parse_constant=refuse)


def _other_pickle_bytes(monkeypatch):
    """A refit that pickles to other bytes, as on another machine: the committed hash no longer
    matches, so ``frozen.load`` goes through the sidecar."""
    refit = frozen.fit_m2

    def marked(rows=None):
        gam, info = refit(rows)
        gam.rebuilt_on = "another machine"
        return gam, info

    monkeypatch.setattr(frozen, "fit_m2", marked)


def test_rebuild_stops_on_mismatch_unless_accepted(rb, monkeypatch, tmp_path):
    _small_reference_shift()
    _other_pickle_bytes(monkeypatch)
    with pytest.raises(rebuild.RebuildMismatch) as stop:
        rebuild.run(rb.root)
    (log,) = _logs(rb.root)
    assert log["status"] == "mismatch" and log["accepted_differences"] is False
    assert log["comparison"]["ok"] is False and log["comparison"]["reference_max_abs"] > 1e-9
    worst = log["comparison"]["largest_differences"]
    assert len(worst) == 5
    assert set(worst[0]) == {"cell", "week_start", "expected", "got"}
    gaps = [abs(r["expected"] - r["got"]) for r in worst]
    assert gaps == sorted(gaps, reverse=True)
    assert gaps[0] == pytest.approx(log["comparison"]["reference_max_abs"])
    assert stop.value.log["run_id"] == log["run_id"]
    assert "aoa_fit" not in rb.rebuilt_calls and "update" not in rb.rebuilt_calls
    assert not (rb.root / "forecast" / "model" / "m2_model.pkl").exists()

    again = tmp_path / "again"
    done = rebuild.run(again, accept_differences=True)
    assert done["status"] == "ok" and done["accepted_differences"] is True
    assert "changelog.md" in done["reminder"]
    (log2,) = _logs(again)
    assert log2["accepted_differences"] is True
    side = json.loads((again / "forecast" / "model" / "m2_model.rebuilt.json").read_text())
    assert side["accepted_differences"] is True
    assert side["reference_max_abs"] == pytest.approx(log["comparison"]["reference_max_abs"])
    # the final update loaded the rebuilt model through the sidecar's tolerance
    assert done["update"]["status"] == "published"


def test_rebuild_records_a_blocked_final_update(rb, monkeypatch):
    def blocked(*_a, **_k):
        raise update.UpdateBlocked(
            "temperature tail missing", {"run_id": "R9", "status": "blocked"}
        )

    monkeypatch.setattr(update, "run", blocked)
    with pytest.raises(update.UpdateBlocked):
        rebuild.run(rb.root)
    (log,) = _logs(rb.root)
    assert log["status"] == "blocked"
    assert log["update"] == {
        "run_id": "R9",
        "status": "blocked",
        "reason": "temperature tail missing",
    }


def test_rebuild_never_calls_final(rb, monkeypatch):
    from rovellons import final

    def forbidden(*_a, **_k):
        raise AssertionError("the final evaluation must never run")

    monkeypatch.setattr(final, "run", forbidden)
    assert rebuild.run(rb.root)["status"] == "ok"
    source = Path(rebuild.__file__).read_text()
    assert not re.search(
        r"^\s*(import|from)\s+rovellons(\.final|\s+import\s+.*\bfinal\b)", source, re.M
    )


# --- the command line -------------------------------------------------------------------------


def test_cli_rebuild_prints_a_summary(rb, capsys):
    cli.main(["rebuild", "--root", str(rb.root), "--chunk-days", "50"])
    out = json.loads(capsys.readouterr().out)
    assert out["status"] == "ok" and out["comparison"]["ok"] is True
    assert out["update"]["status"] == "published"


def test_cli_rebuild_exit_code_3_on_mismatch(rb, capsys):
    _small_reference_shift()
    with pytest.raises(SystemExit) as stop:
        cli.main(["rebuild", "--root", str(rb.root)])
    assert stop.value.code == 3
    assert json.loads(capsys.readouterr().out)["status"] == "mismatch"


def test_cli_rebuild_exit_code_2_when_the_update_is_blocked(rb, monkeypatch, capsys):
    def blocked(*_a, **_k):
        raise update.UpdateBlocked("nope", {"run_id": "R1", "status": "blocked"})

    monkeypatch.setattr(update, "run", blocked)
    with pytest.raises(SystemExit) as stop:
        cli.main(["rebuild", "--root", str(rb.root)])
    assert stop.value.code == 2
    assert json.loads(capsys.readouterr().out)["status"] == "blocked"


# --- fix round 1: limits of --accept-differences, interruption, strict JSON ----------------------


def test_accept_differences_refuses_a_difference_above_the_cap(rb, monkeypatch):
    _different_model(monkeypatch)  # reference predictions far above ACCEPT_MAX
    with pytest.raises(rebuild.RebuildMismatch):
        rebuild.run(rb.root, accept_differences=True)
    (log,) = _logs(rb.root)
    assert log["status"] == "mismatch" and log["accepted_differences"] is False
    assert log["comparison"]["reference_max_abs"] > frozen.ACCEPT_MAX
    assert "aoa_fit" not in rb.rebuilt_calls and "update" not in rb.rebuilt_calls
    assert not (rb.root / "forecast" / "model" / "m2_model.pkl").exists()


def test_accept_differences_refuses_other_stations(rb, monkeypatch):
    monkeypatch.setattr(frozen, "_stations", lambda: ["a"])
    with pytest.raises(rebuild.RebuildMismatch, match="stations"):
        rebuild.run(rb.root, accept_differences=True)
    (log,) = _logs(rb.root)
    assert log["status"] == "mismatch" and log["comparison"]["stations_equal"] is False
    assert "update" not in rb.rebuilt_calls


def test_an_interrupt_is_logged_and_the_data_root_restored(rb, monkeypatch):
    before = os.environ["ROVELLONS_DATA"]

    def stop(*_a, **_k):
        raise KeyboardInterrupt

    monkeypatch.setattr(dem, "fetch", stop)
    with pytest.raises(KeyboardInterrupt):
        rebuild.run(rb.root)
    (log,) = _logs(rb.root)
    assert log["status"] == "interrupted" and log["failed_step"] == "boundary_dem"
    assert os.environ["ROVELLONS_DATA"] == before


def test_logs_and_sidecar_are_strict_json_when_the_cells_differ(rb, monkeypatch):
    def fewer(*_a, **_k):
        frozen.cells().select("cell", "clim_tmax").head(3).write_parquet(
            paths.processed() / "h3r7_folds.parquet"
        )

    monkeypatch.setattr(splits, "build", fewer)
    with pytest.raises(rebuild.RebuildMismatch):
        rebuild.run(rb.root)
    log = _strict(next((rb.root / "forecast" / "runs").glob("rebuild-*.json")).read_text())
    assert log["comparison"]["clim_tmax_max_abs"] is None
    assert "cell sets differ" in log["comparison"]["clim_tmax_note"]

    accepted = rb.root.with_name("accepted")
    with pytest.raises(rebuild.RebuildMismatch, match="clim_tmax"):
        rebuild.run(accepted, accept_differences=True)
    log = _strict(next((accepted / "forecast" / "runs").glob("rebuild-*.json")).read_text())
    assert log["status"] == "mismatch" and log["accepted_differences"] is False
    assert not (accepted / "forecast" / "model" / "m2_model.rebuilt.json").exists()
    assert not (accepted / "forecast" / "model" / "m2_model.pkl").exists()


# --- final review: --accept-differences bounds the cells; the AOA fit needs the pinned table -----


def test_accept_differences_refuses_a_clim_tmax_difference_above_tolerance(rb, monkeypatch):
    def shifted(*_a, **_k):
        cells = frozen.cells().select("cell", "clim_tmax")
        bump = np.where(np.arange(cells.height) == 0, 1e-6, 0.0)
        cells.with_columns(pl.col("clim_tmax") + bump).write_parquet(
            paths.processed() / "h3r7_folds.parquet"
        )

    monkeypatch.setattr(splits, "build", shifted)
    with pytest.raises(rebuild.RebuildMismatch, match="clim_tmax"):
        rebuild.run(rb.root, accept_differences=True)
    (log,) = _logs(rb.root)
    assert log["comparison"]["clim_tmax_max_abs"] == pytest.approx(1e-6)
    assert "aoa_fit" not in rb.rebuilt_calls and "update" not in rb.rebuilt_calls


def test_unacceptable_needs_a_bounded_clim_tmax_difference():
    base = {"stations_equal": True, "reference_max_abs": 1e-6, "clim_tmax_max_abs": 0.0}
    assert rebuild._unacceptable(base) is None
    assert rebuild._unacceptable(base | {"clim_tmax_max_abs": frozen.REFERENCE_TOL}) is None
    for clim in (None, 2 * frozen.REFERENCE_TOL):
        assert "clim_tmax" in rebuild._unacceptable(base | {"clim_tmax_max_abs": clim})


def test_rebuild_refuses_an_aoa_fit_on_other_training_rows(rb):
    committed = frozen.manifest()
    committed["training"]["rows"] = 299
    frozen._write("manifest", committed)
    with pytest.raises(rebuild.RebuildFailed, match="training counts") as stop:
        rebuild.run(rb.root)
    assert isinstance(stop.value.__cause__, frozen.TrainingMismatch)
    (log,) = _logs(rb.root)
    assert log["status"] == "failed" and log["failed_step"] == "model_and_aoa"
    assert "training counts" in log["reason"]
    assert stop.value.log["run_id"] == log["run_id"]
    assert "aoa_fit" not in rb.rebuilt_calls and "update" not in rb.rebuilt_calls
    model = rb.root / "forecast" / "model"
    assert not (model / "m2_model.pkl").exists() and not (model / "aoa.npz").exists()


def test_cli_rebuild_reports_a_training_mismatch_as_a_failed_step(rb, capsys):
    committed = frozen.manifest()
    committed["training"]["rows"] = 299
    frozen._write("manifest", committed)
    with pytest.raises(SystemExit) as stop:
        cli.main(["rebuild", "--root", str(rb.root)])
    assert stop.value.code == 1
    out = json.loads(capsys.readouterr().out)
    assert out["status"] == "failed" and out["failed_step"] == "model_and_aoa"
    assert "training counts" in out["reason"]


# --- --live-from: a rebuild keeps the live archive (ADR-0023 open point 10) ---------------------

ARCHIVE_WEEK = "2026-09-07"


def _archive(w: tu.World, tmp_path: Path) -> Path:
    """A live archive as published on 2026-11-09: the store's ``live/`` and the ``manifest.json``
    of the bundle written with it, from an update of the world's own data root."""
    tu._run(w, date(2026, 11, 9), end=date(2026, 11, 8))
    source = tmp_path / "archive"
    shutil.copytree(fs.root() / "live", source / "live")
    shutil.copy2(bundle.bundle_dir() / "manifest.json", source / "manifest.json")
    w.rebuilt_calls.clear()
    w.rain_end = w.weather_end = w.edh_end = date(2026, 11, 15)
    w.now = datetime(2026, 11, 16, 8, tzinfo=UTC)
    return source


def _hashes(source: Path) -> dict[str, str]:
    return json.loads((source / "manifest.json").read_text())["live_sha256"]


def test_rebuild_live_from_copies_the_archive_and_writes_only_the_weeks_it_lacks(rb, tmp_path):
    source = _archive(rb, tmp_path)
    weeks = _hashes(source)
    assert len(weeks) == 15 and min(weeks) == "2026-08-03" and max(weeks) == "2026-11-09"
    before = {f.name: f.read_bytes() for f in (source / "live").iterdir()}
    log = rebuild.run(rb.root, live_from=source)
    assert log["status"] == "ok" and log["live_copied"] == sorted(weeks)
    assert [s["step"] for s in log["steps"]][:2] == ["live_archive", "boundary_dem"]
    live = rb.root / "forecast" / "live"
    for name, data in before.items():
        assert (live / name).read_bytes() == data, name
    runs = rb.root / "forecast" / "runs"
    final = json.loads((runs / f"{log['update']['run_id']}.json").read_text())
    assert final["status"] == "published" and final["live_written"] == ["2026-11-16"]
    published = _hashes(rb.root / "forecast" / "bundle")
    assert {k: published[k] for k in weeks} == weeks


def test_rebuild_without_live_from_copies_nothing(rb):
    log = rebuild.run(rb.root)
    assert log["live_copied"] is None
    assert "live_archive" not in [s["step"] for s in log["steps"]]


@pytest.mark.parametrize(
    ("damage", "match"),
    [
        ("missing", rf"week {ARCHIVE_WEEK}.*missing"),
        ("different", rf"week {ARCHIVE_WEEK}.*differ"),
        ("unlisted", r"week 2026-11-16.*not in the manifest"),
        ("no manifest", r"manifest\.json"),
    ],
)
def test_rebuild_live_from_refuses_an_archive_that_does_not_match_its_manifest(
    rb, tmp_path, damage, match
):
    source = _archive(rb, tmp_path)
    target = source / "live" / f"week={ARCHIVE_WEEK}.parquet"
    if damage == "missing":
        target.unlink()
    elif damage == "different":
        target.write_bytes(target.read_bytes() + b"\0")
    elif damage == "unlisted":
        shutil.copy2(target, source / "live" / "week=2026-11-16.parquet")
    else:
        (source / "manifest.json").unlink()
    with pytest.raises(rebuild.RebuildFailed, match=match) as stop:
        rebuild.run(rb.root, live_from=source)
    (log,) = _logs(rb.root)
    assert log["status"] == "failed" and log["failed_step"] == "live_archive"
    assert stop.value.log["run_id"] == log["run_id"]
    assert rb.rebuilt_calls == []  # refused before any step, so before the final update
    assert log["live_copied"] == []
    live = rb.root / "forecast" / "live"
    assert not live.exists() or not any(live.iterdir())


def test_rebuild_live_from_logs_the_weeks_copied_before_a_failure(rb, tmp_path, monkeypatch):
    source = _archive(rb, tmp_path)
    real = fs._publish_new
    done = []

    def fails_on_the_third(write, dest):
        if dest.parent.name != "live":  # the run log goes through the same helper
            return real(write, dest)
        if len(done) == 2:
            raise OSError("disk full")
        real(write, dest)
        done.append(dest.name)

    monkeypatch.setattr(fs, "_publish_new", fails_on_the_third)
    with pytest.raises(OSError, match="disk full"):
        rebuild.run(rb.root, live_from=source)
    (log,) = _logs(rb.root)
    assert log["status"] == "failed" and log["failed_step"] == "live_archive"
    assert log["live_copied"] == ["2026-08-03", "2026-08-10"]
    landed = sorted(f.name for f in (rb.root / "forecast" / "live").iterdir())
    assert landed == ["week=2026-08-03.parquet", "week=2026-08-10.parquet"] == sorted(done)


def test_cli_rebuild_passes_live_from(rb, tmp_path, capsys):
    source = _archive(rb, tmp_path)
    cli.main(["rebuild", "--root", str(rb.root), "--live-from", str(source)])
    assert json.loads(capsys.readouterr().out)["status"] == "ok"
    for f in (source / "live").iterdir():
        assert (rb.root / "forecast" / "live" / f.name).read_bytes() == f.read_bytes()


# --- --static-from: the ICGC inputs come from the bucket, not from datacloud.icgc.cat ----------

STATIC_FILES = {"raw/boundary/b.zip": b"boundary bytes", "raw/dem/d.nc": b"dem bytes"}


@pytest.fixture
def static(tmp_path, monkeypatch):
    """Two small files in the data-root layout and ``STATIC_INPUTS`` pointing at their hashes."""
    src = tmp_path / "static"
    for rel, data in STATIC_FILES.items():
        (src / rel).parent.mkdir(parents=True, exist_ok=True)
        (src / rel).write_bytes(data)
    monkeypatch.setattr(
        rebuild,
        "STATIC_INPUTS",
        {rel: hashlib.sha256(data).hexdigest() for rel, data in STATIC_FILES.items()},
    )
    return src


def test_copy_static_copies_both_files_byte_identical(static, tmp_path, monkeypatch):
    root = tmp_path / "data"
    monkeypatch.setenv(rebuild.ENV, str(root))
    rebuild.copy_static(static)
    for rel, data in STATIC_FILES.items():
        assert (root / rel).read_bytes() == data


def test_copy_static_refuses_a_file_with_another_hash(static, tmp_path, monkeypatch):
    monkeypatch.setenv(rebuild.ENV, str(tmp_path / "data"))
    (static / "raw/dem/d.nc").write_bytes(b"other bytes")
    with pytest.raises(rebuild.StaticInputError, match=r"raw/dem/d\.nc"):
        rebuild.copy_static(static)


def test_copy_static_refuses_a_missing_file(static, tmp_path, monkeypatch):
    monkeypatch.setenv(rebuild.ENV, str(tmp_path / "data"))
    (static / "raw/boundary/b.zip").unlink()
    with pytest.raises(rebuild.StaticInputError, match=r"raw/boundary/b\.zip"):
        rebuild.copy_static(static)


def test_rebuild_static_from_copies_before_boundary_dem(rb, static):
    log = rebuild.run(rb.root, static_from=static)
    assert log["status"] == "ok"
    assert [s["step"] for s in log["steps"]][:2] == ["static_inputs", "boundary_dem"]
    for rel, data in STATIC_FILES.items():
        assert (rb.root / rel).read_bytes() == data


def test_rebuild_static_from_failure_is_logged_as_the_static_inputs_step(rb, static):
    (static / "raw/dem/d.nc").unlink()
    with pytest.raises(rebuild.StaticInputError, match=r"raw/dem/d\.nc"):
        rebuild.run(rb.root, static_from=static)
    (log,) = _logs(rb.root)
    assert log["status"] == "failed" and log["failed_step"] == "static_inputs"
    assert rb.rebuilt_calls == []


def test_rebuild_without_static_from_has_no_static_inputs_step(rb):
    log = rebuild.run(rb.root)
    assert "static_inputs" not in [s["step"] for s in log["steps"]]


def test_cli_rebuild_passes_static_from(rb, static, capsys):
    cli.main(["rebuild", "--root", str(rb.root), "--static-from", str(static)])
    assert json.loads(capsys.readouterr().out)["status"] == "ok"
    for rel, data in STATIC_FILES.items():
        assert (rb.root / rel).read_bytes() == data
