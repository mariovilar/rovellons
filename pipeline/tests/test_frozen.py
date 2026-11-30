"""Frozen M2 artifact (ADR-0022): freeze, load, reference check and the frozen inputs."""

import json
import math
import pickle
from datetime import date, timedelta

import h3
import numpy as np
import polars as pl
import pytest

from rovellons import frozen

pytestmark = pytest.mark.filterwarnings("ignore:Bitwise inversion:DeprecationWarning:pygam")

CELLS = sorted(h3.str_to_int(h3.latlng_to_cell(41.0 + 0.05 * i, 1.5, 7)) for i in range(6))


def _rows(n: int, seed: int, first_week: date) -> pl.DataFrame:
    rng = np.random.default_rng(seed)
    weeks = [first_week + timedelta(weeks=int(i)) for i in rng.integers(0, 12, n)]
    tmax = rng.normal(22, 4, n)
    k = rng.binomial(3, 1 / (1 + np.exp(-(tmax - 22) / 4 - 1.5)))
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


@pytest.fixture
def synthetic(frozen_dir, monkeypatch):
    train = _rows(300, 1, date(2020, 9, 7))
    later = _rows(150, 2, date(2024, 9, 2))
    monkeypatch.setattr(frozen, "_training_rows", lambda: train)
    monkeypatch.setattr(frozen, "_later_rows", lambda: later)
    monkeypatch.setattr(frozen, "_stations", lambda: ["b", "a"])
    monkeypatch.setattr(frozen, "_armb", lambda: {"variant": "x", "n_event": 20, "f_max": 0.6})
    monkeypatch.setattr(frozen, "_cell_inputs", lambda: _cell_frames())
    monkeypatch.setattr(frozen, "_input_hashes", lambda: {"rain_xema.nc": "0" * 64})
    monkeypatch.setattr(frozen, "_gbif", lambda: {"deliciosi": {"doi": "d", "key": "k"}})
    return frozen_dir


def _cell_frames():
    folds = pl.DataFrame(
        {"cell": pl.Series(CELLS, dtype=pl.UInt64), "clim_tmax": np.linspace(15, 21, len(CELLS))}
    )
    basal = pl.DataFrame(
        {
            "cell": pl.Series(CELLS[:3], dtype=pl.UInt64),
            "n_mask_px": pl.Series([0, 10, 10_000_000], dtype=pl.Int32),
        }
    )
    return folds, basal


def test_freeze_then_load_round_trips(synthetic):
    manifest = frozen.freeze()
    assert manifest["training"]["rows"] == 300
    ref = json.loads((synthetic / "reference.json").read_text())
    assert len(ref["rows"]) == 200
    loaded = frozen.load()
    X = np.array([r["x"] for r in ref["rows"]])
    p = np.array([r["p"] for r in ref["rows"]])
    assert np.max(np.abs(loaded.gam.predict_proba(X) - p)) <= 1e-12
    assert loaded.smooth == frozen.SMOOTH and loaded.lams == frozen.LAMS


def test_training_rows_are_the_fit_rows(synthetic):
    rows = frozen.training_rows()
    assert rows.height == frozen.fit_m2()[1]["rows"] == 300


def test_frozen_files_and_inputs(synthetic):
    frozen.freeze()
    assert frozen.xema_stations() == ["a", "b"]
    assert frozen.armb_params().n_event == 20
    cells = frozen.cells()
    assert cells.columns == ["cell", "h3", "clim_tmax", "forest_share"]
    assert cells["cell"].dtype == pl.UInt64 and cells["cell"].is_sorted()
    assert cells.height == len(CELLS)
    text = (synthetic / "cells.json").read_text()
    assert text.endswith("\n") and "\n  " not in text
    for name in ("manifest", "reference", "xema_stations", "armb_calibration"):
        assert (synthetic / f"{name}.json").read_text().endswith("\n")


def test_load_refuses_changed_pickle(synthetic):
    frozen.freeze()
    path = frozen.model_path()
    data = bytearray(path.read_bytes())
    data[-5] ^= 1
    path.write_bytes(bytes(data))
    with pytest.raises(frozen.FrozenMismatch):
        frozen.load()


def test_load_refuses_changed_reference(synthetic):
    frozen.freeze()
    path = synthetic / "reference.json"
    ref = json.loads(path.read_text())
    ref["rows"][0]["p"] += 1e-6
    path.write_text(json.dumps(ref, indent=2) + "\n")
    with pytest.raises(frozen.FrozenMismatch):
        frozen.load()


def test_forest_share_formula():
    folds, basal = _cell_frames()
    area = h3.cell_area(h3.int_to_str(CELLS[1]), "m^2")
    basal = basal.with_columns(
        pl.when(pl.col("cell") == CELLS[1])
        .then(pl.lit(math.ceil(area / 400)).cast(pl.Int32))
        .otherwise(pl.col("n_mask_px"))
        .alias("n_mask_px")
    )
    share = dict(zip(*frozen.build_cells(folds, basal).select("cell", "forest_share"), strict=True))
    assert share[CELLS[0]] == 0.0  # no mask pixels
    assert share[CELLS[1]] == 1.0  # n_mask_px * 400 reaches the cell area
    assert share[CELLS[2]] == 1.0  # capped at 1
    assert share[CELLS[5]] == 0.0  # absent from the basal-area table


def _icgc(rows: dict[int, tuple[int, int, int]]) -> pl.DataFrame:
    """ICGC counts (n221, n225, n_any) per cell index of CELLS."""
    return pl.DataFrame(
        {
            "cell": pl.Series([CELLS[i] for i in rows], dtype=pl.UInt64),
            "n221": pl.Series([v[0] for v in rows.values()], dtype=pl.Int32),
            "n225": pl.Series([v[1] for v in rows.values()], dtype=pl.Int32),
            "n_any": pl.Series([v[2] for v in rows.values()], dtype=pl.Int32),
        }
    )


def test_forest_share_is_hybrid_with_icgc_counts():
    folds, basal = _cell_frames()
    px = {i: h3.cell_area(h3.int_to_str(CELLS[i]), "m^2") / 400 for i in range(len(CELLS))}
    forest = _icgc(
        {
            0: (round(0.2 * px[0]), round(0.1 * px[0]), round(px[0])),  # fully covered
            1: (0, 0, round(px[1])),  # covered, no conifers: CORINE's share is not used
            2: (round(0.05 * px[2]), 0, round(0.25 * px[2])),  # a quarter covered
        }
    )
    share = dict(
        zip(*frozen.build_cells(folds, basal, forest).select("cell", "forest_share"), strict=True)
    )
    corine = dict(
        zip(*frozen.build_cells(folds, basal).select("cell", "forest_share"), strict=True)
    )
    assert share[CELLS[0]] == pytest.approx(0.3, abs=1e-3)
    assert share[CELLS[1]] == 0.0 and corine[CELLS[1]] > 0
    # CORINE gives cell 2 a share of 1; three quarters of it lie outside the map.
    assert share[CELLS[2]] == pytest.approx(0.05 + 0.75 * 1.0, abs=1e-3)
    assert share[CELLS[5]] == corine[CELLS[5]]  # absent from the ICGC table: CORINE alone


def test_freeze_cells_rewrites_only_the_forest_share(synthetic, monkeypatch):
    frozen.freeze()
    before = frozen.cells()
    folds, basal = _cell_frames()
    px0 = h3.cell_area(h3.int_to_str(CELLS[0]), "m^2") / 400
    forest = _icgc({0: (round(0.5 * px0), 0, round(px0))})
    monkeypatch.setattr(frozen, "_cell_inputs", lambda: (folds, basal, forest))
    out = frozen.freeze_cells()
    after = frozen.cells()
    assert after["cell"].equals(before["cell"]) and after["clim_tmax"].equals(before["clim_tmax"])
    share0 = after.filter(pl.col("cell") == CELLS[0])["forest_share"][0]
    assert share0 == pytest.approx(0.5, abs=1e-3)
    assert out["forest_after"] == out["forest_before"] + out["gained"] - out["lost"]


def test_freeze_cells_refuses_other_cells(synthetic, monkeypatch):
    frozen.freeze()
    folds, basal = _cell_frames()
    folds = folds.with_columns(pl.col("clim_tmax") + 1)
    monkeypatch.setattr(frozen, "_cell_inputs", lambda: (folds, basal, _icgc({})))
    with pytest.raises(frozen.FrozenMismatch, match="clim_tmax"):
        frozen.freeze_cells()


def test_forest_cells_threshold(synthetic):
    cells = pl.DataFrame(
        {
            "cell": pl.Series(CELLS[:3], dtype=pl.UInt64),
            "clim_tmax": [1.0, 2.0, 3.0],
            "forest_share": [0.0999, 0.10, 0.5],
        }
    )
    frozen.write_cells(cells)
    assert frozen.forest_cells()["forest_share"].to_list() == [0.10, 0.5]


# --- a rebuilt pickle (rebuild.py): sidecar m2_model.rebuilt.json ---------------------------------


def _rebuilt(synthetic, **sidecar):
    """Freeze, then replace the pickle by one with other bytes (protocol 4) and a sidecar."""
    frozen.freeze()
    path = frozen.model_path()
    gam = pickle.loads(path.read_bytes())  # noqa: S301 - written just above
    path.write_bytes(pickle.dumps(gam, protocol=4))
    meta = {
        "pickle_sha256": frozen._sha256(path),
        "created": "2026-11-13T10:00:00+00:00",
        "reference_max_abs": 0.0,
        "clim_tmax_max_abs": 0.0,
        "stations_equal": True,
        "accepted_differences": False,
    } | sidecar
    path.with_name("m2_model.rebuilt.json").write_text(json.dumps(meta))
    return path


def _shift_reference(synthetic, delta: float) -> None:
    path = synthetic / "reference.json"
    ref = json.loads(path.read_text())
    ref["rows"][0]["p"] += delta
    path.write_text(json.dumps(ref, indent=2) + "\n")


def test_load_refuses_other_pickle_without_sidecar(synthetic):
    path = _rebuilt(synthetic)
    path.with_name("m2_model.rebuilt.json").unlink()
    with pytest.raises(frozen.FrozenMismatch, match="pickle_sha256"):
        frozen.load()


def test_load_accepts_the_sidecar_pickle_and_keeps_the_committed_manifest(synthetic):
    path = _rebuilt(synthetic)
    committed = json.loads((synthetic / "manifest.json").read_text())
    assert frozen._sha256(path) != committed["pickle_sha256"]
    loaded = frozen.load()
    assert loaded.manifest == committed
    assert frozen.manifest() == committed


def test_load_refuses_a_pickle_that_matches_neither_hash(synthetic):
    path = _rebuilt(synthetic)
    data = bytearray(path.read_bytes())
    data[-5] ^= 1
    path.write_bytes(bytes(data))
    with pytest.raises(frozen.FrozenMismatch, match="pickle_sha256"):
        frozen.load()


def test_sidecar_does_not_loosen_the_reference_check(synthetic):
    _rebuilt(synthetic, reference_max_abs=1e-3, accepted_differences=False)
    _shift_reference(synthetic, 1e-6)
    with pytest.raises(frozen.FrozenMismatch, match="reference"):
        frozen.load()


def test_accepted_differences_allow_up_to_the_recorded_maximum(synthetic):
    _rebuilt(synthetic, reference_max_abs=2e-6, accepted_differences=True)
    _shift_reference(synthetic, 1e-6)
    assert frozen.load().gam is not None


def test_accepted_differences_refuse_more_than_the_recorded_maximum(synthetic):
    _rebuilt(synthetic, reference_max_abs=5e-7, accepted_differences=True)
    _shift_reference(synthetic, 1e-6)
    with pytest.raises(frozen.FrozenMismatch, match="reference"):
        frozen.load()


def test_committed_pickle_keeps_the_strict_tolerance_beside_a_sidecar(synthetic):
    frozen.freeze()
    path = frozen.model_path()
    meta = {"pickle_sha256": "0" * 64, "reference_max_abs": 1.0, "accepted_differences": True}
    path.with_name("m2_model.rebuilt.json").write_text(json.dumps(meta))
    _shift_reference(synthetic, 1e-6)
    with pytest.raises(frozen.FrozenMismatch, match="reference"):
        frozen.load()


# --- fix round 1: a sidecar is checked, and only when the committed hash differs ---------------


@pytest.mark.parametrize("text", ["{not json", "[]", '{"pickle_sha256": "x"}'])
def test_a_broken_sidecar_does_not_touch_the_committed_pickle(synthetic, text):
    frozen.freeze()
    frozen.sidecar_path().write_text(text)
    assert frozen.load().gam is not None


@pytest.mark.parametrize(
    "text",
    [
        "{not json",
        "[]",
        '{"pickle_sha256": "SHA"}',  # incomplete
        '{"pickle_sha256": "SHA", "reference_max_abs": "x", "stations_equal": true,'
        ' "accepted_differences": true}',
        '{"pickle_sha256": "SHA", "reference_max_abs": NaN, "stations_equal": true,'
        ' "accepted_differences": true}',
    ],
)
def test_a_broken_sidecar_for_another_pickle_is_a_frozen_mismatch(synthetic, text):
    path = _rebuilt(synthetic)
    sha = frozen._sha256(path)
    frozen.sidecar_path().write_text(text.replace("SHA", sha))
    with pytest.raises(frozen.FrozenMismatch, match="sidecar"):
        frozen.load()


def test_a_sidecar_with_other_stations_is_not_honoured(synthetic):
    _rebuilt(synthetic, stations_equal=False)
    with pytest.raises(frozen.FrozenMismatch, match="stations"):
        frozen.load()


def test_accepted_differences_are_capped(synthetic):
    _rebuilt(synthetic, reference_max_abs=2 * frozen.ACCEPT_MAX, accepted_differences=True)
    with pytest.raises(frozen.FrozenMismatch, match="frozen anew"):
        frozen.load()
    _rebuilt(synthetic, reference_max_abs=frozen.ACCEPT_MAX, accepted_differences=True)
    assert frozen.load().gam is not None


# --- final review: the loaded model's identity, a guarded freeze, a bounded sidecar -------------


def test_load_carries_the_committed_pickle_identity(synthetic):
    frozen.freeze()
    loaded = frozen.load()
    assert loaded.pickle_sha256 == frozen.manifest()["pickle_sha256"]
    assert loaded.accepted_differences is False
    assert loaded.reference_max_abs == frozen.check_reference(loaded.gam) <= frozen.REFERENCE_TOL
    assert frozen.accepted_differences(loaded.pickle_sha256) is False


def test_load_carries_the_sidecar_pickle_identity(synthetic):
    path = _rebuilt(synthetic, reference_max_abs=2e-6, accepted_differences=True)
    _shift_reference(synthetic, 1e-6)
    loaded = frozen.load()
    digest = frozen._sha256(path)
    assert loaded.pickle_sha256 == digest != loaded.manifest["pickle_sha256"]
    assert loaded.accepted_differences is True
    assert 9e-7 < loaded.reference_max_abs < 1.1e-6
    assert frozen.accepted_differences(digest) is True
    with pytest.raises(frozen.FrozenMismatch, match="sidecar"):
        frozen.accepted_differences("0" * 64)


@pytest.mark.parametrize("clim", [None, "x", True, float("inf")])
def test_a_sidecar_needs_a_finite_clim_tmax_difference(synthetic, clim):
    path = _rebuilt(synthetic)
    side = json.loads(frozen.sidecar_path().read_text()) | {"clim_tmax_max_abs": clim}
    frozen.sidecar_path().write_text(json.dumps(side))
    assert frozen._sha256(path) == side["pickle_sha256"]
    with pytest.raises(frozen.FrozenMismatch, match="clim_tmax_max_abs"):
        frozen.load()


def _committed_files(directory) -> dict:
    return {f.name: f.read_bytes() for f in sorted(directory.iterdir()) if f.is_file()}


def test_a_refreeze_on_other_gbif_downloads_is_refused(synthetic, monkeypatch):
    frozen.freeze()
    before, pickle_bytes = _committed_files(synthetic), frozen.model_path().read_bytes()
    monkeypatch.setattr(frozen, "_gbif", lambda: {"deliciosi": {"doi": "d2", "key": "k2"}})
    with pytest.raises(frozen.TrainingMismatch) as refused:
        frozen.freeze()
    assert "GBIF" in str(refused.value)
    assert "rovellons build table --gbif-deliciosi k" in str(refused.value)
    assert "rovellons rebuild" in str(refused.value)
    assert _committed_files(synthetic) == before
    assert frozen.model_path().read_bytes() == pickle_bytes


def test_a_refreeze_on_other_training_rows_is_refused(synthetic, monkeypatch):
    frozen.freeze()
    before = _committed_files(synthetic)
    more = _rows(301, 1, date(2020, 9, 7))
    monkeypatch.setattr(frozen, "_training_rows", lambda: more)
    with pytest.raises(frozen.TrainingMismatch, match="training counts"):
        frozen.freeze()
    assert _committed_files(synthetic) == before


def test_cli_freeze_m2_prints_the_refusal(synthetic, monkeypatch, capsys):
    from rovellons import cli

    frozen.freeze()
    monkeypatch.setattr(frozen, "_training_rows", lambda: _rows(301, 1, date(2020, 9, 7)))
    with pytest.raises(SystemExit) as stop:
        cli.main(["freeze", "m2"])
    assert stop.value.code == 1
    assert "rovellons build table" in capsys.readouterr().out


def test_a_refreeze_on_the_same_inputs_goes_through(synthetic):
    first = frozen.freeze()
    second = frozen.freeze()
    assert second["training"] == first["training"] and second["gbif"] == first["gbif"]


def test_freeze_aoa_refuses_other_training_rows(synthetic, monkeypatch, capsys):
    from rovellons import aoa, cli

    frozen.freeze()
    model = aoa.AOA(np.zeros(7), np.ones(7), np.zeros((2, 7)), 1.0, 1.5)
    monkeypatch.setattr(aoa, "fit", lambda rows: model)
    cli.main(["freeze", "aoa"])
    assert aoa.aoa_path().is_file()
    aoa.aoa_path().unlink()
    monkeypatch.setattr(frozen, "_training_rows", lambda: _rows(299, 1, date(2020, 9, 7)))
    with pytest.raises(SystemExit) as stop:
        cli.main(["freeze", "aoa"])
    assert stop.value.code == 1
    assert "training counts" in capsys.readouterr().out
    assert not aoa.aoa_path().exists()
