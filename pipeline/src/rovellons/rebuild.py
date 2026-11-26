"""``rovellons rebuild``: if the stored state is ever lost, rebuild it from public sources.

Into a fresh data root (``ROVELLONS_DATA`` is set to it for the call and restored afterwards, also
on error; a root that already holds files is refused) the run goes through these steps:

1. boundary and DEM; 2. the two frozen GBIF downloads by their manifest keys; 3. ERA5-Land
precipitation and temperature (Earth Data Hub); 4. the XEMA mirror (full); 5. the weekly table with
the frozen GBIF keys; 6. elevation; 7. folds; 8. ``rain_xema.nc`` to ``FROZEN_END`` with the frozen
stations; 9. the M2 refit (``frozen.fit_m2``, the only fit) and its comparison with the frozen
reference; 10. the rebuilt pickle, its sidecar ``m2_model.rebuilt.json`` and the AOA; 11. new GBIF
downloads for both queries (requested together; ``gbif.fetch`` waits for each); 12.
``update.run(full=True)``.

With ``live_from`` (``--live-from PATH``) a step 0 copies the live archive in (``copy_live``):
``PATH/live/`` is checked against the ``live_sha256`` of ``PATH/manifest.json``, the bundle
manifest it was published with, and copied write-once. A week the manifest lists without its file,
a file with another SHA-256 and a file the manifest does not list each stop the run before any
other step. The final update then writes live files only for the weeks the archive lacks
(``update._live`` skips existing ones), so the copied files stay byte-identical (ADR-0023 open
point 10). It runs first so that a wrong archive costs seconds, not the whole rebuild [INF].

The gate is the comparison (``compare``): the refit's predictions on the frozen reference rows,
the study cells' ``clim_tmax`` (the folds file) and the XEMA station list must equal the frozen
ones within ``frozen.REFERENCE_TOL``. Another machine pickles to other bytes [INF], so the
sidecar carries the rebuilt pickle's SHA-256 and ``frozen.load`` accepts it. A mismatch stops the
run (``RebuildMismatch``) unless ``accept_differences``; the acceptance is then recorded in the
sidecar and in the log, and the owner must log it in ``docs/research/changelog.md`` (the log's
``reminder`` says so). Acceptance covers only the reference predictions (at most
``ACCEPT_MAX``): the stations must be equal and ``clim_tmax`` within ``REFERENCE_TOL`` on the same
cells. Before the pickle and the AOA are written, ``frozen.check_training`` checks that the
table's GBIF keys and training counts are the committed manifest's; its ``TrainingMismatch``, like
a ``LiveArchiveMismatch``, is logged as a failed step and raised as ``RebuildFailed``.

A log ``forecast/runs/rebuild-<run_id>.json`` is written in every outcome: the steps with seconds
and peak resident memory so far, the comparison (with the five largest reference differences when
it is not ok), the final update's run id and status. Error texts are scrubbed of credentials.
The final evaluation is never touched: this module does not import ``rovellons.final``.
"""

import json
import math
import os
import pickle
import resource
import shutil
import sys
import time
from contextlib import contextmanager
from datetime import UTC, date, datetime
from pathlib import Path

import numpy as np
import polars as pl
from pygam import LogisticGAM

from rovellons import aoa, bundle, frozen, paths, rain_arms, splits, table, terrain, update
from rovellons import forecast_store as fs
from rovellons.ingest import boundary, dem, era5land, gbif, xema

ENV = "ROVELLONS_DATA"
# Days per interpolation chunk of the rain step. NOT a memory bound. [DATA] 2026-11-13/14, macOS 26
# (Darwin 25.6.0, arm64), build_xema(2026-07-31, 236 frozen stations, 6,455 cells) at 1500 cells
# per call: peak RSS 5.85 GB with chunk_days 1500 and 6.40 GB with 1000, output equal to the frozen
# rain_xema.nc (max abs difference 0.0 on all 10,957 days).
CHUNK_DAYS = 1500
# Cells per call of interp.interpolate_day: this is the lever that bounds the rain step's memory.
# The one constant of the frozen-station path (``rain_arms.FROZEN_CELL_CHUNK``, which ``update``'s
# ``extend_xema`` also uses). [DATA] 2026-11-14, same machine, 2,191 days: peak RSS 6.42 GB at 1500
# cells and 2.74 GB at 500, bit-identical output. The peak builds up inside the day loop (0.6 GB
# after loading the inputs; the output array is 0.3 GB), so it scales with cells per call and
# levels off after a few years of days (the number of reporting stations stops growing) [INF].
# Full build to 2026-07-31 with 500 cells (2026-11-14, same machine): 2,707 s, peak RSS 3.19 GB
# (footprint 4.08 GB), output equal to the frozen rain_xema.nc (max abs difference 0.0).
CELL_CHUNK = rain_arms.FROZEN_CELL_CHUNK
ACCEPT_MAX = frozen.ACCEPT_MAX  # --accept-differences never goes beyond this reference difference
WORST = 5  # reference differences listed when the comparison is not ok
REMINDER = (
    "differences accepted: record the acceptance and the numbers in docs/research/changelog.md"
)
# The two ICGC files the rebuild needs, by path under the data root. GitHub-hosted runners cannot
# connect to datacloud.icgc.cat (ConnectTimeout, rebuild run 45883861385, 2026-11-26 [DATA]), so
# the cloud rebuild copies them from the bucket (``--static-from``) and checks these SHA-256.
STATIC_INPUTS: dict[str, str] = {
    "raw/boundary/divisions-administratives-v2r2-20260120.zip": (
        "7f794c66bf8089fa0e4e1407e9cecb9e821a047d7c356839e255716caef7f344"
    ),
    "raw/dem/icgc_met15_90m.nc": "509cbae833a2ca8e96eb5a1f970dff4cac663775108f6d08084be398981b479d",
}


class RebuildMismatch(Exception):
    """The refit does not reproduce the frozen reference; ``log`` is the written run log."""

    def __init__(self, reason: str, log: dict):
        super().__init__(reason)
        self.log = log


class RebuildFailed(Exception):
    """A guard refused a step: the freeze guard's ``frozen.TrainingMismatch`` or a ``--live-from``
    archive that does not match its manifest (``LiveArchiveMismatch``, the cause). ``log`` is the
    written run log, with ``status = "failed"`` and the step in ``failed_step``."""

    def __init__(self, reason: str, log: dict):
        super().__init__(reason)
        self.log = log


class LiveArchiveMismatch(ValueError):
    """The live archive of ``--live-from`` does not match the bundle manifest it came with."""


class StaticInputError(ValueError):
    """A static input of ``--static-from`` is missing or does not match its SHA-256."""


def _peak_rss_bytes() -> int:
    """High-water mark of resident memory of this whole process since it started (macOS reports
    bytes, Linux kilobytes). It never goes down, so it is not the usage of one step: a step
    shows a value above its predecessor's only if it set a new peak."""
    peak = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    return int(peak if sys.platform == "darwin" else peak * 1024)


def compare(
    rebuilt_gam: LogisticGAM, rebuilt_cells: pl.DataFrame, rebuilt_stations: list[str]
) -> dict:
    """Rebuilt against frozen: reference predictions, ``clim_tmax`` of the cells, station list.

    ``rebuilt_cells`` has the columns ``cell`` and ``clim_tmax``. Another cell set gives
    ``clim_tmax_max_abs = None`` and a ``clim_tmax_note`` saying why (JSON has no infinity); a
    reference difference that is not finite is ``None`` too. ``ok`` needs both maxima <=
    ``REFERENCE_TOL`` and equal stations.
    """
    reference = frozen.check_reference(rebuilt_gam)
    reference = reference if math.isfinite(reference) else None
    want = frozen.cells().select("cell", "clim_tmax").sort("cell")
    got = rebuilt_cells.select("cell", "clim_tmax").sort("cell")
    note = {}
    if want["cell"].to_list() == got["cell"].to_list():
        clim = float(np.max(np.abs(want["clim_tmax"].to_numpy() - got["clim_tmax"].to_numpy())))
    else:
        clim = None
        note = {"clim_tmax_note": "cell sets differ: clim_tmax could not be compared"}
    equal = sorted(rebuilt_stations) == sorted(frozen.xema_stations())
    ok = (
        reference is not None
        and reference <= frozen.REFERENCE_TOL
        and clim is not None
        and clim <= frozen.REFERENCE_TOL
        and equal
    )
    return {
        "reference_max_abs": reference,
        "clim_tmax_max_abs": clim,
        "stations_equal": equal,
        "ok": bool(ok),
    } | note


def _unacceptable(comparison: dict) -> str | None:
    """Why ``--accept-differences`` may not go on with this comparison (None: it may)."""
    if not comparison["stations_equal"]:
        return "the XEMA stations differ from the frozen list"
    reference = comparison["reference_max_abs"]
    if reference is None or reference > ACCEPT_MAX:
        return f"the reference difference ({reference}) is not within {ACCEPT_MAX}"
    clim = comparison["clim_tmax_max_abs"]
    if clim is None or clim > frozen.REFERENCE_TOL:
        return f"the clim_tmax difference ({clim}) is not within {frozen.REFERENCE_TOL}"
    return None


def _largest_differences(gam: LogisticGAM, n: int = WORST) -> list[dict]:
    ref = frozen._read("reference")
    X = np.array([r["x"] for r in ref["rows"]], dtype=float)
    expected = np.array([r["p"] for r in ref["rows"]], dtype=float)
    got = gam.predict_proba(X)
    worst = np.argsort(-np.abs(got - expected), kind="stable")[:n]
    return [
        {
            "cell": ref["rows"][i]["cell"],
            "week_start": ref["rows"][i]["week_start"],
            "expected": float(expected[i]),
            "got": float(got[i]),
        }
        for i in worst
    ]


@contextmanager
def _step(log: dict, name: str):
    """Time ``name``; a step that raises (also on an interrupt) is remembered in
    ``log["failed_step"]``. ``peak_rss_bytes_so_far`` is the process high-water mark when the
    step ends (see ``_peak_rss_bytes``), not the memory used by this step."""
    started = time.monotonic()
    try:
        yield
    except BaseException:
        log["failed_step"] = name
        raise
    log["steps"].append(
        {
            "step": name,
            "seconds": round(time.monotonic() - started, 3),
            "peak_rss_bytes_so_far": _peak_rss_bytes(),
        }
    )


def _write_pickle(gam: LogisticGAM) -> Path:
    path = frozen.model_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    part = path.with_name(path.name + ".part")
    part.write_bytes(pickle.dumps(gam, protocol=5))
    part.replace(path)
    return path


def _write_sidecar(pickle_path: Path, comparison: dict, accepted: bool) -> None:
    sidecar = {
        "pickle_sha256": frozen._sha256(pickle_path),
        "created": datetime.now(UTC).isoformat(timespec="seconds"),
        "reference_max_abs": comparison["reference_max_abs"],
        "clim_tmax_max_abs": comparison["clim_tmax_max_abs"],
        "stations_equal": comparison["stations_equal"],
        "accepted_differences": accepted,
    }
    frozen.sidecar_path().write_text(json.dumps(sidecar, indent=2, allow_nan=False) + "\n")


def _live_files(directory: Path) -> dict[str, Path]:
    """The live files in ``directory`` by ISO week, named as the store names them
    (``forecast_store.live_path``); dot files are ignored, any other name is an error."""
    if not directory.is_dir():
        return {}
    files = {}
    for f in sorted(directory.iterdir()):
        if f.name.startswith("."):
            continue
        try:
            week = date.fromisoformat(f.name.removeprefix("week=").removesuffix(".parquet"))
        except ValueError:
            week = None
        if week is None or fs.live_path(week).name != f.name:
            raise LiveArchiveMismatch(f"unexpected file in the live archive: {f.name}")
        files[week.isoformat()] = f
    return files


def copy_live(source: Path, copied: list[str] | None = None) -> list[str]:
    """Copy the live archive ``source/live`` into the store, checked against the ``live_sha256`` of
    ``source/manifest.json``, the bundle manifest it was published with (ADR-0023 open point 10).

    Every week the manifest lists must have its file with that SHA-256, and every file must be
    listed; otherwise ``LiveArchiveMismatch`` names the weeks and nothing is copied. Each file is
    copied write-once (``forecast_store._publish_new``) and the copy is checked again. Returns the
    weeks copied (ISO dates). Each week is appended to ``copied`` (when given) as soon as its file
    is in the store, so a caller that keeps the list knows which weeks landed if a later copy or
    check fails.
    """
    copied = [] if copied is None else copied
    try:
        expected = bundle.manifest_live_sha256(source)
    except (OSError, ValueError, KeyError, TypeError) as exc:
        raise LiveArchiveMismatch(
            f"manifest.json of the live archive is unreadable: {exc}"
        ) from exc
    if expected is None:
        raise LiveArchiveMismatch(f"no manifest.json in the live archive {source}")
    files = _live_files(source / "live")
    problems = [f"week {k}: live file missing" for k in sorted(set(expected) - set(files))]
    problems += [
        f"week {k}: live file differs from the manifest's SHA-256"
        for k in sorted(set(expected) & set(files))
        if update._sha256(files[k]) != expected[k]
    ]
    problems += [
        f"week {k}: live file not in the manifest" for k in sorted(set(files) - set(expected))
    ]
    if problems:
        raise LiveArchiveMismatch("live archive differs from its manifest: " + "; ".join(problems))
    for key in sorted(expected):
        dest = fs.live_path(date.fromisoformat(key))
        fs._publish_new(lambda tmp, src=files[key]: shutil.copyfile(src, tmp), dest)
        copied.append(key)
        if update._sha256(dest) != expected[key]:
            raise LiveArchiveMismatch(f"week {key}: the copied live file differs from its SHA-256")
    return copied


def copy_static(src: Path) -> None:
    """Copy each ``STATIC_INPUTS`` file from ``src/<rel>`` to the data root and check its SHA-256.

    The first missing or different file raises ``StaticInputError`` naming its relative path (a
    copy that differs is removed again)."""
    for rel, want in STATIC_INPUTS.items():
        source = Path(src) / rel
        if not source.is_file():
            raise StaticInputError(f"static input missing: {rel}")
        dest = paths.data_root() / rel
        dest.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(source, dest)
        if update._sha256(dest) != want:
            dest.unlink()
            raise StaticInputError(f"static input differs from its SHA-256: {rel}")


def _steps(
    log: dict,
    accept_differences: bool,
    chunk_days: int | None,
    live_from: Path | None,
    static_from: Path | None = None,
) -> None:
    if live_from is not None:
        log["live_copied"] = []  # the weeks in the store so far, also when a copy fails
        with _step(log, "live_archive"):
            copy_live(live_from, log["live_copied"])
    if static_from is not None:
        with _step(log, "static_inputs"):
            copy_static(static_from)
    manifest = frozen.manifest()
    keys = {q: manifest["gbif"][q]["key"] for q in gbif.QUERIES}

    with _step(log, "boundary_dem"):
        boundary.download()
        dem.fetch()
    with _step(log, "gbif_frozen"):
        for query, key in keys.items():
            gbif.fetch(query, key)
    with _step(log, "era5land"):
        era5land.fetch_precip()
        era5land.fetch_temperature()
    with _step(log, "xema"):
        xema.fetch()
    with _step(log, "table"):
        table.build(update._now().date(), keys)
    with _step(log, "elevation"):
        terrain.build()
    with _step(log, "folds"):
        splits.build()
    with _step(log, "rain"):
        rain_arms.build_xema(
            rain_arms.FROZEN_END,
            stations=frozen.xema_stations(),
            chunk_days=chunk_days,
            cell_chunk=CELL_CHUNK,
        )

    with _step(log, "refit"):
        rows = frozen.training_rows()
        gam, log["training"] = frozen.fit_m2(rows)
        folds = pl.read_parquet(
            paths.processed() / "h3r7_folds.parquet", columns=["cell", "clim_tmax"]
        )
        comparison = compare(gam, folds, frozen._stations())
        if not comparison["ok"]:
            comparison["largest_differences"] = _largest_differences(gam)
        log["comparison"] = comparison
    if not comparison["ok"]:
        if not accept_differences:
            raise RebuildMismatch("the refit does not reproduce the frozen reference", log)
        refusal = _unacceptable(comparison)
        if refusal:
            raise RebuildMismatch(f"differences cannot be accepted: {refusal}", log)
        log["accepted_differences"] = True
        log["reminder"] = REMINDER

    with _step(log, "model_and_aoa"):
        frozen.check_training(rows)  # the AOA is fitted on these rows; nothing written before
        _write_sidecar(_write_pickle(gam), comparison, log["accepted_differences"])
        aoa.save(aoa.fit(rows))
    with _step(log, "gbif_newest"):
        new = {q: gbif.request(q) for q in gbif.QUERIES}
        for query, key in new.items():
            gbif.fetch(query, key)
    with _step(log, "update"):
        try:
            done = update.run(full=True)
        except update.UpdateBlocked as blocked:
            log["update"] = {
                "run_id": blocked.log.get("run_id"),
                "status": blocked.log.get("status"),
                "reason": update._scrub(str(blocked)),
            }
            raise
        log["update"] = {"run_id": done["run_id"], "status": done["status"]}


def _run(
    accept_differences: bool,
    chunk_days: int | None,
    live_from: Path | None,
    static_from: Path | None = None,
) -> dict:
    log = {
        "run_id": fs.new_run_id(),
        "started": datetime.now(UTC).isoformat(),
        "finished": None,
        "chunk_days": chunk_days,
        "steps": [],
        "training": None,
        "comparison": None,
        "accepted_differences": False,
        "live_copied": None,
        "update": None,
        "status": None,
        "reason": None,
        "failed_step": None,
    }
    try:
        _steps(log, accept_differences, chunk_days, live_from, static_from)
        log["status"] = "ok"
    except RebuildMismatch as mismatch:
        log |= {"status": "mismatch", "reason": str(mismatch)}
        raise
    except update.UpdateBlocked as blocked:
        log |= {"status": "blocked", "reason": update._scrub(str(blocked))}
        raise
    except (frozen.TrainingMismatch, LiveArchiveMismatch) as refused:
        log |= {"status": "failed", "reason": update._error_text(refused)}
        raise RebuildFailed(update._scrub(str(refused)), log) from refused
    except Exception as exc:
        log |= {"status": "failed", "reason": update._error_text(exc)}
        raise
    except BaseException as exc:  # KeyboardInterrupt, SystemExit
        log |= {"status": "interrupted", "reason": type(exc).__name__}
        raise
    finally:
        log["finished"] = datetime.now(UTC).isoformat()
        dest = fs.root() / "runs" / f"rebuild-{log['run_id']}.json"
        fs._publish_new(
            lambda tmp: tmp.write_text(json.dumps(log, indent=2, allow_nan=False)), dest
        )
    return log


def run(
    root: Path,
    accept_differences: bool = False,
    chunk_days: int | None = CHUNK_DAYS,
    live_from: Path | None = None,
    static_from: Path | None = None,
) -> dict:
    """Rebuild everything into the new data root ``root``; return the run log.

    ``live_from`` holds a ``live/`` directory and the ``manifest.json`` of the bundle it was
    published with; it is copied in first (``copy_live``, step ``live_archive``).
    ``static_from`` holds the ICGC inputs in the data-root layout (``STATIC_INPUTS``); they are
    copied and checked (``copy_static``, step ``static_inputs``) instead of being downloaded.

    Raises ``ValueError`` for a ``root`` that exists and is not an empty directory,
    ``RebuildMismatch`` (log in ``.log``) when the comparison is not ok and the differences are
    not accepted, ``RebuildFailed`` (log in ``.log``) when the freeze guard or the live archive
    check refuses, ``update.UpdateBlocked`` when the final update is blocked, and any other error
    of a step after logging it. ``ROVELLONS_DATA`` is restored in every case.
    """
    root = Path(root).resolve()
    live_from = None if live_from is None else Path(live_from).resolve()
    static_from = None if static_from is None else Path(static_from).resolve()
    if root.exists() and (not root.is_dir() or any(root.iterdir())):
        raise ValueError(f"{root} is not empty: a rebuild never writes into existing state")
    root.mkdir(parents=True, exist_ok=True)
    previous = os.environ.get(ENV)
    os.environ[ENV] = str(root)
    try:
        return _run(accept_differences, chunk_days, live_from, static_from)
    finally:
        if previous is None:
            os.environ.pop(ENV, None)
        else:
            os.environ[ENV] = previous


def summary(log: dict) -> dict:
    """The short form the command line prints."""
    comparison = log["comparison"] and {
        k: v for k, v in log["comparison"].items() if k != "largest_differences"
    }
    return {
        "run_id": log["run_id"],
        "status": log["status"],
        "reason": log["reason"],
        "failed_step": log["failed_step"],
        "comparison": comparison,
        "accepted_differences": log["accepted_differences"],
        "reminder": log.get("reminder"),
        "update": log["update"],
        "peak_rss_bytes": max((s["peak_rss_bytes_so_far"] for s in log["steps"]), default=None),
    }
