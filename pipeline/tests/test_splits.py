"""Validation splits (ADR-0015): seasons, spatial blocks, climate clusters."""

from datetime import date

import numpy as np
import polars as pl

from rovellons import grid, splits


def test_season_and_split_use_the_monday():
    weeks = [date(2023, 7, 31), date(2023, 8, 7), date(2026, 7, 27), date(2026, 8, 3)]
    out = pl.DataFrame({"week_start": weeks}).select(splits.season(), splits.split())
    assert out["season"].to_list() == [2022, 2023, 2025, 2026]
    assert out["split"].to_list() == ["train", "test", "test", "live"]


# Six spots ≥ 40 km apart (different res-5 blocks) and a second cell next to the first.
SPOTS = [(41.6, 0.8), (41.6, 1.5), (41.6, 2.2), (42.1, 0.8), (42.1, 1.5), (42.1, 2.2)]


def _cells():
    lat = np.array([s[0] for s in SPOTS] + [41.6])
    lon = np.array([s[1] for s in SPOTS] + [0.83])
    return pl.Series("cell", grid.cells_for_points(lat, lon), dtype=pl.UInt64)


def test_spatial_folds_balance_presences_and_keep_blocks_whole():
    cells = _cells()
    assert splits.blocks(cells[[0, 6]]).n_unique() == 1  # same res-5 block
    assert splits.blocks(cells[:6]).n_unique() == 6
    # presence cell-weeks per spot: 5, 3, 3, 1, 0, 0; effort cell-weeks: 9, 8, 4, 2, 6, 1
    rows = []
    for i, (pres, effort) in enumerate([(5, 9), (3, 8), (3, 4), (1, 2), (0, 6), (0, 1)]):
        rows += [(cells[i], j < pres) for j in range(effort)]
    rows.append((cells[6], True))  # the neighbour cell adds a presence to block 0
    train = pl.DataFrame(rows, schema={"cell": pl.UInt64, "pres": pl.Boolean}, orient="row")
    out = splits.spatial_folds(cells, train, k=3)
    fold = dict(zip(out["cell"].to_list(), out["spatial_fold"].to_list(), strict=True))
    # Blocks as (presences, effort): B0 (6, 10) → f0; s1 (3, 8) → f1; s2 (3, 4) → f2;
    # s3 (1, 2) → f2, tie on 3 presences broken by effort 4 < 8; s4 and s5 → f1 (3 < 4 presences).
    assert [fold[c] for c in cells.to_list()] == [0, 1, 2, 2, 1, 1, 0]


def _daily(points, start, end, p, tmax):
    days = pl.date_range(start, end, "1d", eager=True)
    return pl.DataFrame(
        {
            "point_id": np.repeat(points, len(days)),
            "date": np.tile(days.to_numpy(), len(points)),
            "p_mm": float(p),
            "tmax_c": float(tmax),
        }
    )


def test_point_climate_uses_training_seasons_aug_to_nov():
    train = _daily([1], date(2021, 8, 1), date(2022, 12, 31), p=1.0, tmax=20.0)
    test = _daily([1], date(2023, 8, 1), date(2023, 11, 30), p=100.0, tmax=40.0)  # season 2023
    out = splits.point_climate(pl.concat([train, test]))
    assert out.columns == [
        "point_id",
        "p_8",
        "p_9",
        "p_10",
        "p_11",
        "tmax_8",
        "tmax_9",
        "tmax_10",
        "tmax_11",
    ]
    row = out.row(0, named=True)
    assert (row["p_8"], row["p_9"], row["p_10"], row["p_11"]) == (31.0, 30.0, 31.0, 30.0)
    assert row["tmax_10"] == 20.0


def test_climate_clusters_separate_distinct_climates():
    wet = _daily([1, 2, 3], date(2020, 8, 1), date(2020, 11, 30), p=5.0, tmax=15.0)
    dry = _daily([4, 5, 6], date(2020, 8, 1), date(2020, 11, 30), p=0.5, tmax=28.0)
    jitter = pl.col("p_mm") + pl.col("point_id") * 0.01
    climate = splits.point_climate(pl.concat([wet, dry]).with_columns(jitter))
    out = splits.climate_clusters(climate, k=2)
    labels = out.sort("point_id")["env_fold"].to_list()
    assert len(set(labels[:3])) == 1 and len(set(labels[3:])) == 1 and labels[0] != labels[3]
    assert out["env_fold"].dtype == pl.Int8


def test_effort_rows_keep_only_cell_weeks_with_effort():
    t = pl.DataFrame(
        {
            "week_start": [
                date(2010, 10, 4),
                date(2010, 10, 11),
                date(2024, 10, 7),
                date(2026, 8, 3),
            ],
            "n_bg_obsdays": [0, 2, 1, 1],
        }
    ).lazy()
    out = splits.effort_rows(t).collect()
    assert out["n_bg_obsdays"].to_list() == [2, 1, 1]
    assert out["split"].to_list() == ["train", "test", "live"]
