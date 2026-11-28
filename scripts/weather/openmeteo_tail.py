#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.12"
# dependencies = ["xarray", "netcdf4", "numpy", "pandas", "polars", "pyarrow"]
# ///
"""Can Open-Meteo fill the last days of M2's temperature that ERA5-Land publishes late?

Exploratory check for ADR-0024 (Proposed). It compares daily Tmax/Tmin from Open-Meteo sources
with our ERA5-Land (Earth Data Hub) at 30 ERA5-Land land points serving the study cells, autumns
(September-November) 2024 and 2025, and measures the error of M2's 14-day inputs when their last
k days come from Open-Meteo.

Daily Tmax/Tmin are the max/min of the 24 hourly 2 m temperatures of a UTC day, as for ERA5-Land
([ADR-0013]). Every source is read at the ERA5-Land grid-cell height (Open-Meteo returns it for
``models=era5_land&elevation=nan``). The "corr" rows subtract a per-point offset fitted on 2024
from the 2025 values.

Usage: ROVELLONS_DATA=/path/to/data ./scripts/weather/openmeteo_tail.py OUT_DIR

Reads ``raw/era5land/edh_t2m_daily.nc`` and ``processed/h3r7_cell_point.parquet`` under the data
root (read only); writes ``daily.parquet``, ``points.csv``, ``daily_summary.csv`` and
``window_summary.csv`` to OUT_DIR. About 2,000 weighted Open-Meteo calls (free tier: < 10,000 a
day, non-commercial, CC BY 4.0).
"""

import json
import os
import sys
import time
import urllib.parse
import urllib.request
from pathlib import Path

import numpy as np
import pandas as pd
import polars as pl
import xarray as xr

DATA = Path(os.environ["ROVELLONS_DATA"])
OUT = Path(sys.argv[1])
N_POINTS = 30
SEED = 0
PERIODS = [("2024-09-01", "2024-11-30"), ("2025-09-01", "2025-11-30")]
ARCHIVE = "https://archive-api.open-meteo.com/v1/archive"
HISTFC = "https://historical-forecast-api.open-meteo.com/v1/forecast"
SOURCES = {  # name: (endpoint, Open-Meteo model)
    "om_era5_land": (ARCHIVE, "era5_land"),
    "ifs_9km": (ARCHIVE, "ecmwf_ifs"),
    "best_match": (HISTFC, "best_match"),
    "ifs_025": (HISTFC, "ecmwf_ifs025"),
    "arome_hd": (HISTFC, "meteofrance_arome_france_hd"),
    "icon": (HISTFC, "icon_seamless"),
}
KELVIN = 273.15


def get(url: str, params: dict) -> list:
    q = urllib.parse.urlencode(params, safe=",")
    for attempt in range(4):
        try:
            with urllib.request.urlopen(f"{url}?{q}", timeout=120) as r:
                out = json.load(r)
            return out if isinstance(out, list) else [out]
        except Exception as e:  # noqa: BLE001
            print("retry", attempt, e, file=sys.stderr)
            time.sleep(10 * (attempt + 1))
    raise RuntimeError(f"Open-Meteo request failed: {url}")


def sample_points() -> list[tuple[float, float]]:
    edh = xr.open_dataset(DATA / "raw/era5land/edh_t2m_daily.nc")
    land = edh["tmax"].isel(valid_time=0).notnull()
    cp = pl.read_parquet(DATA / "processed/h3r7_cell_point.parquet")
    pts = (
        cp.select(
            (pl.col("cell_lat") * 10).round() / 10,
            (pl.col("cell_lon") * 10).round() / 10,
        )
        .unique()
        .sort(["cell_lat", "cell_lon"])
        .rows()
    )
    pts = [
        p
        for p in pts
        if bool(land.sel(latitude=p[0], longitude=p[1], method="nearest"))
    ]
    rng = np.random.default_rng(SEED)
    return [pts[i] for i in sorted(rng.choice(len(pts), N_POINTS, replace=False))]


def fetch(pts: list[tuple[float, float]]) -> tuple[pd.DataFrame, list[float]]:
    lats = ",".join(f"{p[0]:.1f}" for p in pts)
    lons = ",".join(f"{p[1]:.1f}" for p in pts)
    meta = get(
        ARCHIVE,
        {
            "latitude": lats,
            "longitude": lons,
            "start_date": "2025-01-01",
            "end_date": "2025-01-01",
            "daily": "temperature_2m_max",
            "models": "era5_land",
            "elevation": ",".join(["nan"] * len(pts)),
            "timezone": "GMT",
        },
    )
    elev = [m["elevation"] for m in meta]
    rows = []
    for name, (url, model) in SOURCES.items():
        for start, end in PERIODS:
            res = get(
                url,
                {
                    "latitude": lats,
                    "longitude": lons,
                    "start_date": start,
                    "end_date": end,
                    "hourly": "temperature_2m",
                    "models": model,
                    "timezone": "GMT",
                    "elevation": ",".join(f"{e:.0f}" for e in elev),
                },
            )
            for i, r in enumerate(res):
                h = r["hourly"]
                key = next(k for k in h if k.startswith("temperature_2m"))
                s = pd.Series(h[key], index=pd.to_datetime(h["time"]), dtype="float64")
                d = s.groupby(s.index.normalize()).agg(["max", "min", "count"])
                for day, v in d[d["count"] == 24].iterrows():
                    rows.append((name, i, day, v["max"], v["min"]))
            time.sleep(2)
    return pd.DataFrame(rows, columns=["source", "pt", "day", "tmax", "tmin"]), elev


def reference(pts: list[tuple[float, float]]) -> pd.DataFrame:
    edh = xr.open_dataset(DATA / "raw/era5land/edh_t2m_daily.nc")
    out = []
    for i, p in enumerate(pts):
        sub = edh.sel(latitude=p[0], longitude=p[1], method="nearest")[["tmax", "tmin"]]
        sub = (
            sub.to_dataframe()[["tmax", "tmin"]]
            .reset_index()
            .rename(columns={"valid_time": "day"})
        )
        sub[["tmax", "tmin"]] -= KELVIN  # the Earth Data Hub file stores kelvin
        sub["pt"] = i
        out.append(sub)
    return pd.concat(out)


def offsets(g: pd.DataFrame, var: str) -> pd.Series:
    y = g[g["year"] == 2024]
    return (y[f"{var}_om"] - y[f"{var}_edh"]).groupby(y["pt"]).mean()


def daily_summary(m: pd.DataFrame) -> pd.DataFrame:
    rows = []
    for src, g in m.groupby("source"):
        for var in ("tmax", "tmin"):
            d = g[f"{var}_om"] - g[f"{var}_edh"]
            pb = d.groupby(g["pt"]).mean()
            t = g[g["year"] == 2025]
            dt = t[f"{var}_om"] - t[f"{var}_edh"]
            dc = dt - t["pt"].map(offsets(g, var))
            rows.append(
                {
                    "source": src,
                    "var": var,
                    "n": len(d),
                    "bias": d.mean(),
                    "mae": d.abs().mean(),
                    "point_bias_min": pb.min(),
                    "point_bias_max": pb.max(),
                    "mae_2025_raw": dt.abs().mean(),
                    "mae_2025_corr": dc.abs().mean(),
                }
            )
    return pd.DataFrame(rows)


def window_summary(m: pd.DataFrame) -> pd.DataFrame:
    rows = []
    for src, g in m.groupby("source"):
        off = {v: offsets(g, v) for v in ("tmax", "tmin")}
        for pt, gp in g[g["year"] == 2025].groupby("pt"):
            gp = gp.sort_values("day").reset_index(drop=True)
            for kind in ("raw", "corr"):
                o = {
                    v: gp[f"{v}_om"] - (off[v][pt] if kind == "corr" else 0.0)
                    for v in ("tmax", "tmin")
                }
                for k in (2, 4, 6):
                    for j in range(14, len(gp) + 1):
                        base, mix = {}, {}
                        for v in ("tmax", "tmin"):
                            e = gp[f"{v}_edh"]
                            base[v] = e.iloc[j - 14 : j].mean()
                            mix[v] = (
                                e.iloc[j - 14 : j - k].sum()
                                + o[v].iloc[j - k : j].sum()
                            ) / 14
                        rows.append(
                            (
                                src,
                                kind,
                                k,
                                mix["tmax"] - base["tmax"],
                                mix["tmin"] - base["tmin"],
                                (mix["tmax"] - mix["tmin"])
                                - (base["tmax"] - base["tmin"]),
                                (mix["tmax"] + mix["tmin"]) / 2
                                - (base["tmax"] + base["tmin"]) / 2,
                            )
                        )
    w = pd.DataFrame(
        rows, columns=["source", "kind", "k", "tmax", "tmin", "range", "mean"]
    )
    agg = {}
    for c in ("tmax", "tmin", "range", "mean"):
        agg[f"{c}_mae"] = (c, lambda x: x.abs().mean())
        agg[f"{c}_p95"] = (c, lambda x: x.abs().quantile(0.95))
    return w.groupby(["source", "kind", "k"]).agg(**agg).reset_index()


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    pts = sample_points()
    om, elev = fetch(pts)
    m = om.merge(reference(pts), on=["pt", "day"], suffixes=("_om", "_edh"))
    m["year"] = m["day"].dt.year
    m.to_parquet(OUT / "daily.parquet")
    pd.DataFrame(
        {
            "pt": range(len(pts)),
            "lat": [p[0] for p in pts],
            "lon": [p[1] for p in pts],
            "elev_era5land_m": elev,
        }
    ).to_csv(OUT / "points.csv", index=False)
    s1, s2 = daily_summary(m), window_summary(m)
    s1.to_csv(OUT / "daily_summary.csv", index=False)
    s2.to_csv(OUT / "window_summary.csv", index=False)
    pd.set_option("display.width", 220)
    print(f"points {len(pts)}, elevation {min(elev):.0f}-{max(elev):.0f} m")
    print(s1.round(2).to_string(index=False))
    print()
    print(s2.round(2).to_string(index=False))


if __name__ == "__main__":
    main()
