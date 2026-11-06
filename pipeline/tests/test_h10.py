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


def test_calibration_days_are_stratified_and_fixed():
    days = [
        date(1996, 8, 1) + timedelta(days=i)
        for i in range((date(2022, 12, 31) - date(1996, 8, 1)).days + 1)
    ]
    picked = h10.calibration_days(days)
    assert len(picked) == 600 and len(set(picked)) == 600
    assert picked == h10.calibration_days(days)  # same seed, same days
    for y0, y1 in h10.CAL_PERIODS.values():
        for season in ("DJF", "MAM", "JJA", "SON"):
            n = sum(y0 <= d.year <= y1 and h10.SEASON[d.month] == season for d in picked)
            assert n == h10.CAL_PER_STRATUM


def test_infinite_self_distance_leaves_the_station_out():
    import numpy as np

    from rovellons import interp

    rng = np.random.default_rng(5)
    xy = rng.uniform(0, 80_000, (30, 2))
    d = np.hypot(*(xy[:, None, :] - xy[None, :, :]).transpose(2, 0, 1))
    np.fill_diagonal(d, np.inf)
    z = np.zeros(30)
    p = np.full(30, 2.0)
    p[0] = 500.0  # an outlier: its own prediction must not see it
    pred = interp.interpolate_day(d, z, z, p, p, interp.Params(initial_rp=60_000.0))
    assert pred[0] < 50.0


def test_grid_extension_only_past_the_edge_reached():
    grid = {"n_event": [3, 5, 10, 20], "alpha_event": [2.0, 5.0, 8.0], "n_amount": [10, 20, 30],
            "alpha_amount": [2.0, 5.0, 8.0], "f_max": [0.6, 0.95]}  # fmt: skip
    chosen = {"n_event": 20, "alpha_event": 5.0, "n_amount": 30, "alpha_amount": 2.0, "f_max": 0.6}
    grown = h10._extend(grid, chosen, 0)
    assert sorted(grown) == ["alpha_amount", "n_amount", "n_event"]  # f_max has no extension
    assert grid["n_event"] == [3, 5, 10, 20, 30, 40]
    assert grid["alpha_amount"] == [0.5, 1.0, 2.0, 5.0, 8.0]
    assert grid["alpha_event"] == [2.0, 5.0, 8.0]  # interior choice: unchanged


def test_h10b_decision_follows_the_preregistered_rule():
    no = dict.fromkeys(("B", "Bp", "C", "D"), False)
    yes = dict.fromkeys(("B", "Bp", "C", "D"), True)
    assert h10.h10b_decision(no | {"C": True}, no) == "supported"
    assert h10.h10b_decision(no | {"Bp": True}, yes) == "not-supported"  # B′ is sensitivity
    assert h10.h10b_decision(no, yes | {"D": False}) == "inconclusive"
