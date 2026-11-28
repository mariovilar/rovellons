"""GBIF occurrence downloads with a DOI (asynchronous download API).

Two queries share the same spatial predicate, the simplified Catalonia polygon
(``boundary.gbif_wkt``); the exact clip is done locally. Nothing else is filtered on the
server, so the date-precision diagnostics see every record.

Credentials come from GBIF_USER, GBIF_PWD and GBIF_EMAIL (``uv run --env-file .env``) and are
never printed or written to disk.
"""

import json
import os
import time
from datetime import UTC, datetime
from pathlib import Path

import requests

from rovellons import paths, taxa
from rovellons.ingest import boundary

API = "https://api.gbif.org/v1"
QUERIES = {
    "deliciosi": sorted(taxa.DELICIOSI_PINE.values()),
    "fungi": [taxa.FUNGI_KINGDOM_KEY],
}


def predicate(taxon_keys: list[int], wkt: str) -> dict:
    return {
        "type": "and",
        "predicates": [
            {"type": "in", "key": "TAXON_KEY", "values": [str(k) for k in taxon_keys]},
            {"type": "within", "geometry": wkt},
            {"type": "equals", "key": "HAS_COORDINATE", "value": "true"},
            {"type": "equals", "key": "HAS_GEOSPATIAL_ISSUE", "value": "false"},
            # GBIF returns occurrenceStatus DETECTED for this predicate since November 2026.
            {"type": "equals", "key": "OCCURRENCE_STATUS", "value": "PRESENT"},
        ],
    }


def _credentials() -> tuple[str, str, str]:
    missing = [v for v in ("GBIF_USER", "GBIF_PWD", "GBIF_EMAIL") if not os.environ.get(v)]
    if missing:
        raise SystemExit(
            f"Missing {', '.join(missing)}. Fill .env from .env.example and run with "
            "`uv run --env-file .env ...`."
        )
    return os.environ["GBIF_USER"], os.environ["GBIF_PWD"], os.environ["GBIF_EMAIL"]


def request(query: str) -> str:
    """Submit a SIMPLE_CSV download; return its key."""
    user, pwd, email = _credentials()
    body = {
        "creator": user,
        "notificationAddresses": [email],
        "sendNotification": True,
        "format": "SIMPLE_CSV",
        "predicate": predicate(QUERIES[query], boundary.gbif_wkt(boundary.load())),
    }
    r = requests.post(f"{API}/occurrence/download/request", json=body, auth=(user, pwd), timeout=60)
    r.raise_for_status()
    return r.text.strip()


def status(key: str) -> dict:
    r = requests.get(f"{API}/occurrence/download/{key}", timeout=60)
    r.raise_for_status()
    return r.json()


def wait(key: str, poll_s: int = 60, timeout_s: int = 6 * 3600) -> dict:
    start = time.monotonic()
    while True:
        meta = status(key)
        if meta["status"] == "SUCCEEDED":
            return meta
        if meta["status"] in {"FAILED", "KILLED", "CANCELLED", "FILE_ERASED"}:
            raise RuntimeError(f"GBIF download {key} ended with status {meta['status']}")
        if time.monotonic() - start > timeout_s:
            raise TimeoutError(f"GBIF download {key} still {meta['status']}")
        time.sleep(poll_s)


def fetch(query: str, key: str) -> Path:
    """Download the archive of a finished download and record its metadata and DOI."""
    meta = wait(key)
    dest = paths.raw("gbif") / query / key
    dest.mkdir(parents=True, exist_ok=True)
    archive = dest / f"{key}.zip"
    if not archive.exists():
        tmp = archive.with_suffix(".part")
        with requests.get(meta["downloadLink"], stream=True, timeout=600) as r:
            r.raise_for_status()
            with open(tmp, "wb") as f:
                for chunk in r.iter_content(1 << 20):
                    f.write(chunk)
        tmp.rename(archive)
    meta["retrieved"] = datetime.now(UTC).isoformat(timespec="seconds")
    (dest / "metadata.json").write_text(json.dumps(meta, indent=2))
    (paths.raw("gbif") / query / "latest.json").write_text(
        json.dumps({"key": key, "doi": meta.get("doi")}, indent=2)
    )
    return archive


def latest(query: str, key: str | None = None) -> tuple[Path, dict]:
    """Archive and metadata of a fetched download: the pinned ``key``, else the newest one."""
    root = paths.raw("gbif") / query
    if key is None:
        pointer = root / "latest.json"
        if not pointer.exists():
            raise FileNotFoundError(
                f"No GBIF download for '{query}'. Run `rovellons ingest gbif {query}`."
            )
        key = json.loads(pointer.read_text())["key"]
    elif not (root / key / f"{key}.zip").exists():
        raise FileNotFoundError(
            f"GBIF download {key} for '{query}' is not on disk. "
            f"Run `rovellons ingest gbif {query} --key {key}`."
        )
    dest = root / key
    return dest / f"{key}.zip", json.loads((dest / "metadata.json").read_text())


def dataset_titles(keys: list[str]) -> dict[str, str]:
    """Dataset titles, cached in data/raw/gbif/datasets.json."""
    cache_path = paths.raw("gbif") / "datasets.json"
    cache = json.loads(cache_path.read_text()) if cache_path.exists() else {}
    for k in keys:
        if k not in cache:
            r = requests.get(f"{API}/dataset/{k}", timeout=60)
            r.raise_for_status()
            d = r.json()
            cache[k] = {"title": d.get("title"), "license": d.get("license")}
    cache_path.write_text(json.dumps(cache, indent=2, ensure_ascii=False))
    return {k: cache[k]["title"] for k in keys}
