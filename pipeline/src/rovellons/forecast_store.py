"""Where weekly M2 predictions live on disk: a hindcast and a write-once live archive.

Layout under ``paths.data_root()/forecast`` (resolved on each call):

* ``hindcast/season=YYYY.parquet``: every cell-week of a season; overwritten when inputs change.
* ``live/week=YYYY-MM-DD.parquet``: one week as first computed; written once, never again, so
  that live forecasts can be checked later [INF].
* ``runs/<run_id>.json``: one log per run; ``model/`` and ``bundle/`` belong to later tasks.

Labels (seasons run August–July, ``splits.season``): ``training`` for season <= 2022, ``test``
for 2023–2025, and from 2026 on ``live`` when the week was computed on or before its Sunday (UTC
date), else ``retro``.
"""

import json
import os
import uuid
from datetime import UTC, date, datetime, timedelta
from pathlib import Path
from typing import Literal

import polars as pl

from rovellons import forecast, frozen, paths, splits

EVALUATED_MONTHS = (9, 10, 11, 12)
LIVE_FIRST_SEASON = 2026
COUNTS = ("n_pres_obsdays", "n_bg_obsdays")
KEY = ("cell", "week_start")
COLUMNS = (
    "cell",
    "week_start",
    "season",
    *("p", "p_lo", "p_hi"),
    *forecast.CONTRIBUTIONS,
    "push",
    "p_28d",
    "aoa_inside",
    *COUNTS,
)
SCHEMA = {
    "cell": pl.UInt64,
    "week_start": pl.Date,
    "season": pl.Int32,
    **dict.fromkeys(("p", "p_lo", "p_hi", *forecast.CONTRIBUTIONS, "p_28d"), pl.Float64),
    "push": pl.UInt8,
    "aoa_inside": pl.Boolean,
    **dict.fromkeys(COUNTS, pl.UInt32),
}
NOT_NULL = tuple(c for c in COLUMNS if c not in ("cell", "week_start", "season", *COUNTS))
FLOATS = tuple(c for c, t in SCHEMA.items() if t == pl.Float64)
COMPUTED_AT = pl.Datetime("us", "UTC")
Label = Literal["training", "test", "live", "retro"]


class LiveExists(FileExistsError):
    """The live file of a week already exists; live files are never rewritten."""


def root() -> Path:
    return paths.data_root() / "forecast"


def _season_of(week_start: date) -> int:
    return week_start.year - (week_start.month < 8)


def label(week_start: date, computed_at: datetime | None) -> Label:
    season = _season_of(week_start)
    if season <= frozen.SEASONS_MAX:
        return "training"
    if season <= splits.TEST_SEASONS[-1]:
        return "test"
    if computed_at is None:
        raise ValueError(f"week {week_start} is live: computed_at is required")
    if computed_at.tzinfo is None:
        raise ValueError("computed_at must be timezone-aware")
    on_time = computed_at.astimezone(UTC).date() <= week_start + timedelta(days=6)
    return "live" if on_time else "retro"


def evaluated_window(week_start: date) -> bool:
    return week_start.month in EVALUATED_MONTHS


def _tmp(dest: Path) -> Path:
    """A unique dot-prefixed temp name beside ``dest``; readers ignore dot names."""
    dest.parent.mkdir(parents=True, exist_ok=True)
    return dest.parent / f".tmp-{uuid.uuid4().hex}"


def _atomic_parquet(df: pl.DataFrame, dest: Path) -> None:
    """Replace ``dest`` atomically; for hindcast files, which may be overwritten."""
    tmp = _tmp(dest)
    try:
        df.write_parquet(tmp, compression="zstd")
        os.replace(tmp, dest)
    finally:
        tmp.unlink(missing_ok=True)


def _publish_new(write, dest: Path) -> None:
    """Write through ``write(tmp)`` and hard-link to ``dest``; raises ``FileExistsError`` when
    ``dest`` exists, without ever touching it. The temp file is removed in every outcome."""
    tmp = _tmp(dest)
    try:
        write(tmp)
        os.link(tmp, dest)
    finally:
        tmp.unlink(missing_ok=True)


def _checked(preds: pl.DataFrame) -> pl.DataFrame:
    """``preds`` in ``COLUMNS`` order; raises on a missing or extra column, a wrong dtype or a
    duplicated ``(cell, week_start)``. A Float32 column is widened to Float64."""
    if set(preds.columns) != set(COLUMNS) or len(preds.columns) != len(COLUMNS):
        missing = sorted(set(COLUMNS) - set(preds.columns))
        extra = sorted(set(preds.columns) - set(COLUMNS))
        raise ValueError(f"columns differ from the store's: missing {missing}, extra {extra}")
    out = preds.select(COLUMNS)
    for name, dtype in SCHEMA.items():
        have = out.schema[name]
        if have == dtype:
            continue
        if name == "p_28d" and have == pl.Float32:
            out = out.with_columns(pl.col(name).cast(pl.Float64))
        else:
            raise ValueError(f"column {name} is {have}, expected {dtype}")
    for name in NOT_NULL:
        col = out[name]
        if col.null_count() or (name in FLOATS and col.is_nan().any()):
            raise ValueError(f"column {name} has nulls or NaN")
    if out.select(KEY).is_duplicated().any():
        raise ValueError("duplicated (cell, week_start) rows")
    if out.filter(pl.col("season") != splits.season().cast(pl.Int32)).height:
        raise ValueError("column season disagrees with week_start")
    return out


def hindcast_path(season: int) -> Path:
    return root() / "hindcast" / f"season={season}.parquet"


def live_path(week_start: date) -> Path:
    return root() / "live" / f"week={week_start.isoformat()}.parquet"


def provenance_path() -> Path:
    """``model/store_provenance.json``: what the hindcast was predicted with (``update``)."""
    return root() / "model" / "store_provenance.json"


def write_hindcast(season: int, preds: pl.DataFrame) -> Path:
    """Write (or overwrite) the season's hindcast; every row must belong to ``season``."""
    out = _checked(preds)
    outside = out.filter(pl.col("season") != season).height
    if outside:
        raise ValueError(f"{outside} rows are outside season {season}")
    dest = hindcast_path(season)
    _atomic_parquet(out, dest)
    return dest


def write_live(
    week_start: date,
    preds: pl.DataFrame,
    computed_at: datetime,
    temp_filled_days: int = 0,
    temp_fill_source: str | None = None,
) -> Path:
    """Write the week's live file once. Raises ``LiveExists`` when it exists, before writing.

    ``temp_filled_days`` and ``temp_fill_source`` (ADR-0024 decision 4) record how many of the
    days the week's temperature means end on came from the fill instead of ERA5-Land, and from
    which source (``None`` when none did). Files written before 2026-12-01 lack both columns."""
    if computed_at.tzinfo is None:
        raise ValueError("computed_at must be timezone-aware")
    if not 0 <= temp_filled_days <= 255 or (temp_filled_days > 0) != (temp_fill_source is not None):
        raise ValueError("a fill source goes with filled days, and only with them")
    if _season_of(week_start) < LIVE_FIRST_SEASON:
        raise ValueError(f"week {week_start}: only seasons from {LIVE_FIRST_SEASON} are live")
    dest = live_path(week_start)
    if dest.exists():
        raise LiveExists(str(dest))
    out = _checked(preds)
    if out.height == 0 or (out["week_start"] != week_start).any():
        raise ValueError(f"rows must all be of the week {week_start}")
    utc = computed_at.astimezone(UTC)
    out = out.with_columns(
        pl.lit(utc).cast(COMPUTED_AT).alias("computed_at"),
        pl.lit(label(week_start, utc)).alias("label"),
        pl.lit(temp_filled_days, dtype=pl.UInt8).alias("temp_filled_days"),
        pl.lit(temp_fill_source, dtype=pl.String).alias("temp_fill_source"),
    )
    try:
        _publish_new(lambda tmp: out.write_parquet(tmp, compression="zstd"), dest)
    except FileExistsError as exc:
        raise LiveExists(str(dest)) from exc
    return dest


def live_weeks() -> list[date]:
    directory = root() / "live"
    if not directory.is_dir():
        return []
    weeks = []
    for f in directory.iterdir():
        if f.name.startswith("."):
            continue
        if f.suffix == ".parquet" and f.stem.startswith("week="):
            try:
                weeks.append(date.fromisoformat(f.stem.removeprefix("week=")))
                continue
            except ValueError:
                pass
        raise ValueError(f"unexpected file in the live archive: {f.name}")
    return sorted(weeks)


def read_season(season: int) -> pl.DataFrame:
    """The hindcast with live weeks' predictions taken from their live files.

    Counts always come from the hindcast (newest GBIF). Adds ``label`` and ``computed_at`` (null
    for training and test weeks). A week of a season from 2026 on without a live file raises.
    """
    hind = pl.read_parquet(hindcast_path(season))
    if season < LIVE_FIRST_SEASON:
        name = "training" if season <= frozen.SEASONS_MAX else "test"
        return hind.with_columns(
            pl.lit(name).alias("label"), pl.lit(None, dtype=COMPUTED_AT).alias("computed_at")
        ).sort("week_start", "cell")
    cols = [*COLUMNS, "label", "computed_at"]
    parts = []
    for week in sorted(hind["week_start"].unique().to_list()):
        path = live_path(week)
        if not path.exists():
            raise ValueError(f"no live file for week {week}: a run stopped half-way")
        rows = hind.filter(pl.col("week_start") == week)
        live = pl.read_parquet(path)
        merged = rows.select(*KEY, *COUNTS).join(
            live.drop("season", *COUNTS), on=list(KEY), how="inner", maintain_order="left"
        )
        if merged.height != rows.height:
            raise ValueError(f"the live file of week {week} lacks cells of the hindcast")
        # Select per week: live files from before ADR-0024 lack its two fill columns.
        parts.append(merged.with_columns(season=pl.lit(season, dtype=pl.Int32)).select(cols))
    return pl.concat(parts).sort("week_start", "cell")


def refresh_counts(season: int, counts: pl.DataFrame) -> Path:
    """Replace the two count columns of the season's hindcast; missing cell-weeks become 0."""
    path = hindcast_path(season)
    if not path.is_file():
        raise FileNotFoundError(str(path))
    hind = pl.read_parquet(path)
    new = counts.select(
        pl.col("cell").cast(pl.UInt64),
        "week_start",
        pl.col(COUNTS).cast(pl.UInt32),
    )
    if new.select(KEY).is_duplicated().any():
        raise ValueError("duplicated (cell, week_start) rows in counts")
    out = (
        hind.drop(COUNTS)
        .join(new, on=list(KEY), how="left", maintain_order="left")
        .with_columns(pl.col(COUNTS).fill_null(0))
        .select(hind.columns)
    )
    _atomic_parquet(out, path)
    return path


def new_run_id() -> str:
    return datetime.now(UTC).strftime("%Y%m%dT%H%M%SZ")


def write_run(log: dict) -> Path:
    """Write ``runs/<run_id>.json`` from ``log["run_id"]``; refuses to overwrite a run."""
    dest = root() / "runs" / f"{log['run_id']}.json"
    _publish_new(lambda tmp: tmp.write_text(json.dumps(log, indent=2)), dest)
    return dest


def read_runs() -> list[dict]:
    """Every run log (not the ``rebuild-…`` files), sorted by ``run_id``."""
    directory = root() / "runs"
    if not directory.is_dir():
        return []
    files = [f for f in directory.glob("*.json") if not f.name.startswith((".", "rebuild-"))]
    return [json.loads(f.read_text()) for f in sorted(files)]
