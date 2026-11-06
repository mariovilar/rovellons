"""H5 peak-shift test: GLM fit, peak algebra and the pre-registered rule."""

from datetime import date

import numpy as np
import polars as pl
import pytest

from rovellons import h5


def test_season_week_counts_from_the_first_of_august():
    df = pl.DataFrame({"w": [date(2020, 8, 3), date(2020, 10, 5), date(2021, 1, 4)]})
    t = df.select(h5.season_week(pl.col("w"))).to_series().to_list()
    assert t == pytest.approx([2 / 7, 65 / 7, 156 / 7])


def test_glm_recovers_a_peak_that_moves_with_elevation():
    rng = np.random.default_rng(1)
    m = 20_000
    t = rng.uniform(0, 26, m)
    e = rng.uniform(0, 2, m)
    c = rng.uniform(0, 1.5, m)
    true_peak = 12 - 3 * e  # 3 weeks earlier per km, no coast effect
    eta = -2 - 0.02 * (t - true_peak) ** 2
    n = rng.integers(1, 6, m)
    k = rng.binomial(n, 1 / (1 + np.exp(-eta)))
    beta, ok = h5.fit_binomial(h5.design(t, e, c), k, n)
    assert ok
    s = h5.summary(beta, (0.1, 0.1), (1.5, 1.2))
    assert s["shift_per_km_elevation"] == pytest.approx(-3, abs=0.4)
    assert s["shift_per_100km_from_coast"] == pytest.approx(0, abs=0.5)
    assert s["peak_low_coastal"] == pytest.approx(12 - 0.3, abs=0.5)
    assert s["delta"] == pytest.approx(3 * 1.4, abs=0.8)


def test_h5_decision_follows_the_preregistered_rule():
    assert h5.h5_decision(-0.01, 0.0, 0.5, 4.0) == "supported"
    assert h5.h5_decision(-0.01, 0.0, -2.0, 0.9) == "not-supported"
    assert h5.h5_decision(-0.01, 0.0, 0.2, 0.8) == "not-supported"  # delay, but below 1 week
    assert h5.h5_decision(-0.01, 0.0, -1.0, 3.0) == "inconclusive"
    assert h5.h5_decision(0.01, 0.0, 0.5, 4.0) == "inconclusive"  # no hump
    assert h5.h5_decision(-0.01, 0.03, 0.5, 4.0) == "inconclusive"  # too many humpless resamples
