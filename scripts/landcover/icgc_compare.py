"""ADR-0025's checks before acceptance: the CORINE and ICGC forest masks, side by side.

Reads the frozen cells (``pipeline/frozen/m2/cells.json``: CORINE 2018 forest share), the ICGC
counts of ``icgc_forest.py`` and the weekly table (read only), and reports:

- forest cells (share >= ``FOREST_MIN_SHARE``) under CORINE and under the ICGC 2024 map, with
  classes 221 + 225 (ADR-0025) and with 221 alone: kept, gained, lost;
- the same for the hybrid share (``f_hyb``): the ICGC map covers Catalonia only, so a border cell
  takes ICGC forest inside the map's coverage plus CORINE's share times the uncovered part;
- forest cells and training presences inside the hybrid mask at other thresholds;
- rovellon presences (cell-weeks with ``n_pres_obsdays > 0`` and their observer-days) in the
  training seasons (<= 2022) and after, that fall in forest cells under each mask, and those the
  ICGC mask would drop;
- recent burns (class 231) in cells that CORINE counts as forest.

Usage (repository root):
    ROVELLONS_DATA=/path env -u VIRTUAL_ENV uv run --project pipeline \\
        python scripts/landcover/icgc_compare.py ICGC_DIR OUT_DIR
"""

import json
import sys
from pathlib import Path

import h3
import numpy as np
import polars as pl
from rovellons import frozen, paths, splits

PIXEL_M2 = 400


def masks(icgc_dir: Path) -> pl.DataFrame:
    cells = frozen.cells().select(
        "cell", "h3", pl.col("forest_share").alias("share_corine")
    )
    counts = pl.read_parquet(icgc_dir / "h3r7_icgc2024.parquet")
    t = cells.join(counts, on="cell", how="left").fill_null(0)
    area = np.array([h3.cell_area(c, "m^2") for c in t["h3"]])
    share = lambda n: pl.Series(np.minimum(1.0, n.to_numpy() * PIXEL_M2 / area))
    t = t.with_columns(
        share(t["n221"] + t["n225"]).alias("share_icgc"),
        share(t["n221"]).alias("share_icgc221"),
        share(t["n231"]).alias("share_burnt"),
        share(t["n_any"]).alias("coverage"),
    )
    t = t.with_columns(
        (pl.col("share_icgc") + (1 - pl.col("coverage")) * pl.col("share_corine"))
        .clip(upper_bound=1.0)
        .alias("share_hyb")
    )
    m = frozen.FOREST_MIN_SHARE
    return t.with_columns(
        (pl.col("share_corine") >= m).alias("f_corine"),
        (pl.col("share_icgc") >= m).alias("f_icgc"),
        (pl.col("share_icgc221") >= m).alias("f_icgc221"),
        (pl.col("share_hyb") >= m).alias("f_hyb"),
    )


def presences(t: pl.DataFrame) -> pl.DataFrame:
    weeks = (
        pl.scan_parquet(paths.processed() / "h3r7_week.parquet")
        .filter(pl.col("n_pres_obsdays") > 0)
        .select("cell", "week_start", "n_pres_obsdays")
        .with_columns(splits.season())
        .with_columns(
            pl.when(pl.col("season") <= frozen.SEASONS_MAX)
            .then(pl.lit("train"))
            .otherwise(pl.lit("after"))
            .alias("part")
        )
        .collect()
    )
    return weeks.join(
        t.select("cell", "share_hyb", "f_corine", "f_icgc", "f_icgc221", "f_hyb"),
        on="cell",
        how="left",
    )


def main() -> None:
    icgc_dir, out = Path(sys.argv[1]), Path(sys.argv[2])
    out.mkdir(parents=True, exist_ok=True)
    t = masks(icgc_dir)
    report: dict = {"cells": t.height}
    cov = t["coverage"].to_numpy()
    report["coverage"] = {
        "cells_ge_0.95": int((cov >= 0.95).sum()),
        "cells_0.5_0.95": int(((cov >= 0.5) & (cov < 0.95)).sum()),
        "cells_lt_0.5": int((cov < 0.5).sum()),
    }
    for name in ("f_icgc", "f_icgc221", "f_hyb"):
        report[name] = {
            "forest_corine": int(t["f_corine"].sum()),
            "forest_icgc": int(t[name].sum()),
            "kept": int((t["f_corine"] & t[name]).sum()),
            "gained": int((~t["f_corine"] & t[name]).sum()),
            "lost": int((t["f_corine"] & ~t[name]).sum()),
        }
    corr = np.corrcoef(t["share_corine"].to_numpy(), t["share_icgc"].to_numpy())[0, 1]
    report["share_corr_corine_icgc"] = float(corr)
    report["share_median"] = {
        "corine_in_corine_forest": float(t.filter("f_corine")["share_corine"].median()),
        "icgc_in_corine_forest": float(t.filter("f_corine")["share_icgc"].median()),
    }
    burnt = t.filter(pl.col("f_corine") & (pl.col("share_burnt") > 0))
    report["burnt_in_corine_forest"] = {
        "cells_with_any_231": burnt.height,
        "cells_231_share_ge_0.10": int((burnt["share_burnt"] >= 0.10).sum()),
        "max_231_share": float(t["share_burnt"].max()),
    }
    p = presences(t)
    pres = {}
    for part in ("train", "after"):
        q = p.filter(pl.col("part") == part)
        row = {"cell_weeks": q.height, "obsdays": int(q["n_pres_obsdays"].sum())}
        for name in ("f_corine", "f_icgc", "f_icgc221", "f_hyb"):
            inside = q.filter(pl.col(name))
            row[name] = {
                "cell_weeks": inside.height,
                "obsdays": int(inside["n_pres_obsdays"].sum()),
            }
        for name in ("f_icgc", "f_hyb"):
            dropped = q.filter(pl.col("f_corine") & ~pl.col(name))
            added = q.filter(~pl.col("f_corine") & pl.col(name))
            row[f"dropped_by_{name}"] = {
                "cell_weeks": dropped.height,
                "obsdays": int(dropped["n_pres_obsdays"].sum()),
                "cells": sorted(
                    h3.int_to_str(int(c)) for c in dropped["cell"].unique()
                ),
            }
            row[f"added_by_{name}"] = {
                "cell_weeks": added.height,
                "obsdays": int(added["n_pres_obsdays"].sum()),
                "cells": added["cell"].n_unique(),
            }
        pres[part] = row
    report["presences"] = pres
    train = p.filter(pl.col("part") == "train")
    report["hyb_thresholds"] = {
        str(th): {
            "forest_cells": int((t["share_hyb"] >= th).sum()),
            "train_cell_weeks_inside": int((train["share_hyb"] >= th).sum()),
        }
        for th in (0.05, 0.075, 0.10, 0.15)
    }
    t.select(
        "cell",
        "share_corine",
        "share_icgc",
        "share_icgc221",
        "share_burnt",
        "coverage",
        "share_hyb",
        "f_corine",
        "f_icgc",
        "f_icgc221",
        "f_hyb",
    ).write_parquet(out / "mask_compare.parquet")
    (out / "mask_compare.json").write_text(json.dumps(report, indent=2) + "\n")
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
