"""The H3 res-7 × ISO-week table: weekly weather features plus presence and background counts.

Weather features are computed per ERA5-Land grid point and reach the cells through the
cell → point map (ADR-0013). Counts use the same filters and observer rule for presences and
background, so their ratio is not biased by the counting method.
"""

import json
from datetime import UTC, date, datetime, timedelta

import polars as pl

from rovellons import grid, occurrences, paths, taxa, weather
from rovellons.ingest import boundary, era5land, gbif

COUNT_PREFIXES = ("pres", "bg", "bg_incl_lichens")


def weekly_counts(records: pl.DataFrame, prefix: str) -> pl.DataFrame:
    """Records and distinct observer-days per cell and ISO week."""
    return records.group_by("cell", "week_start").agg(
        pl.len().cast(pl.UInt32).alias(f"n_{prefix}_records"),
        pl.struct("observer", "event_day").n_unique().cast(pl.UInt32).alias(f"n_{prefix}_obsdays"),
    )


def assemble(
    cell_points: pl.DataFrame, point_weeks: pl.DataFrame, counts: dict[str, pl.DataFrame]
) -> pl.LazyFrame:
    """Every cell × every week of its grid point, with zero-filled counts.

    Rows are sorted by grid point, week and cell, so the weather features of the ≈18 cells sharing
    a point sit together: the Parquet file shrinks from 583 MB (join order) to 46 MB, same rows
    `[DATA: 2026-10-29 build]`.
    """
    lf = cell_points.lazy().select("cell", "point_id").join(point_weeks.lazy(), on="point_id")
    count_cols = []
    for prefix, c in counts.items():
        lf = lf.join(c.lazy(), on=["cell", "week_start"], how="left")
        count_cols += [f"n_{prefix}_records", f"n_{prefix}_obsdays"]
    feature_cols = [c for c in point_weeks.columns if c not in ("point_id", "week_start")]
    return lf.select(
        "cell",
        "week_start",
        "point_id",
        (pl.col("n_pres_records").fill_null(0) > 0).alias("pres"),
        *[pl.col(c).fill_null(0) for c in count_cols],
        *feature_cols,
    ).sort("point_id", "week_start", "cell")


def _clean(query: str, key: str | None, area, last_day: date):
    archive, meta = gbif.latest(query, key)
    df = occurrences.annotate(occurrences.read_simple_csv(archive), area)
    kept, log = occurrences.filter_records(df, last_day)
    return occurrences.to_cells(kept), log, meta


def build(today: date | None = None, gbif_keys: dict[str, str] | None = None) -> dict:
    """Build the table from the pinned GBIF downloads ``gbif_keys``; a query not listed uses
    its newest download."""
    today = today or date.today()
    keys = {q: (gbif_keys or {}).get(q) for q in gbif.QUERIES}
    cat = boundary.load()
    area = boundary.clip_area(cat)

    daily, weather_prov = era5land.load_daily()
    last_week = weather.last_complete_week(daily["date"].max(), today)

    # The response week must also have ended before both GBIF downloads were created.
    metas = {q: gbif.latest(q, keys[q])[1] for q in gbif.QUERIES}
    created = min(date.fromisoformat(m["created"][:10]) for m in metas.values())
    last_week = min(last_week, weather.last_complete_week(created - timedelta(days=1), created))
    last_day = last_week + timedelta(days=6)

    pres, pres_log, pres_meta = _clean("deliciosi", keys["deliciosi"], area, last_day)
    fungi, fungi_log, fungi_meta = _clean("fungi", keys["fungi"], area, last_day)
    background = fungi.filter(~pl.col("class").is_in(list(taxa.LICHENIZED_CLASSES)))

    cells = grid.universe(cat, pres["cell"].to_numpy())
    points = daily.select("point_id", "lat", "lon").unique().sort("point_id")
    cell_points = grid.cell_point_map(cells, points)
    point_weeks = weather.point_week_features(daily, weather.FIRST_WEEK, last_week)

    counts = {
        "pres": weekly_counts(pres, "pres"),
        "bg": weekly_counts(background, "bg"),
        "bg_incl_lichens": weekly_counts(fungi, "bg_incl_lichens"),
    }
    out_dir = paths.processed()
    table_path = out_dir / "h3r7_week.parquet"
    assemble(cell_points, point_weeks, counts).sink_parquet(table_path)
    cell_points.write_parquet(out_dir / "h3r7_cell_point.parquet")

    in_table = cell_points.select("cell")
    weeks = pl.date_range(weather.FIRST_WEEK, last_week, "1w", eager=True)

    def outside(records: pl.DataFrame) -> int:
        keep = records.join(in_table, on="cell", how="semi").filter(
            pl.col("week_start").is_in(weeks.to_list())
        )
        return records.height - keep.height

    manifest = {
        "created": datetime.now(UTC).isoformat(timespec="seconds"),
        "table": str(table_path.relative_to(paths.data_root())),
        "cells": len(cells),
        "weeks": len(weeks),
        "first_week": str(weather.FIRST_WEEK),
        "last_week": str(last_week),
        "gbif": {
            "deliciosi": {
                "doi": pres_meta.get("doi"),
                "key": pres_meta.get("key"),
                "filters": pres_log,
            },
            "fungi": {
                "doi": fungi_meta.get("doi"),
                "key": fungi_meta.get("key"),
                "filters": fungi_log,
            },
        },
        "background_lichenized_removed": fungi.height - background.height,
        "records_outside_table": {
            "pres": outside(pres),
            "bg": outside(background),
            "bg_incl_lichens": outside(fungi),
        },
        "weather": weather_prov,
        "max_cell_point_distance_km": round(float(cell_points["point_distance_km"].max()), 2),
    }
    (out_dir / "h3r7_week.manifest.json").write_text(json.dumps(manifest, indent=2, default=str))
    return manifest
