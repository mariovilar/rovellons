"""M2 (ADR-0021): the lean variant and the pre-registered simplification rule."""

from rovellons import m2, models


def test_lean_drops_exactly_the_rain_day_and_season_rain_smooths():
    assert set(m2.VARIANTS["full"]) - set(m2.VARIANTS["lean"]) == {"wet_28d", "p_season"}
    assert m2.VARIANTS["full"] == models.SMOOTH


def test_lean_wins_unless_it_is_more_than_half_a_percent_worse_in_some_scheme():
    full = {"spatial": 0.3600, "environmental": 0.3700, "season": 0.3800}
    assert m2.lean_decision(full, {s: v * 1.004 for s, v in full.items()}) == "lean"
    assert m2.lean_decision(full, {s: v * 0.99 for s, v in full.items()}) == "lean"
    worse = {**{s: v * 0.99 for s, v in full.items()}, "season": 0.3800 * 1.006}
    assert m2.lean_decision(full, worse) == "full"
