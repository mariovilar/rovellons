"""Meteocat XEMA daily station data from the Generalitat open-data portal (Socrata).

- Daily values (``7bvh-jvq2``): long format station × day × variable, all stations from the
  start of measurements. Variables kept: daily precipitation 0–24 h (1300), daily Tmax (1001)
  and Tmin (1002). Variable 1301 (precipitation 8–8 h) is not fetched.
- Sub-daily rain (``nzvn-apee``, variable 35: mm of each 30-minute period, UTC stamp = start of
  the period): its day totals equal the daily values within 0.1 mm (checked 2026-11-13, 187
  stations, three days) [DATA]. Used to fill holes of the daily mirror (``rain_arms.fill_holes``).
- Station metadata (``yqwd-vj5e``): coordinates, altitude, ``data_inici`` / ``data_fi``.

Licence: the portal lists "See Terms of Use"; not yet checked. No key, token or quota is needed.
Raw ingestion only: one Parquet file per variable plus ``manifest.json`` under data/raw/xema/.
"""

import json
import time
from collections.abc import Iterator
from datetime import UTC, date, datetime, timedelta
from pathlib import Path

import polars as pl
import requests

from rovellons import paths

SOCRATA = "https://analisi.transparenciacatalunya.cat/resource"
DAILY = "7bvh-jvq2"
STATIONS = "yqwd-vj5e"
SUBDAILY = "nzvn-apee"
SUBDAILY_RAIN = "35"
SUBDAILY_READINGS = {"SH": 48, "HO": 24}  # readings of a complete day by period base
SUBDAILY_FILE = "subdaily_1300.parquet"
VARIABLES = {"1300": "p_mm", "1001": "tmax_c", "1002": "tmin_c"}
PAGE = 50_000
RETRIES = 3

DAILY_COLUMNS = [
    "codi_estacio",
    "data_lectura",
    "codi_variable",
    "valor",
    "unitat",
    "hora_tu",
    "estat",
]


def _get_json(dataset: str, params: dict) -> list[dict]:
    """GET one page; retry HTTP 429/5xx and connection errors with backoff, then raise."""
    url = f"{SOCRATA}/{dataset}.json"
    for attempt in range(RETRIES + 1):
        try:
            r = requests.get(url, params=params, timeout=120)
            if r.status_code != 429 and r.status_code < 500:
                r.raise_for_status()
                return r.json()
            error: Exception = requests.HTTPError(f"HTTP {r.status_code} for {url}", response=r)
        except (requests.ConnectionError, requests.Timeout) as e:
            error = e
        if attempt == RETRIES:
            raise error
        time.sleep(2 * 4**attempt)
    raise AssertionError("unreachable")


def pages(dataset: str, where: str | None, order: str) -> Iterator[list[dict]]:
    """Pages of ``PAGE`` rows, ending after the first page shorter than ``PAGE``."""
    offset = 0
    while True:
        params = {"$limit": PAGE, "$offset": offset, "$order": order}
        if where:
            params["$where"] = where
        rows = _get_json(dataset, params)
        if rows:
            yield rows
        if len(rows) < PAGE:
            return
        offset += PAGE


def _atomic_parquet(df: pl.DataFrame, dest: Path) -> None:
    tmp = dest.with_suffix(".part")
    df.write_parquet(tmp, compression="zstd")
    tmp.replace(dest)


def fetch_stations() -> Path:
    """All station metadata as strings, without the geocoded and computed-region columns."""
    rows = [r for page in pages(STATIONS, None, "codi_estacio") for r in page]
    keys = list(
        dict.fromkeys(
            k for r in rows for k in r if k != "geocoded_column" and not k.startswith(":@")
        )
    )
    df = pl.DataFrame(
        {k: [None if r.get(k) is None else str(r[k]) for r in rows] for k in keys},
        schema=dict.fromkeys(keys, pl.String),
    )
    dest = paths.raw("xema") / "stations.parquet"
    _atomic_parquet(df, dest)
    return dest


def _daily_page(rows: list[dict]) -> pl.DataFrame:
    df = pl.DataFrame(
        {c: [r.get(c) for r in rows] for c in DAILY_COLUMNS},
        schema=dict.fromkeys(DAILY_COLUMNS, pl.String),
    )
    return df.with_columns(
        pl.col("data_lectura").str.slice(0, 10).str.to_date("%Y-%m-%d"),
        pl.col("valor").cast(pl.Float64),
    )


def _read_manifest(out: Path) -> dict:
    path = out / "manifest.json"
    return json.loads(path.read_text()) if path.exists() else {}


def _save_manifest(out: Path, manifest: dict) -> None:
    tmp = out / "manifest.json.part"
    tmp.write_text(json.dumps(manifest, indent=2))
    tmp.replace(out / "manifest.json")


def _write_manifest(out: Path, summary: dict) -> None:
    manifest = {
        "retrieved": datetime.now(UTC).isoformat(timespec="seconds"),
        "datasets": {"daily": DAILY, "stations": STATIONS},
        "variables": summary,
    }
    kept = _read_manifest(out).get("subdaily")
    if kept is not None:
        manifest["subdaily"] = kept
    _save_manifest(out, manifest)


def _summary(df: pl.DataFrame) -> dict:
    last = df["data_lectura"].max()
    return {"rows": df.height, "max_date": None if last is None else last.isoformat()}


def fetch_daily() -> Path:
    """Full history of each variable to ``daily_<code>.parquet``, plus ``manifest.json``."""
    out = paths.raw("xema")
    summary = {}
    for code in VARIABLES:
        frames = [_daily_page(p) for p in pages(DAILY, f"codi_variable='{code}'", "id")]
        df = pl.concat(frames) if frames else _daily_page([])
        _atomic_parquet(df, out / f"daily_{code}.parquet")
        summary[code] = _summary(df)
    _write_manifest(out, summary)
    return out


def fetch_since(since: date) -> Path:
    """Replace the days from ``since`` on in each ``daily_<code>.parquet`` with fresh rows.

    Rows with ``data_lectura < since`` are kept as they are. All variables are fetched before
    any file is written, and each file is replaced atomically, so a failed fetch changes nothing.
    """
    out = paths.raw("xema")
    merged = {}
    for code in VARIABLES:
        where = f"codi_variable='{code}' AND data_lectura >= '{since.isoformat()}T00:00:00.000'"
        frames = [_daily_page(p) for p in pages(DAILY, where, "id")]
        fresh = pl.concat(frames) if frames else _daily_page([])
        old = pl.read_parquet(out / f"daily_{code}.parquet")
        merged[code] = pl.concat(
            [old.filter(pl.col("data_lectura") < since), fresh.select(old.columns)]
        )
    for code, df in merged.items():
        _atomic_parquet(df, out / f"daily_{code}.parquet")
    _write_manifest(out, {code: _summary(df) for code, df in merged.items()})
    return out


def fetch() -> Path:
    fetch_stations()
    return fetch_daily()


SUBDAILY_COLUMNS = ["codi_estacio", "data_lectura", "valor_lectura", "codi_estat", "codi_base"]
SUBDAILY_SCHEMA = {
    "station": pl.String,
    "date": pl.Date,
    "p_mm": pl.Float64,
    "n_readings": pl.UInt32,
    "retrieved": pl.Datetime("us", "UTC"),
}


def subdaily_day_totals(rows: pl.DataFrame) -> pl.DataFrame:
    """Readings → ``station``, ``date``, ``p_mm``, ``n_readings`` per UTC day.

    A reading belongs to the UTC day of its stamp (the start of its period). Readings flagged
    ``codi_estat == "N"`` (not valid) and missing values are dropped first. A station-day is kept
    only with every reading of the day: 48 for base ``SH``, 24 for ``HO``; other bases are
    dropped. Repeated stamps count once.
    """
    ok = pl.col("valor_lectura").is_not_null() & pl.col("codi_estat").ne_missing("N")
    day = pl.col("data_lectura").dt.date().alias("date")
    full = pl.col("codi_base").replace_strict(SUBDAILY_READINGS, default=None)
    return (
        rows.filter(ok)
        .unique(subset=["codi_estacio", "data_lectura", "codi_base"], keep="first")
        .group_by(pl.col("codi_estacio").alias("station"), day, "codi_base")
        .agg(pl.col("valor_lectura").sum().alias("p_mm"), pl.len().alias("n_readings"))
        .filter(pl.col("n_readings") == full)
        .sort("n_readings", descending=True)
        .unique(subset=["station", "date"], keep="first")
        .select("station", "date", "p_mm", "n_readings")
        .sort("station", "date")
    )


def _subdaily_page(rows: list[dict]) -> pl.DataFrame:
    df = pl.DataFrame(
        {c: [r.get(c) for r in rows] for c in SUBDAILY_COLUMNS},
        schema=dict.fromkeys(SUBDAILY_COLUMNS, pl.String),
    )
    return df.with_columns(
        pl.col("data_lectura").str.slice(0, 19).str.to_datetime("%Y-%m-%dT%H:%M:%S"),
        pl.col("valor_lectura").cast(pl.Float64),
    )


def _save_subdaily(df: pl.DataFrame, out: Path) -> Path:
    dest = out / SUBDAILY_FILE
    _atomic_parquet(df, dest)
    manifest = _read_manifest(out)
    manifest["subdaily"] = {
        "dataset": SUBDAILY,
        "rows": df.height,
        "days": df["date"].n_unique(),
    }
    _save_manifest(out, manifest)
    return dest


def read_subdaily() -> pl.DataFrame:
    """The stored day totals (empty with the right schema when there is no file)."""
    path = paths.raw("xema") / SUBDAILY_FILE
    return pl.read_parquet(path) if path.exists() else pl.DataFrame(schema=SUBDAILY_SCHEMA)


def drop_subdaily_days(days: list[date]) -> None:
    """Remove ``days`` from the stored day totals (atomic)."""
    _save_subdaily(read_subdaily().filter(~pl.col("date").is_in(days)), paths.raw("xema"))


def fetch_subdaily_rain(days: list[date]) -> Path:
    """Fetch variable 35 for the UTC ``days``, one day per query, and merge the day totals into
    ``subdaily_1300.parquet``: the fetched days replace the same days of the file.

    All days are fetched before the file is written, so a failed fetch changes nothing.
    """
    out = paths.raw("xema")
    frames = []
    for d in sorted(set(days)):
        nxt = d + timedelta(days=1)
        where = (
            f"codi_variable='{SUBDAILY_RAIN}' AND data_lectura >= '{d.isoformat()}T00:00:00.000'"
            f" AND data_lectura < '{nxt.isoformat()}T00:00:00.000'"
        )
        pages_ = [_subdaily_page(p) for p in pages(SUBDAILY, where, "id")]
        if pages_:
            frames.append(subdaily_day_totals(pl.concat(pages_)).filter(pl.col("date") == d))
    fresh = (pl.concat(frames) if frames else pl.DataFrame(schema=SUBDAILY_SCHEMA)).with_columns(
        pl.lit(datetime.now(UTC)).cast(pl.Datetime("us", "UTC")).alias("retrieved"),
        pl.col("n_readings").cast(pl.UInt32),
    )
    merged = pl.concat(
        [read_subdaily().filter(~pl.col("date").is_in(days)), fresh.select(list(SUBDAILY_SCHEMA))]
    )
    return _save_subdaily(merged.sort("date", "station"), out)
