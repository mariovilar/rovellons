"""Validation splits of ADR-0015: frozen test seasons, spatial blocks and climate clusters.

Fold assignment uses training seasons only, so nothing about the test seasons shapes the folds.
"""

import json
from datetime import UTC, datetime

import h3
import numpy as np
import polars as pl
from sklearn.cluster import KMeans

from rovellons import paths, weather
from rovellons.ingest import era5land

TEST_SEASONS = (2023, 2024, 2025)  # weeks whose Monday falls 2023-08-01 … 2026-07-31
LAST_TRAIN_SEASON = TEST_SEASONS[0] - 1
N_FOLDS = 10
BLOCK_RESOLUTION = 5  # H3 parent of the res-7 cell, ≈253 km²
CLIMATE_MONTHS = (8, 9, 10, 11)  # monthly P and mean Tmax, August–November (Morera et al. 2024)
KMEANS_SEED = 0


def season() -> pl.Expr:
    """Season year (August–July) of the response week, from its Monday."""
    d = pl.col("week_start")
    month_before = (d.dt.month() < weather.SEASON_START_MONTH).cast(pl.Int32)
    return (d.dt.year() - month_before).alias("season")


def split() -> pl.Expr:
    """``train``, ``test`` (frozen seasons) or ``live`` (after the test seasons)."""
    s = season()
    return (
        pl.when(s <= LAST_TRAIN_SEASON)
        .then(pl.lit("train"))
        .when(s <= TEST_SEASONS[-1])
        .then(pl.lit("test"))
        .otherwise(pl.lit("live"))
        .alias("split")
    )


def blocks(cells: pl.Series, res: int = BLOCK_RESOLUTION) -> pl.Series:
    """H3 parent (uint64) of each cell."""
    parents = [h3.str_to_int(h3.cell_to_parent(h3.int_to_str(int(c)), res)) for c in cells]
    return pl.Series("block", parents, dtype=pl.UInt64)


def spatial_folds(cells: pl.Series, train: pl.DataFrame, k: int = N_FOLDS) -> pl.DataFrame:
    """Assign every block to one of ``k`` folds, balanced by training presence cell-weeks.

    Blocks go in decreasing order of presences (then of effort cell-weeks, then block id), each
    to the fold with the fewest presences so far (ties: fewest effort cell-weeks, then lowest
    fold). ``train`` holds the training cell-weeks with effort: ``cell`` and ``pres``.
    """
    cell_blocks = pl.DataFrame({"cell": cells.cast(pl.UInt64)}).with_columns(
        blocks(cells.cast(pl.UInt64))
    )
    per_block = (
        cell_blocks.join(
            train.group_by("cell").agg(
                pl.col("pres").sum().alias("pres"), pl.len().alias("effort")
            ),
            on="cell",
            how="left",
        )
        .group_by("block")
        .agg(pl.col("pres").sum(), pl.col("effort").sum())
        .sort(["pres", "effort", "block"], descending=[True, True, False])
    )
    load = np.zeros((k, 2), dtype=np.int64)  # presences, effort per fold
    fold_of = {}
    for block, pres, effort in per_block.iter_rows():
        f = min(range(k), key=lambda i: (load[i, 0], load[i, 1], i))
        fold_of[block] = f
        load[f] += (pres, effort)
    return cell_blocks.with_columns(
        pl.col("block").replace_strict(fold_of, return_dtype=pl.Int8).alias("spatial_fold")
    )


def point_climate(daily: pl.DataFrame) -> pl.DataFrame:
    """Per grid point: mean monthly P (mm) and mean Tmax (°C), August–November, training seasons."""
    monthly = (
        daily.with_columns(weather.season_year(), pl.col("date").dt.month().alias("month"))
        .filter(pl.col("month").is_in(CLIMATE_MONTHS) & (pl.col("season") <= LAST_TRAIN_SEASON))
        .group_by("point_id", "season", "month")
        .agg(pl.col("p_mm").sum().alias("p"), pl.col("tmax_c").mean().alias("tmax"))
        .group_by("point_id", "month")
        .agg(pl.col("p").mean(), pl.col("tmax").mean())
    )
    return monthly.pivot(
        on="month", index="point_id", values=["p", "tmax"], sort_columns=True
    ).sort("point_id")


def climate_clusters(climate: pl.DataFrame, k: int = N_FOLDS) -> pl.DataFrame:
    """k-means on the standardised point climatology; cluster = environmental fold."""
    x = climate.drop("point_id").to_numpy()
    z = (x - x.mean(axis=0)) / x.std(axis=0)
    labels = KMeans(n_clusters=k, n_init=20, random_state=KMEANS_SEED).fit_predict(z)
    return climate.select("point_id").with_columns(pl.Series("env_fold", labels, dtype=pl.Int8))


def clim_tmax() -> pl.Expr:
    """Mean of the August–November monthly mean Tmax (ADR-0016), from ``point_climate``."""
    months = [f"tmax_{m}" for m in CLIMATE_MONTHS]
    return pl.mean_horizontal(months).alias("clim_tmax")


def effort_rows(table: pl.LazyFrame) -> pl.LazyFrame:
    """Cell-weeks with fungal effort, the rows of the main model (ADR-0015)."""
    return table.filter(pl.col("n_bg_obsdays") > 0).with_columns(season(), split())


def build() -> dict:
    out_dir = paths.processed()
    table = pl.scan_parquet(out_dir / "h3r7_week.parquet")
    cell_points = pl.read_parquet(out_dir / "h3r7_cell_point.parquet")
    train = effort_rows(table).filter(pl.col("split") == "train").select("cell", "pres").collect()
    daily, _ = era5land.load_daily()
    climate = point_climate(daily)
    folds = (
        spatial_folds(cell_points["cell"], train)
        .join(cell_points.select("cell", "point_id"), on="cell")
        .join(climate_clusters(climate), on="point_id")
        .join(climate.select("point_id", clim_tmax()), on="point_id")
        .select("cell", "point_id", "block", "spatial_fold", "env_fold", "clim_tmax")
        .sort("cell")
    )
    if folds.height != cell_points.height:
        raise ValueError("some cells have no fold (point without climatology?)")
    folds.write_parquet(out_dir / "h3r7_folds.parquet")

    per_fold = {}
    for name in ("spatial_fold", "env_fold"):
        summary = (
            train.join(folds.select("cell", name), on="cell")
            .group_by(name)
            .agg(pl.col("pres").sum().alias("pres"), pl.len().alias("effort_cell_weeks"))
            .sort(name)
        )
        per_fold[name] = summary.to_dicts()
    manifest = {
        "created": datetime.now(UTC).isoformat(timespec="seconds"),
        "test_seasons": list(TEST_SEASONS),
        "last_train_season": LAST_TRAIN_SEASON,
        "block_resolution": BLOCK_RESOLUTION,
        "train_presence_cell_weeks": int(train["pres"].sum()),
        "train_effort_cell_weeks": train.height,
        "per_fold_train": per_fold,
    }
    (out_dir / "h3r7_folds.manifest.json").write_text(json.dumps(manifest, indent=2))
    return manifest
