"""AEMET OpenData daily climatology for the four Catalan provinces.

- Station inventory (``inventarioestaciones/todasestaciones``): all of Spain, stored as returned.
- Daily climatology of all stations (``diarios/datos/.../todasestaciones``): at most 15 days per
  request, so the history from ``era5land.START`` is fetched in consecutive 15-day windows. Only
  rows of provinces in ``PROVINCES`` are kept, with values unchanged (strings; ``prec`` has a
  decimal comma and ``Ip`` for trace). Each window is a zstd Parquet file
  ``daily/<start>_<end>.parquet`` with one all-string column per key seen in it (null where a row
  lacks the key); a zero-row file marks an empty window. Older ``daily/*.json`` windows are
  converted on the next run.

Each request has two steps: the endpoint returns JSON with ``estado`` and a ``datos`` URL; the
``datos`` URL returns the JSON list, encoded latin-1. The key is the ``AEMET_API_KEY`` environment
variable (``uv run --env-file .env``); it is sent only to the API host and never printed, logged
or put in an error message. The free key is valid for 3 months. Raw ingestion only.

A finished window is never requested again, so pass an ``--end`` a few days before today
(AEMET's validation lag is a few days `[INF]`).
"""

import json
import os
import time
from datetime import date, timedelta
from pathlib import Path

import polars as pl
import requests

from rovellons import paths
from rovellons.ingest import era5land

API = "https://opendata.aemet.es/opendata"
PROVINCES = frozenset({"BARCELONA", "GIRONA", "LLEIDA", "TARRAGONA"})
MAX_DAYS = 15
BACKOFF = (30, 60, 120)  # seconds before retries after HTTP/estado 429 or a dropped connection
PAUSE = 1  # seconds between successful calls
TIMEOUT = 120
INVENTORY = "/api/valores/climatologicos/inventarioestaciones/todasestaciones"
DAILY = (
    "/api/valores/climatologicos/diarios/datos/fechaini/{a}T00:00:00UTC"
    "/fechafin/{b}T23:59:59UTC/todasestaciones"
)


class _Retry(Exception):
    """A transient failure; the message never contains the URL."""


def _key() -> str:
    key = os.environ.get("AEMET_API_KEY")
    if not key:
        raise SystemExit(
            "Missing AEMET_API_KEY. Fill .env from .env.example and run with "
            "`uv run --env-file .env ...`."
        )
    return key


def _send(url: str, params: dict | None) -> requests.Response:
    """GET; transient failures raise ``_Retry``, others raise without the URL (it has the key)."""
    try:
        r = requests.get(url, params=params, timeout=TIMEOUT)
    except requests.ConnectionError, requests.Timeout, requests.exceptions.ChunkedEncodingError:
        raise _Retry("connection error") from None
    except requests.RequestException as e:
        raise RuntimeError(f"AEMET request failed: {type(e).__name__}") from None
    if r.status_code == 429:
        raise _Retry("HTTP 429")
    if r.status_code >= 400:
        raise RuntimeError(f"AEMET HTTP {r.status_code}")
    return r


def _once(path: str, key: str) -> list[dict]:
    meta = _send(f"{API}{path}", {"api_key": key}).json()
    estado = meta.get("estado")
    if estado == 404:
        return []  # no data in the range
    if estado == 429:
        raise _Retry("estado 429")
    if estado != 200:
        raise RuntimeError(f"AEMET estado {estado}: {meta.get('descripcion')}")
    r = _send(meta["datos"], None)  # the data URL needs no key
    return json.loads(r.content.decode("latin-1"))


def _get(path: str) -> list[dict]:
    """The only network call: the two-step AEMET request, retrying 429 and dropped connections."""
    key = _key()
    for attempt in range(len(BACKOFF) + 1):
        try:
            rows = _once(path, key)
        except _Retry as e:
            if attempt == len(BACKOFF):
                raise RuntimeError(f"AEMET: giving up after {len(BACKOFF)} retries ({e})") from None
            time.sleep(BACKOFF[attempt])
            continue
        time.sleep(PAUSE)
        return rows
    raise AssertionError("unreachable")


def windows(start: date, end: date) -> list[tuple[date, date]]:
    """Consecutive inclusive windows of at most ``MAX_DAYS`` days, the last clipped to ``end``."""
    out = []
    a = start
    while a <= end:
        b = min(a + timedelta(days=MAX_DAYS - 1), end)
        out.append((a, b))
        a = b + timedelta(days=1)
    return out


def _atomic_json(rows: list[dict], dest: Path) -> None:
    tmp = dest.with_suffix(".part")
    tmp.write_text(json.dumps(rows, ensure_ascii=False), encoding="utf-8")
    tmp.replace(dest)


def _atomic_parquet(rows: list[dict], dest: Path) -> None:
    """All-string columns, one per key seen in ``rows`` (null where a row lacks it)."""
    keys = list(dict.fromkeys(k for r in rows for k in r))
    df = pl.DataFrame(
        {k: [r.get(k) for r in rows] for k in keys}, schema=dict.fromkeys(keys, pl.String)
    )
    tmp = dest.with_name(dest.name + ".part")
    df.write_parquet(tmp, compression="zstd")
    tmp.replace(dest)


def _migrate_json(out: Path) -> None:
    """Convert earlier ``*.json`` windows to Parquet; the JSON goes only once the Parquet exists."""
    for old in sorted(out.glob("*.json")):
        new = old.with_suffix(".parquet")
        if not new.exists():
            _atomic_parquet(json.loads(old.read_text(encoding="utf-8")), new)
        old.unlink()


def fetch_inventory() -> Path:
    """The full station inventory (all of Spain) as returned."""
    dest = paths.raw("aemet") / "stations.json"
    _atomic_json(_get(INVENTORY), dest)
    return dest


def fetch_daily(end: date) -> Path:
    """One file per window to ``daily/<start>_<end>.parquet``; finished windows are skipped."""
    out = paths.raw("aemet") / "daily"
    out.mkdir(parents=True, exist_ok=True)
    _migrate_json(out)
    for a, b in windows(era5land.START, end):
        dest = out / f"{a:%Y%m%d}_{b:%Y%m%d}.parquet"
        if dest.exists():
            continue
        # a partial window of an earlier, shorter end
        for stale in out.glob(f"{a:%Y%m%d}_*.parquet"):
            stale.unlink()
        rows = _get(DAILY.format(a=a.isoformat(), b=b.isoformat()))
        _atomic_parquet([r for r in rows if r.get("provincia") in PROVINCES], dest)
    return out


def fetch(end: date) -> Path:
    fetch_inventory()
    return fetch_daily(end)
