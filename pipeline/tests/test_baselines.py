"""Baselines and their cross-validation (ADR-0015)."""

from datetime import date

import numpy as np
import polars as pl
import pytest

from rovellons import baselines


def rows(spec):
    """spec: (iso_week, n_pres_obsdays, n_bg_obsdays, p_14d, env_fold, spatial_fold)."""
    df = pl.DataFrame(
        spec,
        schema=["iso_week", "n_pres_obsdays", "n_bg_obsdays", "p_14d", "env_fold", "spatial_fold"],
        orient="row",
    )
    return df.with_columns(
        (pl.col("n_pres_obsdays") > 0).alias("pres"),
        *[pl.col("p_14d").alias(f"p_{n}d") for n in (7, 21, 28, 35)],
        pl.lit(date(2010, 10, 4)).alias("week_start"),
    )


def test_climatology_shrinks_to_the_overall_share():
    train = rows([(40, 3, 9, 0.0, 0, 0), (41, 0, 10, 0.0, 0, 0)])
    test = rows([(40, 0, 1, 0.0, 0, 1), (42, 0, 1, 0.0, 0, 1)])
    p0 = 3 / 19
    assert baselines.climatology(train, test).tolist() == pytest.approx(
        [(3 + p0) / 10, p0]  # unseen week 42 → overall share
    )


def test_cluster_climatology_falls_back_to_the_week_share():
    train = rows([(40, 2, 4, 0.0, 0, 0), (40, 0, 4, 0.0, 1, 0)])
    test = rows([(40, 0, 1, 0.0, 0, 1), (40, 0, 1, 0.0, 2, 1)])  # cluster 2 unseen
    p0 = 2 / 8
    p_week = (2 + p0) / 9
    expected = [(2 + p_week) / 5, p_week]
    assert baselines.climatology_by_cluster(train, test).tolist() == pytest.approx(expected)


def test_rain_rule_recovers_the_threshold():
    rng = np.random.default_rng(1)
    rain = rng.uniform(0, 150, 2_000)
    n = np.full(rain.size, 20)
    y = rng.binomial(n, np.where(rain >= 60, 0.2, 0.01))
    spec = [(40, int(a), int(b), float(r), 0, 0) for a, b, r in zip(y, n, rain, strict=True)]
    train = rows(spec).with_columns(pl.Series("p_7d", rng.uniform(0, 150, rain.size)))
    rule = baselines.fit_rain_rule(train)
    assert rule["threshold_mm"] == 60 and rule["window"] in (14, 21, 28, 35)
    assert rule["wet"] == pytest.approx(0.2, abs=0.02)


def test_out_of_fold_never_uses_the_held_out_fold():
    data = rows([(40, 1, 2, 0.0, 0, 0), (40, 0, 8, 0.0, 0, 1), (40, 3, 3, 0.0, 0, 2)])
    oof = baselines.out_of_fold(data, "spatial_fold", ["constant"]).sort("spatial_fold")
    assert oof.height == 3
    assert oof["pred_constant"].to_list() == pytest.approx([3 / 11, 4 / 5, 1 / 10])


def test_training_rows_never_load_test_seasons(tmp_path, monkeypatch):
    monkeypatch.setenv("ROVELLONS_DATA", str(tmp_path))
    weeks = [date(2022, 10, 3), date(2023, 7, 31), date(2023, 10, 2), date(2026, 8, 3)]
    table = pl.DataFrame(
        {
            "cell": pl.Series([1, 1, 1, 1], dtype=pl.UInt64),
            "week_start": weeks,
            "iso_week": [w.isocalendar()[1] for w in weeks],
            "pres": [True, False, True, False],
            "n_pres_obsdays": [1, 0, 1, 0],
            "n_bg_obsdays": [2, 1, 1, 1],
            **{f"p_{n}d": [0.0] * 4 for n in baselines.RAIN_WINDOWS},
        }
    )
    (tmp_path / "processed").mkdir()
    table.write_parquet(tmp_path / "processed" / "h3r7_week.parquet")
    pl.DataFrame(
        {
            "cell": pl.Series([1], dtype=pl.UInt64),
            "spatial_fold": [0],
            "env_fold": [0],
            "clim_tmax": [20.0],
        }
    ).write_parquet(tmp_path / "processed" / "h3r7_folds.parquet")
    out = baselines.training_rows()
    assert out["week_start"].to_list() == [date(2022, 10, 3), date(2023, 7, 31)]


def test_rank_metrics_are_per_fold_so_a_constant_scores_one_half():
    # Fold 0 is presence-rich, fold 1 presence-poor: pooled, the constant would rank them.
    spec = [(40, 1, 2, 0.0, 0, 0), (40, 0, 2, 0.0, 0, 0)] * 5 + [
        (40, 1, 10, 0.0, 0, 1),
        (40, 0, 10, 0.0, 0, 1),
        (40, 0, 10, 0.0, 0, 1),
    ] * 5
    oof = baselines.out_of_fold(rows(spec), "spatial_fold", ["constant"])
    (sep_dec,) = [
        r for r in baselines.evaluate(oof, "spatial_fold", ["constant"]) if r["window"] == "sep_dec"
    ]
    assert [f["auc"] for f in sep_dec["folds"]] == [0.5, 0.5]
    assert sep_dec["auc_mean"] == 0.5


def test_primary_window_keeps_only_weeks_starting_september_to_december():
    data = rows([(40, 1, 2, 0.0, 0, 0)] * 3 + [(40, 0, 2, 0.0, 0, 1)] * 3).with_columns(
        pl.Series(
            "week_start",
            [date(2010, 8, 30), date(2010, 9, 6), date(2011, 1, 3)] * 2,
        )
    )
    oof = baselines.out_of_fold(data, "spatial_fold", ["constant"])
    by_window = {r["window"]: r for r in baselines.evaluate(oof, "spatial_fold", ["constant"])}
    assert by_window["sep_dec"]["presence_cell_weeks"] == 1  # only 2010-09-06
    assert by_window["all_weeks"]["presence_cell_weeks"] == 3
