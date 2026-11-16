"""``rovellons rebuild`` (ADR-0021, ADR-0022): the offline orchestration test.

The world is the one of ``test_update`` (six frozen cells, a small fitted M2, a hand-made AOA).
Every ingest and network function is replaced by a recorder that writes the small synthetic file
the next step needs, so the whole chain runs in a fresh data root without a network.
"""

import json
import os
import re
from datetime import date
from pathlib import Path

import numpy as np
import polars as pl
import pytest

from rovellons import aoa, cli, frozen, paths, rain_arms, rebuild, splits, table, terrain, update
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
    with pytest.raises(frozen.TrainingMismatch, match="training counts"):
        rebuild.run(rb.root)
    (log,) = _logs(rb.root)
    assert log["status"] == "failed" and log["failed_step"] == "model_and_aoa"
    assert "aoa_fit" not in rb.rebuilt_calls and "update" not in rb.rebuilt_calls
    model = rb.root / "forecast" / "model"
    assert not (model / "m2_model.pkl").exists() and not (model / "aoa.npz").exists()
