"""H11: dry-wind weekly window, moon phase and the pre-registered rules."""

from datetime import date, datetime, timedelta

import numpy as np
import polars as pl
import pytest

from rovellons import dryness, h11


def test_moon_phase_matches_known_new_and_full_moons():
    # new moon 2024-10-02 (annular eclipse) and full moon 2024-10-17; the mean phase is
    # within about a day of the true one
    new, full = h11.moon_phase([datetime(2024, 10, 2, 19), datetime(2024, 10, 17, 11)])
    assert min(new, 2 * np.pi - new) < 0.3
    assert abs(full - np.pi) < 0.3


def _daily(days, vpd, ws, point=7):
    start = date(2010, 9, 1)
    return pl.DataFrame(
        {
            "point_id": [point] * days,
            "date": [start + timedelta(days=i) for i in range(days)],
            "vpd_max": vpd,
            "ws_mean": ws,
        }
    )


def test_weekly_window_ends_on_the_sunday_before_the_week(monkeypatch):
    # 2010-09-01 is a Wednesday; the first complete window ends on Sunday 2010-09-12
    n = 30
    vpd = [1.0] * n
    ws = [1.0] * n
    vpd[11], ws[11] = 4.0, 6.0  # Sunday 12 September: a dry, windy day
    monkeypatch.setattr(
        dryness,
        "thresholds",
        lambda d: pl.DataFrame({"point_id": [7], "vpd_p90": [3.0], "ws_p90": [5.0]}),
    )
    out = dryness.weekly(_daily(n, vpd, ws)).sort("week_start")
    first = out.row(0, named=True)
    assert first["week_start"] == date(2010, 9, 13)  # Monday after the cutoff
    assert first["dwi_7d"] == pytest.approx(24.0) and first["ep90_7d"]
    second = out.row(1, named=True)  # window 13–19 September: back to calm
    assert second["dwi_7d"] == pytest.approx(1.0) and not second["ep90_7d"]
    assert date(2010, 9, 6) not in out["week_start"].to_list()  # window not complete


def test_contrasts_from_the_coefficients():
    c = h11.contrasts(np.array([-0.1, 0.05, -0.02]), dwi_range=4.0)
    assert c["d_dry"] == pytest.approx(-0.4)
    assert c["d_moon"] == pytest.approx(-0.1) and c["quarter"] == pytest.approx(-0.04)


def test_h11a_rule_expects_a_negative_contrast():
    assert h11.h11a_decision(-0.9, -0.3) == "supported"
    assert h11.h11a_decision(-0.2, 0.1) == "not-supported"
    assert h11.h11a_decision(0.1, 0.6) == "not-supported"
    assert h11.h11a_decision(-0.6, 0.1) == "inconclusive"


def test_h11b_rule_supports_no_effect_only_within_the_margin():
    assert h11.h11b_decision(-0.15, 0.2) == "supported"
    assert h11.h11b_decision(0.05, 0.6) == "not-supported"
    assert h11.h11b_decision(-0.5, -0.01) == "not-supported"
    assert h11.h11b_decision(-0.4, 0.1) == "inconclusive"
