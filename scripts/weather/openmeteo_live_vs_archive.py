#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.12"
# dependencies = ["pandas"]
# ///
"""Does Open-Meteo's live API serve what its archive later holds? ADR-0024's "live against archive".

ADR-0024 measured IFS HRES 9 km errors on the archive API (``archive-api.open-meteo.com``,
``models=ecmwf_ifs``); the tail would be read from the live API on publication days. This script
reads the snapshots of ``openmeteo_live_snapshot.py``, asks the archive for the same points,
heights and days, reduces both to UTC-day Tmax and Tmin (24 hourly values, as ERA5-Land), and
reports their differences per snapshot and per day's age at fetch time (1 = the day before the
fetch). Only complete days in the past at fetch time are compared.

Usage: ./scripts/weather/openmeteo_live_vs_archive.py SNAPSHOT_DIR
"""

import json
import sys
import time
import urllib.parse
import urllib.request
from datetime import datetime
from pathlib import Path

import pandas as pd

ARCHIVE = "https://archive-api.open-meteo.com/v1/archive"


def daily(resp: list, pts: list[int]) -> pd.DataFrame:
    rows = []
    for pt, r in zip(pts, resp, strict=True):
        h = r["hourly"]
        key = next(k for k in h if k.startswith("temperature_2m"))
        s = pd.Series(h[key], index=pd.to_datetime(h["time"]), dtype="float64").dropna()
        d = s.groupby(s.index.normalize()).agg(["max", "min", "count"])
        for day, v in d[d["count"] == 24].iterrows():
            rows.append((pt, day, v["max"], v["min"]))
    return pd.DataFrame(rows, columns=["pt", "day", "tmax", "tmin"])


def archive(params: dict, start: str, end: str) -> list:
    p = {k: v for k, v in params.items() if k not in ("past_days", "forecast_days")}
    p |= {"start_date": start, "end_date": end}
    url = f"{ARCHIVE}?{urllib.parse.urlencode(p, safe=',')}"
    for attempt in range(4):
        try:
            with urllib.request.urlopen(url, timeout=120) as r:
                out = json.load(r)
            return out if isinstance(out, list) else [out]
        except Exception as e:  # noqa: BLE001
            print("retry", attempt, e, file=sys.stderr)
            time.sleep(10 * (attempt + 1))
    raise RuntimeError("Open-Meteo archive request failed")


def main() -> None:
    frames = []
    for path in sorted(Path(sys.argv[1]).glob("snapshot_*.json")):
        snap = json.loads(path.read_text())
        fetched = datetime.fromisoformat(snap["fetched_at"])
        today = pd.Timestamp(fetched.date())
        pts = [int(r["pt"]) for r in snap["points"]]
        live = daily(snap["response"], pts)
        live = live[live["day"] < today]
        start, end = live["day"].min(), live["day"].max()
        arch = daily(archive(snap["params"], f"{start:%Y-%m-%d}", f"{end:%Y-%m-%d}"), pts)
        m = live.merge(arch, on=["pt", "day"], suffixes=("_live", "_arch"))
        m["snapshot"] = path.stem.removeprefix("snapshot_")
        m["age_d"] = (today - m["day"]).dt.days
        frames.append(m)
        print(f"{path.name}: live days {start:%Y-%m-%d} to {end:%Y-%m-%d}, "
              f"{len(live)} live point-days, {len(arch)} archive point-days, {len(m)} paired")
        time.sleep(2)
    m = pd.concat(frames)
    for v in ("tmax", "tmin"):
        m[f"d_{v}"] = m[f"{v}_live"] - m[f"{v}_arch"]

    def summary(g: pd.DataFrame) -> pd.Series:
        out = {"n": len(g)}
        for v in ("tmax", "tmin"):
            d = g[f"d_{v}"]
            out |= {
                f"{v}_bias": d.mean(),
                f"{v}_mae": d.abs().mean(),
                f"{v}_max": d.abs().max(),
                f"{v}_exact%": 100 * (d.abs() < 0.05).mean(),
            }
        return pd.Series(out)

    pd.set_option("display.width", 200, "display.precision", 2)
    print("\nBy snapshot (K):")
    print(m.groupby("snapshot").apply(summary, include_groups=False))
    print("\nBy day's age at fetch (K):")
    print(m.groupby("age_d").apply(summary, include_groups=False))
    print("\nAll (K):")
    print(summary(m).to_string())


if __name__ == "__main__":
    main()
