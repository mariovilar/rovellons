"""Cell × week counts and assembly."""

from datetime import date, timedelta

import polars as pl

from rovellons import table
from rovellons.ingest import gbif

W1, W2 = date(2005, 10, 17), date(2005, 10, 24)


def recs(rows):
    return pl.DataFrame(
        rows, schema=["cell", "week_start", "observer", "event_day"], orient="row"
    ).with_columns(pl.col("cell").cast(pl.UInt64))


def test_weekly_counts_records_and_observer_days():
    df = recs(
        [
            (1, W1, "ana", W1),
            (1, W1, "ana", W1),  # same observer, same day: one observer-day
            (1, W1, "ana", W1 + timedelta(days=2)),
            (1, W1, "unknown@d1", W1),
            (2, W1, "ana", W1),
            (1, W2, "ana", W2),
        ]
    )
    out = table.weekly_counts(df, "pres").sort("cell", "week_start")
    assert out.rows() == [(1, W1, 4, 3), (1, W2, 1, 1), (2, W1, 1, 1)]
    assert out.columns == ["cell", "week_start", "n_pres_records", "n_pres_obsdays"]


def test_assemble_fills_every_cell_week():
    cell_points = pl.DataFrame({"cell": [1, 2, 3], "point_id": [7, 7, 8]}).with_columns(
        pl.col("cell").cast(pl.UInt64)
    )
    point_weeks = pl.DataFrame(
        {
            "point_id": [7, 7, 8, 8],
            "week_start": [W1, W2, W1, W2],
            "p_7d": [1.0, 2.0, 3.0, 4.0],
        }
    )
    pres = table.weekly_counts(recs([(1, W1, "ana", W1), (1, W1, "bo", W1)]), "pres")
    bg = table.weekly_counts(recs([(1, W1, "ana", W1), (3, W2, "x", W2)]), "bg")
    out = (
        table.assemble(cell_points, point_weeks, {"pres": pres, "bg": bg})
        .collect()
        .sort("cell", "week_start")
    )
    assert out.height == 6
    assert out.select(
        "cell", "week_start", "pres", "n_pres_records", "n_pres_obsdays", "n_bg_records", "p_7d"
    ).rows() == [
        (1, W1, True, 2, 2, 1, 1.0),
        (1, W2, False, 0, 0, 0, 2.0),
        (2, W1, False, 0, 0, 0, 1.0),
        (2, W2, False, 0, 0, 0, 2.0),
        (3, W1, False, 0, 0, 0, 3.0),
        (3, W2, False, 0, 0, 1, 4.0),
    ]


def test_assemble_sorts_by_point_week_cell():
    cell_points = pl.DataFrame({"cell": [9, 2, 5], "point_id": [8, 7, 7]}).with_columns(
        pl.col("cell").cast(pl.UInt64)
    )
    point_weeks = pl.DataFrame(
        {"point_id": [8, 7, 8, 7], "week_start": [W2, W2, W1, W1], "p_7d": [1.0, 2.0, 3.0, 4.0]}
    )
    pres = table.weekly_counts(recs([(9, W1, "ana", W1)]), "pres")
    out = table.assemble(cell_points, point_weeks, {"pres": pres})
    assert out.collect().select("point_id", "week_start", "cell").rows() == [
        (7, W1, 2),
        (7, W1, 5),
        (7, W2, 2),
        (7, W2, 5),
        (8, W1, 9),
        (8, W2, 9),
    ]


def test_gbif_predicate():
    p = gbif.predicate([5248629, 5248648], "POLYGON ((0 0, 1 0, 1 1, 0 0))")
    keys = {q.get("key"): q for q in p["predicates"]}
    assert keys["TAXON_KEY"]["values"] == ["5248629", "5248648"]
    assert keys[None]["type"] == "within"
    assert keys["HAS_GEOSPATIAL_ISSUE"]["value"] == "false"
    assert sorted(gbif.QUERIES) == ["deliciosi", "fungi"]
