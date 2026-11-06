"""Weekly rain features of the H10 arms (same definitions as the weekly table)."""

from datetime import date, timedelta

import numpy as np
import polars as pl
import pytest

from rovellons import rain_arms


def test_rain_features_on_a_known_series():
    start = date(2000, 8, 1)
    days = [start + timedelta(days=i) for i in range(120)]
    rain = np.zeros((len(days), 1))
    for i, d in enumerate(days):
        if d.month == 10 and d.day <= 3:
            rain[i] = 10.0  # 1–3 October
        if d == date(2000, 9, 15):
            rain[i] = 0.5  # below the 1 mm wet-day threshold
    week = date(2000, 10, 9)  # Monday; cutoff Sunday 8 October
    out = rain_arms.rain_features(days, rain, [week])
    assert out["p_28d"][0, 0] == pytest.approx(30.5)  # 11 Sep – 8 Oct includes 15 Sep
    assert out["wet_28d"][0, 0] == 3
    assert out["p_season"][0, 0] == pytest.approx(30.5)
    assert out["p_oct"][0, 0] == pytest.approx(30.0)


def test_rain_features_need_the_first_august():
    days = [date(2000, 9, 1) + timedelta(days=i) for i in range(60)]
    with pytest.raises(ValueError):
        rain_arms.rain_features(days, np.zeros((60, 1)), [date(2000, 10, 9)])


def test_rain_features_refuse_gaps_and_missing_rain():
    days = [date(2000, 8, 1) + timedelta(days=i) for i in range(90)]
    week = date(2000, 10, 9)
    with pytest.raises(ValueError, match="consecutive"):
        rain_arms.rain_features(days[:40] + days[41:], np.ones((89, 1)), [week])
    rain = np.ones((90, 1))
    rain[60] = np.nan  # 30 September, inside the 28-day window
    with pytest.raises(ValueError, match="missing"):
        rain_arms.rain_features(days, rain, [week])


def test_era5_at_allows_sites_sharing_a_point(monkeypatch):
    from rovellons.ingest import era5land

    days = [date(2000, 1, 1), date(2000, 1, 2)]
    daily = pl.DataFrame(
        {
            "point_id": [1, 1, 2, 2],
            "lat": [41.0, 41.0, 42.0, 42.0],
            "lon": [1.0, 1.0, 2.0, 2.0],
            "date": days * 2,
            "p_mm": [1.0, 2.0, 3.0, 4.0],
        }
    )
    monkeypatch.setattr(era5land, "load_daily", lambda: (daily, None))
    out = rain_arms.era5_at(np.array([41.0, 41.01, 42.0]), np.array([1.0, 1.01, 2.0]), days)
    assert out.tolist() == [[1.0, 1.0, 3.0], [2.0, 2.0, 4.0]]
