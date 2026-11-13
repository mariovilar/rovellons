"""Frozen M2 artifact (ADR-0022): freeze, load, reference check and the frozen inputs."""

import json
import math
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
