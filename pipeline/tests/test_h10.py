"""H10 rain accuracy scores."""

from datetime import date, timedelta

import polars as pl
import pytest

from rovellons import h10


def frames(days=14, start=date(2010, 10, 4)):  # a Monday
    dates = [start + timedelta(days=i) for i in range(days)]
    obs = pl.DataFrame({"station": "s", "date": dates, "p_mm": [0.0, 2.0] * (days // 2)})
    pred = pl.DataFrame({"station": "s", "date": dates, "pred": [0.5, 1.0] * (days // 2)})
    return obs, pred


def test_daily_scores_mae_bias_and_wet_agreement():
    obs, pred = frames()
    out = h10.daily_scores(obs, pred)["all"]
    assert out["n"] == 14
    assert out["mae_mm"] == pytest.approx(0.75)  # |0.5| and |−1.0|
    assert out["bias_mm"] == pytest.approx(-0.25)
    assert out["wet_day_agreement"] == pytest.approx(1.0)  # 0/0.5 dry, 2/1.0 wet


def test_weekly_scores_need_seven_shared_days():
    obs, pred = frames(days=14)
    pred = pred.filter(pl.col("date") != date(2010, 10, 12))  # one day missing in week 2
    out = h10.weekly_scores(obs, pred)["all"]
    assert out["n"] == 1  # only the complete first week
    assert out["mae_mm"] == pytest.approx(abs((0.5 * 4 + 1.0 * 3) - 2.0 * 3))
