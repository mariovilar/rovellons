"""The frozen M2 (ADR-0021, ADR-0022): the one place where the live model is fitted and loaded.

``freeze`` fits M2 once on the training seasons (the fit that reproduces the final evaluation)
and writes the pickle (local, not committed) and the small JSON files of ``pipeline/frozen/m2/``
(committed). Nothing else may refit M2. ``load`` refuses a pickle or a reference prediction
that differs from the manifest. Paths are functions, resolved on every call, because tests and
the ``rebuild`` command change the data root at run time.

The pickle is our own artifact, loaded only from our own bucket or data root; never unpickle a
file from another source.
"""

import hashlib
import json
import math
import pickle
import platform
from dataclasses import dataclass
from datetime import UTC, date, datetime
from importlib import metadata
from pathlib import Path

import h3
import numpy as np
import polars as pl
from pygam import LogisticGAM

from rovellons import baselines, h10, interp, m2, models, paths

SMOOTH = ["tmax_14d", "tmin_14d"]
LAMS = (1000.0, 1.0)
FOREST_MIN_SHARE = 0.10
REFERENCE_TOL = 1e-9
ACCEPT_MAX = 1e-3  # largest reference difference a rebuilt model may be accepted with [INF]
SEASONS_MAX = 2022
STATION_PERIOD = (date(1996, 8, 1), date(2026, 7, 31))
LATER_WEEKS = (date(2023, 8, 7), date(2026, 7, 27))  # predictions only, never scored
REFERENCE_ROWS = 100
PIXEL_M2 = 400  # a 20 m basal-area pixel
SAMPLE_COLUMNS = ("cell", "week_start", "tmax_14d", "tmin_14d", "clim_tmax", "p_28d", "p_oct")
INPUT_FILES = ("rain_xema.nc", "h3r7_week.parquet", "h3r7_folds.parquet")


class FrozenMismatch(RuntimeError):
    """The frozen artifact does not match its manifest or its reference predictions."""


class TrainingMismatch(RuntimeError):
    """The weekly table on disk is not the one the committed manifest was fitted on."""


@dataclass(frozen=True)
class FrozenM2:
    """The loaded model. ``manifest`` is always the committed one; ``pickle_sha256`` is the digest
    of the pickle actually loaded (the committed one or a rebuilt one named by the sidecar),
    ``accepted_differences`` the sidecar's flag (False for the committed pickle) and
    ``reference_max_abs`` the reference difference ``load`` measured."""

    gam: LogisticGAM
    smooth: list[str]
    lams: tuple[float, float]
    manifest: dict
    pickle_sha256: str | None = None
    accepted_differences: bool = False
    reference_max_abs: float | None = None


def frozen_dir() -> Path:
    return paths.repo_root() / "pipeline" / "frozen" / "m2"


def model_path() -> Path:
    return paths.data_root() / "forecast" / "model" / "m2_model.pkl"


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _read(name: str):
    return json.loads((frozen_dir() / f"{name}.json").read_text())


def _write(name: str, obj, indent: int | None = 2) -> None:
    frozen_dir().mkdir(parents=True, exist_ok=True)
    (frozen_dir() / f"{name}.json").write_text(json.dumps(obj, indent=indent) + "\n")


# --- inputs (module-level so tests can replace them) ---------------------------------------


def _training_rows() -> pl.DataFrame:
    return m2.with_xema_rain(baselines.training_rows(models.COLUMNS))


def _later_rows() -> pl.DataFrame:
    """Weeks of ``LATER_WEEKS`` on frozen cells with XEMA rain: predictions only."""
    out = paths.processed()
    cells = _cell_table()
    folds = pl.read_parquet(out / "h3r7_folds.parquet").select("cell", "clim_tmax")
    rows = (
        pl.scan_parquet(out / "h3r7_week.parquet")
        .filter(pl.col("week_start").is_between(*LATER_WEEKS) & pl.col("cell").is_in(cells["cell"]))
        .select("cell", "week_start", "tmax_14d", "tmin_14d")
        .collect()
        .join(folds, on="cell")
        .drop_nulls()
    )
    return m2.with_xema_rain(rows)


def _cell_inputs() -> tuple[pl.DataFrame, pl.DataFrame, pl.DataFrame]:
    from rovellons import landcover

    out = paths.processed()
    forest = out / landcover.OUT
    if not forest.is_file():
        raise FileNotFoundError(f"{forest} is missing: run `rovellons build icgc-forest` first")
    return (
        pl.read_parquet(out / "h3r7_folds.parquet", columns=["cell", "clim_tmax"]),
        pl.read_parquet(out / "h3r7_basal_area.parquet", columns=["cell", "n_mask_px"]),
        pl.read_parquet(forest, columns=["cell", "n221", "n225", "n_any"]),
    )


def _cell_table() -> pl.DataFrame:
    return build_cells(*_cell_inputs())


def _stations() -> list[str]:
    _, st = h10.xema_stations(STATION_PERIOD)
    return st["station"].to_list()


def _armb() -> dict:
    path = paths.processed() / "h10_armb_calibration.json"
    return json.loads(path.read_text())["chosen"]


def _input_hashes() -> dict[str, str]:
    return {name: _sha256(paths.processed() / name) for name in INPUT_FILES}


def _gbif() -> dict:
    meta = json.loads((paths.processed() / "h3r7_week.manifest.json").read_text())["gbif"]
    return {q: {"doi": meta[q]["doi"], "key": meta[q]["key"]} for q in ("deliciosi", "fungi")}


# --- frozen cells -----------------------------------------------------------------------------


def build_cells(
    folds: pl.DataFrame, basal: pl.DataFrame, forest: pl.DataFrame | None = None
) -> pl.DataFrame:
    """Study cells with ``clim_tmax`` and ``forest_share``, sorted by cell id.

    CORINE share: ``min(1, n_mask_px * 400 / cell area)`` (CORINE 312/313 pixels of the 20 m
    basal-area grid; 0.0 for cells absent from that table). With ``forest``, the ICGC counts of
    ``landcover`` (ADR-0025), the share is hybrid: the ICGC conifer area (classes 221 and 225)
    over the cell's area, plus CORINE's share times the part of the cell the ICGC map does not
    cover (``1 - n_any * 400 / area``; the map covers Catalonia only), capped at 1.
    """
    table = folds.select("cell", "clim_tmax").join(
        basal.select("cell", "n_mask_px"), on="cell", how="left"
    )
    names = [h3.int_to_str(int(c)) for c in table["cell"]]
    area = np.array([h3.cell_area(n, "m^2") for n in names])
    px = table["n_mask_px"].fill_null(0).to_numpy().astype(float)
    share = np.minimum(1.0, px * PIXEL_M2 / area)
    if forest is not None:
        f = table.select("cell").join(forest, on="cell", how="left").fill_null(0)
        conifer = (f["n221"] + f["n225"]).to_numpy().astype(float) * PIXEL_M2 / area
        covered = np.minimum(1.0, f["n_any"].to_numpy().astype(float) * PIXEL_M2 / area)
        share = np.minimum(1.0, conifer + (1.0 - covered) * share)
    return table.select(
        "cell",
        pl.Series("h3", names),
        pl.col("clim_tmax").cast(pl.Float64),
        pl.Series("forest_share", share),
    ).sort("cell")


def write_cells(cells: pl.DataFrame) -> None:
    """Compact, column-oriented (the repository hook rejects files over 500 KB)."""
    _write(
        "cells",
        {
            "cell": [h3.int_to_str(int(c)) for c in cells["cell"]],
            "clim_tmax": cells["clim_tmax"].to_list(),
            "forest_share": cells["forest_share"].to_list(),
        },
        indent=None,
    )


def cells() -> pl.DataFrame:
    raw = _read("cells")
    return pl.DataFrame(
        {
            "cell": pl.Series([h3.str_to_int(c) for c in raw["cell"]], dtype=pl.UInt64),
            "h3": raw["cell"],
            "clim_tmax": pl.Series(raw["clim_tmax"], dtype=pl.Float64),
            "forest_share": pl.Series(raw["forest_share"], dtype=pl.Float64),
        }
    ).sort("cell")


def forest_cells() -> pl.DataFrame:
    return cells().filter(pl.col("forest_share") >= FOREST_MIN_SHARE)


def manifest() -> dict:
    """The frozen manifest as written by ``freeze``; the pickle is not loaded."""
    return _read("manifest")


def bands() -> list[int]:
    """The four band thresholds (e4) of ``bands.json``; raises ``FileNotFoundError`` if absent."""
    return [int(t) for t in _read("bands")["thresholds_e4"]]


def xema_stations() -> list[str]:
    return _read("xema_stations")


def armb_params() -> interp.Params:
    chosen = _read("armb_calibration")
    return interp.Params(**{k: v for k, v in chosen.items() if k != "variant"})


# --- fitting, freezing, loading ---------------------------------------------------------------


def training_rows() -> pl.DataFrame:
    """The rows ``fit_m2`` fits on by default (with ``spatial_fold``); the fit is not run."""
    return _training_rows()


def fit_m2(rows: pl.DataFrame | None = None) -> tuple[LogisticGAM, dict]:
    """The M2 fit of the final evaluation: training seasons, ``SMOOTH``, ``LAMS``, XEMA rain."""
    rows = _training_rows() if rows is None else rows
    gam = models.gam(LAMS, len(SMOOTH)).fit(*models.expand(rows, SMOOTH))
    return gam, {"rows": rows.height, "presence_cell_weeks": int(rows["pres"].sum())}


def _versions() -> dict[str, str]:
    pkgs = ("pygam", "numpy", "scipy", "scikit-learn", "polars")
    return {"python": platform.python_version()} | {p: metadata.version(p) for p in pkgs}


def _reference(gam: LogisticGAM, groups: list[pl.DataFrame]) -> dict:
    rng = np.random.default_rng(0)
    parts = []
    for rows in groups:
        idx = np.sort(rng.choice(rows.height, size=min(REFERENCE_ROWS, rows.height), replace=False))
        parts.append(rows[idx.tolist()])
    sample = pl.concat([p.select(SAMPLE_COLUMNS) for p in parts])
    X = models.features(sample, SMOOTH)
    p = gam.predict_proba(X)
    return {
        "columns": [*SMOOTH, "week_phase", "clim_tmax", *models.LINEAR],
        "rows": [
            {
                "cell": h3.int_to_str(int(c)),
                "week_start": w.isoformat(),
                "x": x.tolist(),
                "p": float(pi),
            }
            for c, w, x, pi in zip(sample["cell"], sample["week_start"], X, p, strict=True)
        ],
    }


def check_training(rows: pl.DataFrame) -> None:
    """Refuse to fit on ``rows`` when a committed manifest exists and the weekly table is not the
    one it names: the table's two GBIF download keys and the training counts (rows, presence
    cell-weeks) must equal the manifest's. Raises ``TrainingMismatch`` naming the command that
    builds the right table. Without a committed manifest (a first freeze) nothing is checked.

    After ``update`` has built the table from newer GBIF downloads, late records change the
    training rows, so a refit would no longer be the fit of the final evaluation [INF].
    """
    if not (frozen_dir() / "manifest.json").is_file():
        return
    committed = manifest()
    want = {q: v.get("key") for q, v in committed.get("gbif", {}).items()}
    have = {q: v.get("key") for q, v in _gbif().items()}
    counts = {"rows": rows.height, "presence_cell_weeks": int(rows["pres"].sum())}
    expected = {k: committed.get("training", {}).get(k) for k in counts}
    problems = []
    if have != want:
        problems.append(f"the table's GBIF keys {have} differ from the manifest's {want}")
    if counts != expected:
        problems.append(f"training counts {counts} differ from the manifest's {expected}")
    if problems:
        pins = " ".join(f"--gbif-{q} {k}" for q, k in sorted(want.items()))
        raise TrainingMismatch(
            "; ".join(problems)
            + f". Build the table with `rovellons build table {pins}` or use `rovellons rebuild`"
        )


def freeze() -> dict:
    """Fit M2, write the pickle and the frozen files except ``bands.json``; return the manifest.

    With a committed manifest the table must be the one it names (``check_training``); nothing
    is written otherwise.
    """
    train = _training_rows()
    check_training(train)
    gam, training = fit_m2(train)
    model = model_path()
    model.parent.mkdir(parents=True, exist_ok=True)
    model.write_bytes(pickle.dumps(gam, protocol=5))
    table = _cell_table()
    write_cells(table)
    armb = _armb()
    stations = sorted(_stations())
    _write("reference", _reference(gam, [train, _later_rows()]))
    _write("xema_stations", stations)
    _write("armb_calibration", armb)
    manifest = {
        "created": datetime.now(UTC).isoformat(timespec="seconds"),
        "model": "M2",
        "adr": "ADR-0021",
        "smooth": SMOOTH,
        "lams": list(LAMS),
        "linear": list(models.LINEAR),
        "training": {"seasons_max": SEASONS_MAX, **training},
        "gbif": _gbif(),
        "inputs_sha256": _input_hashes(),
        "versions": _versions(),
        "pickle_sha256": _sha256(model),
    }
    _write("manifest", manifest)
    return manifest


BAND_SEASONS = (1996, 2025)
BAND_MONTHS = (9, 10, 11, 12)
BAND_PERCENTILES = (20, 40, 60, 80)


def freeze_cells() -> dict:
    """Rewrite ``cells.json`` with the current forest share; nothing else of the freeze changes.

    The cells and their ``clim_tmax`` must equal the committed ones (only ``forest_share`` may
    change, ADR-0025 decision 3); raises ``FrozenMismatch`` otherwise. ``bands.json`` is not
    touched: run ``freeze bands`` next, since the forest cells change. Returns the forest-cell
    counts before and after.
    """
    old = cells()
    new = _cell_table()
    if not new["cell"].equals(old["cell"]) or not np.array_equal(
        new["clim_tmax"].to_numpy(), old["clim_tmax"].to_numpy()
    ):
        raise FrozenMismatch("the cells or their clim_tmax differ from the committed cells.json")
    before = old.filter(pl.col("forest_share") >= FOREST_MIN_SHARE)["cell"]
    after = new.filter(pl.col("forest_share") >= FOREST_MIN_SHARE)["cell"]
    write_cells(new)
    return {
        "forest_before": before.len(),
        "forest_after": after.len(),
        "kept": int(after.is_in(before.implode()).sum()),
        "gained": int((~after.is_in(before.implode())).sum()),
        "lost": int((~before.is_in(after.implode())).sum()),
    }


def freeze_bands() -> list[int]:
    """Write ``bands.json``: the 20th/40th/60th/80th percentiles of ``p_e4`` over forest cells and
    weeks starting September–December of seasons 1996–2025, from the hindcast files.

    ``method="higher"`` makes every threshold an integer that occurs in the data. The website
    reads a cell-week's band as the number of thresholds that are <= its ``p_e4`` (0–4) [INF].
    Equal thresholds are written with a warning line. Raises if a season has no hindcast file.
    """
    from rovellons import bundle, forecast_store

    forest = forest_cells()["cell"]
    values = []
    for season in range(BAND_SEASONS[0], BAND_SEASONS[1] + 1):
        path = forecast_store.hindcast_path(season)
        if not path.is_file():
            raise FileNotFoundError(f"no hindcast file for season {season}: {path}")
        rows = pl.read_parquet(path, columns=["cell", "week_start", "p"]).filter(
            pl.col("cell").is_in(forest) & pl.col("week_start").dt.month().is_in(BAND_MONTHS)
        )
        p = rows["p"].to_numpy()
        values.append(bundle.encode_p(p))
    thresholds = np.percentile(np.concatenate(values), BAND_PERCENTILES, method="higher")
    out = [int(t) for t in thresholds]
    if len(set(out)) < len(out):
        print(f"warning: equal band thresholds {out}; some bands are empty")
    _write("bands", {"thresholds_e4": out})
    return out


def check_reference(gam: LogisticGAM) -> float:
    """Maximum absolute difference between ``gam`` and the frozen reference predictions."""
    ref = _read("reference")
    X = np.array([r["x"] for r in ref["rows"]], dtype=float)
    p = np.array([r["p"] for r in ref["rows"]], dtype=float)
    return float(np.max(np.abs(gam.predict_proba(X) - p)))


def sidecar_path() -> Path:
    """``m2_model.rebuilt.json``, written by ``rebuild`` beside the pickle it refitted."""
    return model_path().with_name("m2_model.rebuilt.json")


def _read_sidecar(path: Path, digest: str) -> dict:
    """The validated sidecar of the pickle with SHA-256 ``digest``; ``FrozenMismatch`` otherwise.

    It must be complete, name this pickle, say that the XEMA stations are equal to the frozen
    ones and carry a finite ``reference_max_abs`` and ``clim_tmax_max_abs`` (a finite clim_tmax
    difference means the rebuilt cells are the frozen ones); with ``accepted_differences`` the
    reference difference may not exceed ``ACCEPT_MAX``.
    """
    where = sidecar_path()
    try:
        side = json.loads(where.read_text())
        sha = side["pickle_sha256"]
        accepted, equal = side["accepted_differences"], side["stations_equal"]
        ref, clim = side["reference_max_abs"], side["clim_tmax_max_abs"]
    except (OSError, ValueError, KeyError, TypeError) as exc:
        raise FrozenMismatch(
            f"{path} differs from the manifest's pickle_sha256 and its sidecar {where.name} "
            f"is missing or malformed ({type(exc).__name__})"
        ) from exc
    if sha != digest:
        raise FrozenMismatch(f"{path} differs from the manifest's and the sidecar's pickle_sha256")
    if not (isinstance(accepted, bool) and isinstance(equal, bool)):
        raise FrozenMismatch(f"sidecar {where.name}: accepted_differences/stations_equal not bool")
    for name, value in (("reference_max_abs", ref), ("clim_tmax_max_abs", clim)):
        if (
            isinstance(value, bool)
            or not isinstance(value, int | float)
            or not math.isfinite(value)
        ):
            raise FrozenMismatch(f"sidecar {where.name}: {name} is not a finite number")
    if not equal:
        raise FrozenMismatch(f"sidecar {where.name}: the XEMA stations differ from the frozen ones")
    if accepted and ref > ACCEPT_MAX:
        raise FrozenMismatch(
            f"sidecar {where.name}: accepted difference {ref:.3g} exceeds {ACCEPT_MAX}; "
            "the model must be frozen anew"
        )
    return side


def load() -> FrozenM2:
    """The frozen model, after two checks.

    The pickle's SHA-256 must equal the manifest's; only if it does not, the sidecar's, when
    ``rebuild`` wrote one (a refit on another machine pickles to other bytes [INF]); the sidecar
    is not even read for the committed pickle, and a malformed or unsuitable one raises
    ``FrozenMismatch`` (see ``_read_sidecar``). The reference predictions must match within
    ``REFERENCE_TOL``; only a sidecar pickle whose sidecar says ``accepted_differences`` may
    differ, by at most the sidecar's ``reference_max_abs`` (itself at most ``ACCEPT_MAX``).
    The returned manifest is always the committed one; the returned ``pickle_sha256``,
    ``accepted_differences`` and ``reference_max_abs`` describe the pickle actually loaded.
    """
    manifest = _read("manifest")
    path = model_path()
    data = path.read_bytes()
    digest = hashlib.sha256(data).hexdigest()
    tol, accepted = REFERENCE_TOL, False
    if digest != manifest["pickle_sha256"]:
        side = _read_sidecar(path, digest)
        accepted = side["accepted_differences"]
        if accepted:
            tol = max(tol, float(side["reference_max_abs"]))
    gam = pickle.loads(data)  # noqa: S301 - our own artifact, see module docstring
    diff = check_reference(gam)
    if not diff <= tol:
        raise FrozenMismatch(f"reference predictions differ by {diff:.3g} (> {tol})")
    return FrozenM2(
        gam, list(manifest["smooth"]), tuple(manifest["lams"]), manifest, digest, accepted, diff
    )


def accepted_differences(digest: str) -> bool:
    """Whether the pickle with SHA-256 ``digest`` was accepted with reference differences: False
    for the committed pickle, else the flag of the sidecar that names it (validated as in
    ``load``; ``FrozenMismatch`` when no valid sidecar names ``digest``). The pickle is not read."""
    if digest == manifest()["pickle_sha256"]:
        return False
    return bool(_read_sidecar(model_path(), digest)["accepted_differences"])
