"""Meteocat XEMA daily station data from the Generalitat open-data portal (Socrata).

- Daily values (``7bvh-jvq2``): long format station × day × variable, all stations from the
  start of measurements. Variables kept: daily precipitation 0–24 h (1300), daily Tmax (1001)
  and Tmin (1002). Variable 1301 (precipitation 8–8 h) is not fetched.
- Station metadata (``yqwd-vj5e``): coordinates, altitude, ``data_inici`` / ``data_fi``.

Licence: the portal lists "See Terms of Use"; not yet checked. No key, token or quota is needed.
Raw ingestion only: one Parquet file per variable plus ``manifest.json`` under data/raw/xema/.
"""

import json
import time
from collections.abc import Iterator
from datetime import UTC, date, datetime
from pathlib import Path

import polars as pl
import requests

from rovellons import paths

SOCRATA = "https://analisi.transparenciacatalunya.cat/resource"
DAILY = "7bvh-jvq2"
STATIONS = "yqwd-vj5e"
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


def _write_manifest(out: Path, summary: dict) -> None:
    manifest = {
        "retrieved": datetime.now(UTC).isoformat(timespec="seconds"),
        "datasets": {"daily": DAILY, "stations": STATIONS},
        "variables": summary,
    }
    tmp = out / "manifest.json.part"
    tmp.write_text(json.dumps(manifest, indent=2))
    tmp.replace(out / "manifest.json")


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
