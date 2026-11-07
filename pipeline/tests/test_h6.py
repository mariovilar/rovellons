"""H6: the previous-year NDVI anomaly and the pre-registered decision rules."""

from datetime import date

import polars as pl
import pytest

from rovellons import h6


def _ndvi(cell, year, values, n_forest_px=20, n_obs=5):
    """Monthly rows for ``cell`` and ``year``; ``values`` maps month → mean NDVI."""
    return [
        {
            "cell": cell,
            "year": year,
            "month": m,
            "ndvi_mean": v,
            "n_obs": n_obs,
            "n_composites": 2,
            "n_forest_px": n_forest_px,
        }
        for m, v in values.items()
    ]


def _frame(records):
    return pl.DataFrame(records).with_columns(
        pl.col("cell").cast(pl.UInt64), pl.col("year").cast(pl.Int16), pl.col("month").cast(pl.Int8)
    )


def test_anomaly_is_centred_per_cell_and_month_and_labelled_with_the_next_season():
    season_months = {m: 0.5 + 0.01 * m for m in h6.FEATURE_MONTHS}  # a seasonal cycle
    wet = {m: v + 0.04 for m, v in season_months.items()}
    records = _ndvi(1, 2004, season_months) + _ndvi(1, 2005, wet)
    records += _ndvi(1, 2005, {1: 0.9, 12: 0.9})  # months outside April–October are ignored
    a = h6.anomaly(_frame(records)).sort("season")
    assert a["season"].to_list() == [2005, 2006]
    assert a["A"].to_list() == pytest.approx([-0.02, 0.02])
    assert a["a_months"].to_list() == [7, 7]


def test_anomaly_needs_enough_months_and_forest():
    few = {m: 0.6 for m in h6.FEATURE_MONTHS[: h6.MIN_MONTHS - 1]}
    full = {m: 0.6 for m in h6.FEATURE_MONTHS}
    records = _ndvi(1, 2004, few) + _ndvi(2, 2004, full, n_forest_px=h6.MIN_FOREST_PX - 1)
    records += _ndvi(3, 2004, full) + _ndvi(3, 2005, full | {4: None}, n_obs=0)
    a = h6.anomaly(_frame(records).with_columns(pl.col("ndvi_mean").cast(pl.Float64)))
    assert a.select("cell", "season").rows() == [(3, 2005)]


def test_climatology_excludes_years_after_the_training_seasons():
    full = {m: 0.6 for m in h6.FEATURE_MONTHS}
    late = {m: 0.9 for m in h6.FEATURE_MONTHS}
    records = _ndvi(1, 2010, full) + _ndvi(1, h6.CLIM_YEARS[1] + 1, late)
    a = h6.anomaly(_frame(records)).sort("season")
    assert a["A"].to_list() == pytest.approx([0.0, 0.3])  # 2022 is scored, not averaged in


def test_rows_join_the_previous_year_and_drop_early_seasons():
    full = {m: 0.6 for m in h6.FEATURE_MONTHS}
    ndvi_month = _frame(_ndvi(7, 1999, full) + _ndvi(7, 2000, full) + _ndvi(7, 2009, full))
    base = pl.DataFrame(
        {
            "cell": pl.Series([7, 7, 7, 7], dtype=pl.UInt64),
            "week_start": [
                date(2000, 10, 2),
                date(2001, 10, 1),
                date(2010, 10, 4),
                date(2011, 3, 7),
            ],
        }
    )
    out = h6.rows(base, ndvi_month)
    assert sorted(out["season"].to_list()) == [2001, 2010, 2010]  # 2000 < FIRST_SEASON


def test_cv_verdicts_and_the_overall_rule():
    assert h6.cv_verdict(0.006, 8, 10, 8) == "beats"
    assert h6.cv_verdict(0.006, 7, 10, 8) == "unclear"
    assert h6.cv_verdict(0.004, 5, 10, 8) == "ties"
    assert h6.cv_verdict(0.004, 6, 10, 8) == "unclear"
    assert h6.cv_verdict(-0.01, 2, 22, 15) == "ties"
    assert h6.season_need(22) == 15
    assert h6.h6_decision("beats", "beats") == "supported"
    assert h6.h6_decision("ties", "beats") == "inconclusive"
    assert h6.h6_decision("beats", "ties") == "not-supported"
    assert h6.h6_decision("unclear", "unclear") == "inconclusive"
