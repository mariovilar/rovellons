"""Open-Meteo IFS HRES 9 km temperature for the days ERA5-Land has not published yet (ADR-0024).

M2's temperature inputs are 14-day means of daily Tmax and Tmin at the ERA5-Land land points
(``era5land.load_daily``). ERA5-Land arrives about 6 days late, the XEMA rain about 2, so a week
used to wait about 4 days for temperature. This module fills at most ``K_MAX`` of those days:

- **Values:** Open-Meteo's ``ecmwf_ifs`` model (IFS HRES 9 km), hourly 2 m temperature, reduced
  as ERA5-Land is: the maximum and minimum of the 24 hourly values of a UTC day. Each point is
  read at its ERA5-Land grid-cell height (``elevation``), so Open-Meteo's height correction
  brings IFS to the same height [INST].
- **Offsets:** one per point and variable, the mean of IFS − Earth Data Hub ERA5-Land over
  September–November of 2024 and 2025 (owner, 2026-12-01; the free tier's daily calls ruled out
  whole seasons). ``fit_offsets`` writes them with the heights to
  ``pipeline/frozen/m2/openmeteo_offsets.json``; ``fetch_tail`` subtracts them.
- **Tail:** ``fetch_tail`` asks the live API for the last ``PAST_DAYS`` days and keeps complete
  past days in ``data/raw/openmeteo/ifs_tail.parquet`` (``point_id``, ``date``, ``tmax_c``,
  ``tmin_c``, corrected, and ``fetched_at``). A day fetched again replaces the stored one; days
  older than ``KEEP_DAYS`` are dropped.
- **Fill:** ``fill`` returns the tail's days after the last ERA5-Land day, up to a given day and
  at most ``K_MAX`` days, stopping at the first day that lacks a point. ``rovellons update``
  decides what to fill; ``forecast.rows`` appends the days.

The live API served the same values as the archive the check used (420 point-days, 2026-11-28 and
2026-12-01, ADR-0024) [DATA].

Open-Meteo's free API is for non-commercial use, under 10,000 calls a day, 5,000 an hour and 600
a minute; a request of more than 2 weeks counts as several calls [INST: open-meteo.com/en/pricing,
2026-12-01]. Requests go ``BATCH`` points at a time and are paced. Data: CC BY 4.0.
"""

import json
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import UTC, date, datetime, timedelta
from pathlib import Path

import polars as pl

from rovellons import frozen, paths
from rovellons.ingest import era5land

ARCHIVE = "https://archive-api.open-meteo.com/v1/archive"
LIVE = "https://api.open-meteo.com/v1/forecast"
MODEL = "ecmwf_ifs"
SOURCE = "Open-Meteo ecmwf_ifs (IFS HRES 9 km)"
K_MAX = 4  # owner, 2026-11-28 (ADR-0024)
PAST_DAYS = 7
KEEP_DAYS = 60
OFFSET_PERIODS = (
    (date(2024, 9, 1), date(2024, 11, 30)),
    (date(2025, 9, 1), date(2025, 11, 30)),
)
OFFSET_MIN_SHARE = 0.9  # a point needs IFS and ERA5-Land on this share of the periods' days
OFFSETS = "openmeteo_offsets.json"
TAIL_FILE = "ifs_tail.parquet"
BATCH = 50
LIVE_RATE = 8.0  # weighted calls a second for the tail: 480 a minute, under 600
FIT_RATE = 1.2  # for the offsets: 4,320 an hour, under 5,000
RETRY_WAIT = (60, 120, 300)
TIMEOUT = 120
TAIL_SCHEMA = {
    "point_id": pl.Int64,
    "date": pl.Date,
    "tmax_c": pl.Float64,
    "tmin_c": pl.Float64,
    "fetched_at": pl.Datetime("us", "UTC"),
}


# --- requests -----------------------------------------------------------------------------------


def weight(n_points: int, n_days: int) -> float:
    """Open-Meteo's count of a request for one variable: a call per point and 2 weeks."""
    return n_points * max(1.0, n_days / 14)


def _get(url: str, params: dict) -> list[dict]:
    """One request, retried after a pause on errors (HTTP 429 included); a list of locations."""
    query = f"{url}?{urllib.parse.urlencode(params, safe=',')}"
    for attempt in range(len(RETRY_WAIT) + 1):
        try:
            with urllib.request.urlopen(query, timeout=TIMEOUT) as r:
                out = json.load(r)
            return out if isinstance(out, list) else [out]
        except (urllib.error.URLError, TimeoutError, json.JSONDecodeError) as err:
            client_error = isinstance(err, urllib.error.HTTPError) and err.code in (400, 404)
            if client_error or attempt == len(RETRY_WAIT):
                raise
            time.sleep(RETRY_WAIT[attempt])
    raise AssertionError("unreachable")


def _batches(points: pl.DataFrame) -> list[pl.DataFrame]:
    return [points.slice(i, BATCH) for i in range(0, points.height, BATCH)]


def _coords(batch: pl.DataFrame) -> dict:
    return {
        "latitude": ",".join(f"{v:.1f}" for v in batch["lat"]),
        "longitude": ",".join(f"{v:.1f}" for v in batch["lon"]),
    }


def daily_extremes(locations: list[dict], point_ids: list[int]) -> pl.DataFrame:
    """``point_id``, ``date``, ``tmax_c``, ``tmin_c`` of the UTC days with all 24 hourly values."""
    if len(locations) != len(point_ids):
        raise ValueError(f"expected {len(point_ids)} locations, got {len(locations)}")
    frames = []
    for pid, loc in zip(point_ids, locations, strict=True):
        hourly = loc["hourly"]
        key = next(k for k in hourly if k.startswith("temperature_2m"))
        frames.append(
            pl.DataFrame(
                {"time": hourly["time"], "t": hourly[key]},
                schema={"time": pl.String, "t": pl.Float64},
            ).with_columns(pl.lit(pid, dtype=pl.Int64).alias("point_id"))
        )
    return (
        pl.concat(frames)
        .with_columns(pl.col("time").str.to_datetime("%Y-%m-%dT%H:%M").dt.date().alias("date"))
        .group_by("point_id", "date")
        .agg(
            pl.col("t").count().alias("n"),
            pl.col("t").max().alias("tmax_c"),
            pl.col("t").min().alias("tmin_c"),
        )
        .filter(pl.col("n") == 24)
        .drop("n")
        .sort("point_id", "date")
    )


# --- offsets ------------------------------------------------------------------------------------


def offsets_path() -> Path:
    return frozen.frozen_dir() / OFFSETS


def load_offsets() -> pl.DataFrame:
    """``point_id``, ``lat``, ``lon``, ``elevation_m``, ``tmax_k``, ``tmin_k`` (frozen file)."""
    data = json.loads(offsets_path().read_text())
    if data.get("model") != MODEL:
        raise ValueError(f"{OFFSETS} is for model {data.get('model')}, not {MODEL}")
    return pl.DataFrame(data["points"]).select(
        pl.col("point_id").cast(pl.Int64),
        pl.col("lat", "lon", "elevation_m", "tmax_k", "tmin_k").cast(pl.Float64),
    )


def land_points() -> pl.DataFrame:
    """``point_id``, ``lat``, ``lon`` of the ERA5-Land points the forecasts read (one day of
    ``load_daily``: it keeps the same points with or without a window of days)."""
    day = era5land.edh_end()
    daily, _ = era5land.load_daily(day, day)
    return daily.select("point_id", "lat", "lon").unique().sort("point_id")


def _cache() -> Path:
    path = paths.raw("openmeteo") / "offsets"
    path.mkdir(parents=True, exist_ok=True)
    return path


def grid_elevations(points: pl.DataFrame) -> pl.DataFrame:
    """``point_id`` and ``elevation_m``, the ERA5-Land grid-cell height Open-Meteo reports for
    ``models=era5_land`` with ``elevation=nan`` (cached in ``raw/openmeteo/offsets/``)."""
    out = _cache() / "era5land_elevation.parquet"
    if out.exists():
        cached = pl.read_parquet(out)
        if set(cached["point_id"]) >= set(points["point_id"]):
            return cached.join(points.select("point_id"), on="point_id", how="semi")
    rows = []
    for batch in _batches(points):
        day = OFFSET_PERIODS[0][0].isoformat()
        locs = _get(
            ARCHIVE,
            _coords(batch)
            | {
                "start_date": day,
                "end_date": day,
                "hourly": "temperature_2m",
                "models": "era5_land",
                "elevation": ",".join(["nan"] * batch.height),
                "timezone": "GMT",
            },
        )
        rows += [
            (pid, float(loc["elevation"])) for pid, loc in zip(batch["point_id"], locs, strict=True)
        ]
        time.sleep(weight(batch.height, 1) / FIT_RATE)
    df = pl.DataFrame(rows, schema={"point_id": pl.Int64, "elevation_m": pl.Float64}, orient="row")
    df.write_parquet(out)
    return df


def _elevation_param(batch: pl.DataFrame) -> str:
    return ",".join(f"{v:.0f}" for v in batch["elevation_m"])


def _archive_ifs(points: pl.DataFrame, start: date, end: date) -> pl.DataFrame:
    """Daily IFS extremes from the archive over ``start`` … ``end``, batch by batch (cached)."""
    frames = []
    n_days = (end - start).days + 1
    for batch in _batches(points):
        ids = batch["point_id"].to_list()
        out = _cache() / f"ifs_{start}_{end}_{ids[0]}_{ids[-1]}_{len(ids)}.parquet"
        if not out.exists():
            locs = _get(
                ARCHIVE,
                _coords(batch)
                | {
                    "start_date": start.isoformat(),
                    "end_date": end.isoformat(),
                    "hourly": "temperature_2m",
                    "models": MODEL,
                    "elevation": _elevation_param(batch),
                    "timezone": "GMT",
                },
            )
            daily_extremes(locs, ids).write_parquet(out)
            time.sleep(weight(batch.height, n_days) / FIT_RATE)
        frames.append(pl.read_parquet(out))
    return pl.concat(frames)


def offsets(ifs: pl.DataFrame, era: pl.DataFrame) -> pl.DataFrame:
    """Per point: mean IFS − ERA5-Land of Tmax and Tmin (K) over the days both have."""
    return (
        ifs.join(era.select("point_id", "date", "tmax_c", "tmin_c"), on=["point_id", "date"])
        .group_by("point_id")
        .agg(
            (pl.col("tmax_c") - pl.col("tmax_c_right")).mean().alias("tmax_k"),
            (pl.col("tmin_c") - pl.col("tmin_c_right")).mean().alias("tmin_k"),
            pl.len().alias("n_days"),
        )
        .sort("point_id")
    )


def fit_offsets() -> dict:
    """Fetch what the offsets need, fit them and write the frozen file; return its content."""
    points = land_points()
    points = points.join(grid_elevations(points), on="point_id", how="left")
    if points["elevation_m"].null_count():
        raise ValueError("Open-Meteo gave no ERA5-Land height for some points")
    ifs, era = [], []
    for start, end in OFFSET_PERIODS:
        ifs.append(_archive_ifs(points, start, end))
        daily, _ = era5land.load_daily(start, end)
        era.append(daily.select("point_id", "date", "tmax_c", "tmin_c"))
    fitted = offsets(pl.concat(ifs), pl.concat(era))
    n_days = sum((end - start).days + 1 for start, end in OFFSET_PERIODS)
    short = points.join(fitted, on="point_id", how="left").filter(
        pl.col("n_days").is_null() | (pl.col("n_days") < OFFSET_MIN_SHARE * n_days)
    )
    if short.height:
        raise ValueError(f"{short.height} points have IFS and ERA5-Land on too few days")
    table = points.join(fitted, on="point_id").sort("point_id")
    data = {
        "model": MODEL,
        "fitted_on": ARCHIVE,
        "reference": "Earth Data Hub ERA5-Land, edh_t2m_daily.nc (UTC-day max and min)",
        "periods": [[s.isoformat(), e.isoformat()] for s, e in OFFSET_PERIODS],
        "elevation": "ERA5-Land grid-cell height reported by Open-Meteo (models=era5_land)",
        "offset": "mean of IFS minus ERA5-Land, K; subtracted from IFS",
        "fitted_at": datetime.now(UTC).isoformat(timespec="seconds"),
        "points": [
            {
                "point_id": r["point_id"],
                "lat": round(r["lat"], 1),
                "lon": round(r["lon"], 1),
                "elevation_m": round(r["elevation_m"], 1),
                "tmax_k": round(r["tmax_k"], 4),
                "tmin_k": round(r["tmin_k"], 4),
                "n_days": r["n_days"],
            }
            for r in table.iter_rows(named=True)
        ],
    }
    offsets_path().write_text(json.dumps(data, indent=1) + "\n")
    return data


# --- the live tail ------------------------------------------------------------------------------


def tail_path() -> Path:
    return paths.raw("openmeteo") / TAIL_FILE


def read_tail() -> pl.DataFrame:
    path = tail_path()
    return pl.read_parquet(path) if path.exists() else pl.DataFrame(schema=TAIL_SCHEMA)


def correct(ifs: pl.DataFrame, offs: pl.DataFrame) -> pl.DataFrame:
    """IFS daily extremes minus each point's offsets; points without offsets are dropped."""
    return ifs.join(offs.select("point_id", "tmax_k", "tmin_k"), on="point_id").select(
        "point_id",
        "date",
        (pl.col("tmax_c") - pl.col("tmax_k")).alias("tmax_c"),
        (pl.col("tmin_c") - pl.col("tmin_k")).alias("tmin_c"),
    )


def merge_tail(old: pl.DataFrame, new: pl.DataFrame, today: date) -> pl.DataFrame:
    """``old`` with the days of ``new`` replaced, days before ``today − KEEP_DAYS`` dropped."""
    kept = old.filter(~pl.col("date").is_in(new["date"].unique().implode()))
    return (
        pl.concat(
            [
                kept.select(list(TAIL_SCHEMA)).cast(TAIL_SCHEMA),
                new.select(list(TAIL_SCHEMA)).cast(TAIL_SCHEMA),
            ]
        )
        .filter(pl.col("date") >= today - timedelta(days=KEEP_DAYS))
        .sort("date", "point_id")
    )


def fetch_tail(today: date) -> date | None:
    """Fetch the live API's last ``PAST_DAYS`` days into the tail; return its last day.

    Only UTC days before ``today`` with 24 hourly values at every point are kept: a day missing
    at one point is not stored for any (``fill`` would stop there anyway). Raises when the
    frozen offsets are missing.
    """
    offs = load_offsets()
    frames = []
    for batch in _batches(offs):
        ids = batch["point_id"].to_list()
        locs = _get(
            LIVE,
            _coords(batch)
            | {
                "elevation": _elevation_param(batch),
                "hourly": "temperature_2m",
                "models": MODEL,
                "past_days": PAST_DAYS,
                "forecast_days": 1,
                "timezone": "GMT",
            },
        )
        frames.append(daily_extremes(locs, ids))
        time.sleep(weight(batch.height, PAST_DAYS + 1) / LIVE_RATE)
    new = correct(pl.concat(frames).filter(pl.col("date") < today), offs)
    complete = (
        new.group_by("date").agg(pl.len().alias("n")).filter(pl.col("n") == offs.height)["date"]
    )
    new = new.filter(pl.col("date").is_in(complete.implode())).with_columns(
        pl.lit(datetime.now(UTC)).cast(TAIL_SCHEMA["fetched_at"]).alias("fetched_at")
    )
    if new.is_empty():
        return None
    merged = merge_tail(read_tail(), new, today)
    path = tail_path()
    tmp = path.with_name(f".{path.name}.tmp")
    merged.write_parquet(tmp)
    tmp.replace(path)
    return new["date"].max()


def fill(after: date, until: date, point_ids: list[int], tail: pl.DataFrame | None = None):
    """Tail rows (``point_id``, ``date``, ``tmax_c``, ``tmin_c``) for the days ``after + 1`` …
    ``min(until, after + K_MAX)``, in order, stopping at the first day that lacks one of
    ``point_ids``. Empty without a tail file or without such a day."""
    tail = read_tail() if tail is None else tail
    need = set(point_ids)
    days = []
    for k in range(1, K_MAX + 1):
        day = after + timedelta(days=k)
        if day > until:
            break
        have = set(tail.filter(pl.col("date") == day)["point_id"].to_list())
        if not need <= have:
            break
        days.append(day)
    return (
        tail.filter(
            pl.col("date").is_in(pl.Series(days, dtype=pl.Date).implode())
            & pl.col("point_id").is_in(pl.Series(sorted(need), dtype=pl.Int64).implode())
        )
        .select("point_id", "date", "tmax_c", "tmin_c")
        .sort("point_id", "date")
    )
