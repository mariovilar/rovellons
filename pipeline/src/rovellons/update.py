"""``rovellons update``: the daily, date-driven forecast run (ADR-0021, ADR-0022).

One call, run daily by a scheduler, goes through these steps in this order:

1. **Fetches** (skipped with ``fetch=False``): the XEMA daily mirror from its last raw day −
   ``REVISE_DAYS``, then ``rain_arms.fill_holes``; the CDS tail from
   ``max(edh_end + 1, tail_end − 6)`` to ``today``; when the remote Earth Data Hub end is after
   the local one, ``era5land.refresh_edh(edh_end − 31 days)``. Each is tried on its own: an error
   goes to ``fetch_errors`` and the run goes on with the data on disk, whose gates (step 4) decide
   what can be computed, so a week is never computed from partial data [INF]. GBIF is not
   requested here (the weekly workflow does it).
   Then the **overlap gate**: when a CDS tail exists, ``era5land.tail_overlap()``; a failure on at
   least one shared day blocks. It runs in every run with a tail, not only after a refresh. After
   a refresh ``load_daily`` serves the days up to ``edh_end`` from the Earth Data Hub files, but
   the later tail days come from the same source as the days that disagreed and were never
   compared [INF], so the block stays until a person checks and deletes ``cds_tail.nc`` (the
   reason says so). Without a shared day nothing is verified and nothing blocks. The gate sits
   before any file of the forecast store is written, so a run blocked on it writes no hindcast,
   no live file and no bundle.
2. ``rain_arms.extend_xema(rain_arms.last_complete_day())``.
3. ``table.build(today)`` with the newest GBIF downloads.
4. ``weather_end = min(XEMA last complete day, era5land.weather_end())``;
   ``last_week = forecast.last_forecast_week(weather_end)``. When ``last_week`` is before the
   week ``today`` allows (``last_forecast_week(today − 1 day)``), ``waiting`` says which week waits
   for which input, whatever the status. A ``last_week`` earlier than the newest live week blocks
   here, before the store changes (a XEMA revision thinned days that were complete). Then the
   **live archive check**: every week in the previous bundle's ``live_sha256`` must still have
   its live file with the same SHA-256, else the run blocks before the store changes (step 6
   would otherwise write a missing week again, with new values and a ``retro`` label).
5. Load the frozen model and the AOA; a missing or unreadable file, or a model that fails
   ``frozen.load``'s checks, blocks. Predict seasons (season by season, never all at once) and
   write their hindcasts: all of them in a full run, else the season of ``last_week``, the one
   before and any missing one. Other seasons only get their counts refreshed from the new table.
   A run is full with ``full``, with no hindcast, no saved push baseline, or a
   ``forecast/model/store_provenance.json`` that is missing or names another pickle (the one
   actually loaded, committed or rebuilt), ``aoa.npz`` or frozen ``cells.json`` (SHA-256). A
   full run removes that file first, computes the push baseline from the training seasons, saves
   it to ``forecast/model/push_baseline.parquet``, and writes the provenance file only after every
   season is written, so a crashed full run is followed by another full run.
6. Write each week of a season >= 2026 up to ``last_week`` that has no live file, with
   ``computed_at = _now()``. An existing live file is never opened for writing.
7. ``bundle.write`` with the loaded model, which validates the new bundle and checks it keeps the
   previous ``live_sha256`` before swapping it in; an invalid one blocks and leaves the previous
   bundle.
8. ``changed``: the bundle's ``content_hash`` (which ignores the input dates) differs from the
   ``bundle_hash`` of the latest earlier ``published`` or ``no-change`` log (or there is none).
   Failed and blocked logs carry no hash.

The run log is written by ``forecast_store.write_run`` in every outcome. Its ``checks`` record
the checks that passed (``None`` for one not reached or not run): ``reference_max_abs``
(``frozen.load``), ``xema_fill`` (the fill check of ``rain_arms.fill_holes``; ``None`` also when
there was no hole), ``tail_overlap`` (``None`` also without a CDS tail) and ``live_archive``
(``"ok"``, or ``"no previous bundle"``). ``UpdateBlocked`` is
raised after a blocked log; an unexpected exception is logged as ``failed`` and re-raised. The
clock is ``_now()`` (real UTC); ``today`` only drives the date logic. Credentials never reach a
log or a reason: known credential values and URL user info are redacted from error texts.
"""

import hashlib
import json
import os
import re
import subprocess
import time
import zipfile
from datetime import UTC, date, datetime, timedelta
from pathlib import Path

import polars as pl

from rovellons import aoa, bundle, forecast, frozen, paths, rain_arms, table, weather
from rovellons import forecast_store as fs
from rovellons.ingest import cds, era5land, xema

EDH_REFRESH_DAYS = 31  # Earth Data Hub days re-fetched before the local end
TAIL_REFETCH_DAYS = 6  # CDS tail days re-fetched before its end (late corrections)
ERROR_CHARS = 200
BUNDLE_REASON_CHARS = 500
CREDENTIAL_VARS = (
    "GBIF_USER",
    "GBIF_PWD",
    "GBIF_EMAIL",
    "CDSAPI_URL",
    "CDSAPI_KEY",
    "EDH_API_KEY",
)


class UpdateBlocked(Exception):
    """The run stopped on a gate; its log (``status = "blocked"``) is written and in ``log``."""

    def __init__(self, reason: str, log: dict):
        super().__init__(reason)
        self.log = log


class _Blocked(Exception):
    """A gate stopped the run; ``run`` turns it into a blocked log and ``UpdateBlocked``."""


def _now() -> datetime:
    """The real UTC clock: ``computed_at``, ``started`` and ``finished`` (tests replace it)."""
    return datetime.now(UTC)


# --- small helpers ----------------------------------------------------------------------------


def _scrub(text: str) -> str:
    """``text`` without credential values from the environment or user info in URLs."""
    for var in CREDENTIAL_VARS:
        value = os.environ.get(var, "").strip()
        if len(value) >= 4:
            text = text.replace(value, "[redacted]")
    return re.sub(r"://[^/@\s]+@", "://[redacted]@", text)


def _first_line(exc: BaseException) -> str:
    lines = str(exc).splitlines()
    return _scrub(lines[0] if lines else "")[:ERROR_CHARS]


def _error_text(exc: BaseException) -> str:
    return f"{type(exc).__name__}: {_first_line(exc)}"


def _iso(days) -> list[str]:
    return [d.isoformat() for d in days]


def _git_commit() -> str | None:
    sha = os.environ.get("GITHUB_SHA", "").strip()
    if sha:
        return sha
    try:
        out = subprocess.run(
            ["git", "rev-parse", "HEAD"],
            cwd=paths.repo_root(),
            capture_output=True,
            text=True,
            timeout=10,
            check=True,
        )
    except OSError, RuntimeError, subprocess.SubprocessError:
        return None
    return out.stdout.strip() or None


def _new_run_id() -> str:
    """``forecast_store.new_run_id()`` not yet used by a log (ids have whole seconds)."""
    while True:
        run_id = fs.new_run_id()
        if not (fs.root() / "runs" / f"{run_id}.json").exists():
            return run_id
        time.sleep(0.2)


def _season(week: date) -> int:
    return week.year - (week.month < weather.SEASON_START_MONTH)


def _season_span(season: int, last_week: date) -> tuple[date, date] | None:
    """First and last Monday of ``season`` within ``weather.FIRST_WEEK`` … ``last_week``."""
    start = date(season, weather.SEASON_START_MONTH, 1)
    first = max(start + timedelta(days=-start.weekday() % 7), weather.FIRST_WEEK)
    end = date(season + 1, weather.SEASON_START_MONTH, 1) - timedelta(days=1)
    last = min(end - timedelta(days=end.weekday()), last_week)
    return (first, last) if first <= last else None


def _tail_path() -> Path:
    return paths.raw("era5land") / era5land.TAIL_FILE


def _tail_end() -> date | None:
    path = _tail_path()
    return era5land._last_day(path) if path.exists() else None


def _baseline_path() -> Path:
    return fs.root() / "model" / "push_baseline.parquet"


def _hindcast_seasons() -> set[int]:
    directory = fs.root() / "hindcast"
    if not directory.is_dir():
        return set()
    return {
        int(f.stem.removeprefix("season="))
        for f in directory.glob("season=*.parquet")
        if not f.name.startswith(".")
    }


# --- step 1: fetches and the overlap gate -------------------------------------------------------


def _xema_since() -> date:
    path = paths.raw("xema") / "daily_1300.parquet"
    last = pl.scan_parquet(path).select(pl.col("data_lectura").max()).collect().item()
    return last - timedelta(days=rain_arms.REVISE_DAYS)


def _fetch(log: dict, today: date) -> None:
    errors = log["fetch_errors"]
    try:
        xema.fetch_since(_xema_since())
    except Exception as exc:
        errors["xema"] = _error_text(exc)
    try:
        filled = rain_arms.fill_holes()
    except rain_arms.FillMismatch as exc:
        raise _Blocked("xema fill check") from exc
    except Exception as exc:
        errors["xema_fill"] = _error_text(exc)
    else:
        log["inputs"]["xema_filled_days"] = _iso(filled["filled"])
        check = filled["check"]  # None when there were no holes to fill
        log["checks"]["xema_fill"] = check and {
            k: v.isoformat() if isinstance(v, date) else v for k, v in check.items()
        }
    try:
        start = era5land.edh_end() + timedelta(days=1)
        tail_end = _tail_end()
        if tail_end is not None:
            start = max(start, tail_end - timedelta(days=TAIL_REFETCH_DAYS))
        if start <= today:
            cds.fetch_tail(start, today)
    except Exception as exc:
        errors["cds"] = _error_text(exc)
    try:
        local = era5land.edh_end()
        if era5land.edh_remote_end() > local:
            era5land.refresh_edh(local - timedelta(days=EDH_REFRESH_DAYS))
            log["edh_refreshed"] = True
    except Exception as exc:
        errors["edh"] = _error_text(exc)


def _overlap_gate(log: dict) -> None:
    if not _tail_path().exists():
        return
    result = era5land.tail_overlap()
    log["tail_overlap"] = result
    if result["days"] and not result["ok"]:
        raise _Blocked(
            f"temperature overlap: {result['days']} shared days, "
            f"max |Δtmax| {result['max_abs_tmax_k']:.2f} K, "
            f"max |Δtmin| {result['max_abs_tmin_k']:.2f} K "
            f"(limit {era5land.TEMP_OVERLAP_MAX_K} K); "
            f"check {era5land.TAIL_FILE}, then delete it so the tail is fetched again"
        )
    log["checks"]["tail_overlap"] = result


# --- step 5: predictions ----------------------------------------------------------------------


def _load_models(log: dict) -> tuple[frozen.FrozenM2, aoa.AOA]:
    """The frozen model and the AOA. A missing frozen file, a model that fails ``frozen.load``'s
    checks and an absent or unreadable ``aoa.npz`` block (ADR-0023 decision 14)."""
    try:
        model = frozen.load()
    except FileNotFoundError as exc:
        name = Path(exc.filename).name if exc.filename else _first_line(exc)
        raise _Blocked(f"frozen model missing: {name}; run rovellons freeze m2") from exc
    except frozen.FrozenMismatch as exc:
        raise _Blocked(f"frozen model: {_first_line(exc)}") from exc
    log["checks"]["reference_max_abs"] = model.reference_max_abs
    if not aoa.aoa_path().is_file():
        raise _Blocked("aoa missing: run rovellons freeze aoa")
    try:
        area = aoa.load()
    except (OSError, ValueError, KeyError, EOFError, zipfile.BadZipFile) as exc:
        raise _Blocked(f"aoa unreadable: {_error_text(exc)}; run rovellons freeze aoa") from exc
    return model, area


def _computed_baseline(model: frozen.FrozenM2, last_week: date) -> pl.DataFrame:
    """``forecast.push_baseline`` over the training seasons, keeping per season only the push
    contributions and their keys (never all seasons' full predictions at once)."""
    parts = []
    first = _season(weather.FIRST_WEEK)
    for season in range(first, min(frozen.SEASONS_MAX, _season(last_week)) + 1):
        span = _season_span(season, last_week)
        if span is None:
            continue
        preds = forecast.predict(forecast.rows(*span), model)
        parts.append(preds.select("cell", "iso_week", "season", *forecast.PUSH_COLUMNS))
    return forecast.push_baseline(pl.concat(parts))


def _save_baseline(baseline: pl.DataFrame) -> None:
    fs._atomic_parquet(baseline, _baseline_path())


def _season_preds(
    span: tuple[date, date], model: frozen.FrozenM2, area: aoa.AOA, baseline: pl.DataFrame
) -> pl.DataFrame:
    preds = forecast.predict(forecast.rows(*span), model)
    inside = aoa.inside(area, preds)
    return (
        forecast.pushes(preds, baseline)
        .with_columns(pl.Series("aoa_inside", inside), pl.col("season").cast(pl.Int32))
        .select(fs.COLUMNS)
    )


def _old_weeks(season: int) -> set[date]:
    path = fs.hindcast_path(season)
    if not path.is_file():
        return set()
    return set(pl.read_parquet(path, columns=["week_start"])["week_start"].to_list())


def _provenance_path() -> Path:
    return fs.provenance_path()


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _provenance(model: frozen.FrozenM2) -> dict:
    """What the hindcast store was predicted with: the pickle actually loaded (the committed one
    or a rebuilt one named by its sidecar), the AOA and the frozen cells."""
    return {
        "pickle_sha256": model.pickle_sha256,
        "aoa_sha256": _sha256(aoa.aoa_path()),
        "cells_sha256": _sha256(frozen.frozen_dir() / "cells.json"),
    }


def _stored_provenance() -> dict | None:
    path = _provenance_path()
    return json.loads(path.read_text()) if path.is_file() else None


def _write_provenance(provenance: dict) -> None:
    path = _provenance_path()
    tmp = path.with_name(f".{path.name}.tmp")
    tmp.write_text(json.dumps(provenance, indent=2))
    os.replace(tmp, path)


def _hindcast(log: dict, last_week: date, full: bool) -> frozen.FrozenM2:
    """Predict and write the seasons; return the loaded model (the bundle names its pickle)."""
    model, area = _load_models(log)
    first, last = _season(weather.FIRST_WEEK), _season(last_week)
    seasons = range(first, last + 1)
    existing = _hindcast_seasons()
    provenance = _provenance(model)
    full = (
        full or not existing or not _baseline_path().is_file() or _stored_provenance() != provenance
    )
    if full:
        _provenance_path().unlink(missing_ok=True)  # until every season is written again
        todo = list(seasons)
        baseline = _computed_baseline(model, last_week)
        _save_baseline(baseline)
    else:
        todo = sorted({s for s in (last - 1, last) if s >= first} | (set(seasons) - existing))
        baseline = pl.read_parquet(_baseline_path())
    added: list[date] = []
    for season in todo:
        span = _season_span(season, last_week)
        if span is None:
            continue
        preds = _season_preds(span, model, area, baseline)
        added += sorted(set(preds["week_start"].unique().to_list()) - _old_weeks(season))
        fs.write_hindcast(season, preds)
        del preds  # one season's frame at a time
        log["seasons_recomputed"].append(season)
    cells = frozen.cells()
    for season in sorted(existing - set(todo)):
        span = _season_span(season, last_week)
        if span is not None:
            fs.refresh_counts(season, forecast._counts(*span, cells))
    log["weeks_added"] = _iso(sorted(added))
    if full:
        _write_provenance(provenance)
    return model


# --- step 6: live weeks -----------------------------------------------------------------------


def _live_archive_check(log: dict) -> None:
    """Every week in the previous bundle's ``live_sha256`` must still have its live file with the
    same SHA-256 (a partial sync-down or a manual delete must not be refilled with new values
    under a ``retro`` label, ADR-0008 live check). Runs before the store is written; blocks."""
    previous = bundle.manifest_live_sha256()
    if previous is None:
        log["checks"]["live_archive"] = "no previous bundle"
        return
    bad = []
    for key, digest in sorted(previous.items()):
        path = fs.live_path(date.fromisoformat(key))
        if not (path.is_file() and _sha256(path) == digest):
            bad.append(key)
    if bad:
        raise _Blocked(
            f"live archive changed: {len(bad)} week(s) missing or different, first {bad[0]}"
        )
    log["checks"]["live_archive"] = "ok"


def _live(log: dict, last_week: date) -> None:
    have = set(fs.live_weeks())
    for season in range(fs.LIVE_FIRST_SEASON, _season(last_week) + 1):
        hind = pl.read_parquet(fs.hindcast_path(season))
        for week in sorted(hind["week_start"].unique().to_list()):
            if week > last_week or week in have:
                continue
            try:
                fs.write_live(week, hind.filter(pl.col("week_start") == week), _now())
            except fs.LiveExists:
                continue  # a concurrent run wrote it first; its file stands
            log["live_written"].append(week.isoformat())


# --- steps 7 and 8: bundle and change ---------------------------------------------------------


def _publish(log: dict, model: frozen.FrozenM2) -> str:
    try:
        path = bundle.write(run_id=log["run_id"], model=model)
    except bundle.BandsMissing as exc:
        raise _Blocked("bands missing: run rovellons freeze bands") from exc
    except bundle.BundleInvalid as exc:  # the previous bundle stays on disk
        reason = _scrub("bundle invalid: " + "; ".join(exc.errors[:5]))
        raise _Blocked(reason[:BUNDLE_REASON_CHARS]) from exc
    return bundle.content_hash(path)


def _previous_hash() -> str | None:
    """The hash of the latest earlier run that wrote a valid bundle."""
    for run in reversed(fs.read_runs()):
        if run.get("status") in ("published", "no-change") and run.get("bundle_hash"):
            return run["bundle_hash"]
    return None


def _waiting(last_week: date, xema_last: date, era5_end: date) -> str:
    nxt = last_week + timedelta(days=7)
    return (
        f"the week of {nxt} needs weather to {nxt - timedelta(days=1)}; "
        f"temperature (ERA5-Land) ends {era5_end}, rain (XEMA) is complete to {xema_last}"
    )


# --- the run ----------------------------------------------------------------------------------


def _steps(log: dict, today: date, full: bool, fetch: bool) -> None:
    if fetch:
        _fetch(log, today)
    _overlap_gate(log)

    xema_last = rain_arms.last_complete_day()
    era5_end = era5land.weather_end()
    tail_end = _tail_end()
    rain_arms.extend_xema(xema_last)
    manifest = table.build(today)
    log["inputs"] |= {
        "xema_last_complete": xema_last.isoformat(),
        "era5land_end": era5_end.isoformat(),
        "edh_end": era5land.edh_end().isoformat(),
        "tail_end": tail_end.isoformat() if tail_end else None,
        "gbif": {
            q: {"key": manifest["gbif"][q]["key"], "doi": manifest["gbif"][q]["doi"]}
            for q in ("deliciosi", "fungi")
        },
    }

    last_week = forecast.last_forecast_week(min(xema_last, era5_end))
    log["last_week"] = last_week.isoformat()
    if last_week < forecast.last_forecast_week(today - timedelta(days=1)):
        log["waiting"] = _waiting(last_week, xema_last, era5_end)
    live = fs.live_weeks()
    if live and last_week < live[-1]:
        raise _Blocked(
            f"weather end moved back: last computable week {last_week}, newest live week "
            f"{live[-1]} (rain complete to {xema_last}, temperature to {era5_end})"
        )
    _live_archive_check(log)
    model = _hindcast(log, last_week, full)
    _live(log, last_week)

    log["bundle_hash"] = _publish(log, model)
    previous = _previous_hash()
    log["changed"] = previous is None or previous != log["bundle_hash"]
    log["status"] = "published" if log["changed"] else "no-change"
    if not log["changed"]:
        log["reason"] = "no change: " + _waiting(last_week, xema_last, era5_end)


def _finish(log: dict) -> None:
    log["finished"] = _now().isoformat()
    fs.write_run(log)


def run(today: date | None = None, full: bool = False, fetch: bool = True) -> dict:
    """Run the update and return its log (also written by ``forecast_store.write_run``).

    Raises ``UpdateBlocked`` after writing a blocked log; re-raises any other exception after
    writing a ``failed`` log.
    """
    started = _now()
    today = today or started.date()
    log = {
        "run_id": _new_run_id(),
        "today": today.isoformat(),
        "started": started.isoformat(),
        "finished": None,
        "git_commit": _git_commit(),
        "inputs": {
            "xema_last_complete": None,
            "xema_filled_days": [],
            "era5land_end": None,
            "edh_end": None,
            "tail_end": None,
            "gbif": None,
        },
        "fetch_errors": {},
        "edh_refreshed": False,
        "tail_overlap": None,
        "checks": {
            "reference_max_abs": None,
            "xema_fill": None,
            "tail_overlap": None,
            "live_archive": None,
        },
        "last_week": None,
        "waiting": None,
        "weeks_added": [],
        "live_written": [],
        "seasons_recomputed": [],
        "bundle_hash": None,
        "changed": False,
        "status": None,
        "reason": None,
    }
    try:
        _steps(log, today, full, fetch)
    except _Blocked as blocked:
        log |= {"status": "blocked", "reason": str(blocked), "bundle_hash": None, "changed": False}
        _finish(log)
        raise UpdateBlocked(str(blocked), log) from blocked.__cause__
    except Exception as exc:
        log |= {
            "status": "failed",
            "reason": _error_text(exc),
            "bundle_hash": None,
            "changed": False,
        }
        _finish(log)
        raise
    _finish(log)
    return log


def summary(log: dict) -> dict:
    """The short form the command line prints."""
    return {
        "run_id": log["run_id"],
        "status": log["status"],
        "reason": log["reason"],
        "last_week": log["last_week"],
        "weeks_added": len(log["weeks_added"]),
        "live_written": len(log["live_written"]),
        "bundle_hash": log["bundle_hash"],
        "waiting": log["waiting"],
        "fetch_errors": sorted(log["fetch_errors"]),
    }
