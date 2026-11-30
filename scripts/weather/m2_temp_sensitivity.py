"""How much do Open-Meteo's tail errors move M2's forecast? Check for ADR-0024 (Proposed).

The frozen M2 is evaluated on its real inputs, then again with ``tmax_14d`` and ``tmin_14d``
shifted by errors that Open-Meteo IFS 9 km actually made when it filled the last k of the 14
days (k = 1..4, ``K_MAX = 4``). The errors are joint (Tmax, Tmin) pairs from season 2025, after
per-point offsets fitted on 2024, from the output of ``scripts/weather/openmeteo_tail.py``.

Rows:
- ``reference``: the 200 reference rows of ``pipeline/frozen/m2/reference.json`` (all months);
- ``autumn``: every frozen forest cell (share >= 0.10), weeks starting 1 September-30 November
  of seasons 2023, 2024 and 2025 (after training, the weeks the map is read most).

Each row gets ``DRAWS`` error pairs drawn at random. Reported: |change of logit p| (mean, p95,
max), the share of draws whose band (``bands.json``, on round(p*1e4)) changes, and the share
whose Tmax or Tmin push (``forecast.pushes``) changes, autumn rows only.

Usage (repository root, read only on the data root):
    ROVELLONS_DATA=/path env -u VIRTUAL_ENV uv run --project pipeline \\
        python scripts/weather/m2_temp_sensitivity.py OPENMETEO_TAIL_OUT OUT_DIR
"""

import json
import sys
from datetime import date
from pathlib import Path

import numpy as np
import pandas as pd
import polars as pl
from rovellons import forecast, frozen, models, update

TAIL = Path(sys.argv[1])
OUT = Path(sys.argv[2])
SOURCE = "ifs_9km"
KS = (1, 2, 3, 4)
DRAWS = 20
SEED = 0
SEASONS = (2023, 2024, 2025)


def error_pairs() -> pd.DataFrame:
    """(k, d_tmax, d_tmin): error of the 14-day means when their last k days come from SOURCE."""
    m = pd.DataFrame(pl.read_parquet(TAIL / "daily.parquet").to_dict(as_series=False))
    g = m[m["source"] == SOURCE]
    y24 = g[g["year"] == 2024]
    off = {
        v: (y24[f"{v}_om"] - y24[f"{v}_edh"]).groupby(y24["pt"]).mean()
        for v in ("tmax", "tmin")
    }
    rows = []
    for pt, gp in g[g["year"] == 2025].groupby("pt"):
        gp = gp.sort_values("day")
        e = {
            v: (gp[f"{v}_om"] - off[v][pt] - gp[f"{v}_edh"]).to_numpy()
            for v in ("tmax", "tmin")
        }
        for k in KS:
            for j in range(14, len(gp) + 1):
                rows.append(
                    (
                        k,
                        e["tmax"][j - k : j].sum() / 14,
                        e["tmin"][j - k : j].sum() / 14,
                    )
                )
    return pd.DataFrame(rows, columns=["k", "d_tmax", "d_tmin"])


def band(p: np.ndarray, thresholds: list[int]) -> np.ndarray:
    return (np.rint(p * 1e4)[:, None] >= np.array(thresholds)[None, :]).sum(axis=1)


def logit(p: np.ndarray) -> np.ndarray:
    return np.log(p / (1 - p))


def predict(model, x: np.ndarray) -> np.ndarray:
    return model.gam.predict_proba(x)


def autumn_rows() -> pl.DataFrame:
    forest = frozen.forest_cells()["cell"]
    parts = []
    for s in SEASONS:
        first = date(s, 9, 1)
        first = date.fromordinal(first.toordinal() + (7 - first.isoweekday() + 1) % 7)
        last = date(s, 11, 30)
        last = date.fromordinal(last.toordinal() - (last.isoweekday() - 1))
        parts.append(
            forecast.rows(first, last).filter(pl.col("cell").is_in(forest.implode()))
        )
    return pl.concat(parts)


def run(
    name: str, x: np.ndarray, model, pairs: pd.DataFrame, rows: pl.DataFrame | None
):
    rng = np.random.default_rng(SEED)
    thresholds = frozen.bands()
    p0 = predict(model, x)
    b0 = band(p0, thresholds)
    base = None
    if rows is not None:
        baseline = pl.read_parquet(update._baseline_path())
        r0 = forecast.predict(rows, model)
        base = forecast.pushes(r0, baseline)["push"].to_numpy()
    out = []
    for k in KS:
        pk = pairs[pairs["k"] == k][["d_tmax", "d_tmin"]].to_numpy()
        dl, db, dpush = [], [], []
        for _ in range(DRAWS):
            d = pk[rng.integers(len(pk), size=len(x))]
            x1 = x.copy()
            x1[:, 0] += d[:, 0]
            x1[:, 1] += d[:, 1]
            p1 = predict(model, x1)
            dl.append(np.abs(logit(p1) - logit(p0)))
            db.append(band(p1, thresholds) != b0)
            if rows is not None:
                r1 = rows.with_columns(
                    pl.Series("tmax_14d", x1[:, 0]), pl.Series("tmin_14d", x1[:, 1])
                )
                push1 = forecast.pushes(forecast.predict(r1, model), baseline)[
                    "push"
                ].to_numpy()
                # push = sum (s_k + 1) 3^k over (rain, october, tmax, tmin): digits 2 and 3
                dpush.append((push1 // 9) != (base // 9))
        dl, db = np.concatenate(dl), np.concatenate(db)
        rec = {
            "rows": name,
            "n_rows": len(x),
            "k": k,
            "dlogit_mean": dl.mean(),
            "dlogit_p95": np.quantile(dl, 0.95),
            "dlogit_max": dl.max(),
            "band_changed": db.mean(),
        }
        if dpush:
            rec["temp_push_changed"] = np.concatenate(dpush).mean()
        out.append(rec)
        print(rec, flush=True)
    return out


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    model = frozen.load()
    pairs = error_pairs()
    summary = pairs.groupby("k").agg(
        n=("d_tmax", "size"),
        tmax_mae=("d_tmax", lambda s: s.abs().mean()),
        tmin_mae=("d_tmin", lambda s: s.abs().mean()),
    )
    summary["range_p95"] = (
        (pairs["d_tmax"] - pairs["d_tmin"]).abs().groupby(pairs["k"]).quantile(0.95)
    )
    print(summary)
    ref = json.loads((frozen.frozen_dir() / "reference.json").read_text())
    xr = np.array([r["x"] for r in ref["rows"]], dtype=float)
    rows = autumn_rows()
    xa = models.features(rows, model.smooth)
    res = run("reference", xr, model, pairs, None) + run(
        "autumn", xa, model, pairs, rows
    )
    df = pd.DataFrame(res)
    df.to_csv(OUT / "m2_sensitivity.csv", index=False)
    summary.to_csv(OUT / "error_pairs_summary.csv")
    p0 = predict(model, xa)
    print(
        "autumn rows",
        len(xa),
        "band shares",
        np.bincount(band(p0, frozen.bands())) / len(xa),
    )
    print(df.round(4).to_string(index=False))


if __name__ == "__main__":
    main()
