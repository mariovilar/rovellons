"""H12: summer soil-stress days per point and season, and the pre-registered rule."""

from datetime import date, timedelta

import polars as pl

from rovellons import h12, soil


def _summer(year, moisture, temp_c, point=3):
    start = date(year, 6, 1)
    return pl.DataFrame(
        {
            "point_id": [point] * soil.SUMMER_DAYS,
            "date": [start + timedelta(days=i) for i in range(soil.SUMMER_DAYS)],
            "stl1_c": temp_c,
            "swvl1": moisture,
        }
    )


def test_stress_days_need_dry_and_hot_soil_relative_to_the_point(monkeypatch):
    monkeypatch.setattr(
        soil, "thresholds", lambda d: pl.DataFrame({"point_id": [3], "swvl1_p10": [0.15]})
    )
    moisture = [0.2] * soil.SUMMER_DAYS
    temp = [25.0] * soil.SUMMER_DAYS
    moisture[10:20] = [0.1] * 10  # 10 dry days…
    temp[15:20] = [18.0] * 5  # …5 of them too cool to count
    out = soil.season_stress(_summer(2010, moisture, temp)).row(0, named=True)
    assert out["season"] == 2010 and out["stress_days"] == 5


def test_incomplete_summers_are_dropped(monkeypatch):
    monkeypatch.setattr(
        soil, "thresholds", lambda d: pl.DataFrame({"point_id": [3], "swvl1_p10": [0.15]})
    )
    d = _summer(2010, [0.1] * soil.SUMMER_DAYS, [25.0] * soil.SUMMER_DAYS).head(80)
    assert soil.season_stress(d).height == 0


def test_thresholds_use_training_summers_only():
    a = _summer(2010, [0.1] * 46 + [0.3] * 46, [25.0] * soil.SUMMER_DAYS)
    b = _summer(2024, [0.0] * soil.SUMMER_DAYS, [25.0] * soil.SUMMER_DAYS)  # a test season
    p10 = soil.thresholds(pl.concat([a, b])).row(0, named=True)["swvl1_p10"]
    assert p10 == 0.1


def test_rule_expects_a_negative_contrast():
    assert h12.h12_decision(-0.9, -0.3) == "supported"
    assert h12.h12_decision(-0.2, 0.1) == "not-supported"
    assert h12.h12_decision(0.1, 0.6) == "not-supported"
    assert h12.h12_decision(-0.6, 0.1) == "inconclusive"
