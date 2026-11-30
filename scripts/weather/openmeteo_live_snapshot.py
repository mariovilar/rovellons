#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.12"
# dependencies = []
# ///
"""Record what Open-Meteo's live API serves now, for ADR-0024's "live against archive" check.

ADR-0024 (Proposed) was checked against Open-Meteo's archive of IFS HRES 9 km. The tail would be
read from the live forecast API on publication days, and the two need not be equal [INF]. This
script asks the live API (``api.open-meteo.com/v1/forecast``, ``models=ecmwf_ifs``) for the hourly
2 m temperature of the last ``PAST_DAYS`` days at the check's points, at their ERA5-Land heights,
and stores the response untouched with the time it was fetched. A later comparison reads these
snapshots and the archive for the same days.

Usage: ./scripts/weather/openmeteo_live_snapshot.py POINTS_CSV OUT_DIR

POINTS_CSV is ``points.csv`` from ``openmeteo_tail.py`` (pt, lat, lon, elev_era5land_m). Writes
``OUT_DIR/snapshot_<UTC time>.json``. One request for all points (CC BY 4.0, non-commercial
free tier).
"""

import csv
import json
import sys
import urllib.parse
import urllib.request
from datetime import UTC, datetime
from pathlib import Path

LIVE = "https://api.open-meteo.com/v1/forecast"
MODEL = "ecmwf_ifs"
PAST_DAYS = 7


def main() -> None:
    points, out = Path(sys.argv[1]), Path(sys.argv[2])
    with points.open() as f:
        rows = list(csv.DictReader(f))
    params = {
        "latitude": ",".join(r["lat"] for r in rows),
        "longitude": ",".join(r["lon"] for r in rows),
        "elevation": ",".join(f"{float(r['elev_era5land_m']):.0f}" for r in rows),
        "hourly": "temperature_2m",
        "models": MODEL,
        "past_days": PAST_DAYS,
        "forecast_days": 1,
        "timezone": "GMT",
    }
    fetched = datetime.now(UTC)
    url = f"{LIVE}?{urllib.parse.urlencode(params, safe=',')}"
    with urllib.request.urlopen(url, timeout=120) as r:
        body = json.load(r)
    body = body if isinstance(body, list) else [body]
    if len(body) != len(rows):
        raise RuntimeError(f"expected {len(rows)} locations, got {len(body)}")
    out.mkdir(parents=True, exist_ok=True)
    path = out / f"snapshot_{fetched:%Y%m%dT%H%M%SZ}.json"
    record = {
        "fetched_at": fetched.isoformat(),
        "endpoint": LIVE,
        "params": params,
        "points": rows,
        "response": body,
    }
    path.write_text(json.dumps(record) + "\n")
    times = body[0]["hourly"]["time"]
    print(f"{path}: {len(rows)} points, {times[0]} to {times[-1]}")


if __name__ == "__main__":
    main()
