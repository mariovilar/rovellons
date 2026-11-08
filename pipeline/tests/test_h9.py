"""H9 lithology test: contrast recovery, the pre-registered rule and row selection."""

from datetime import date

import numpy as np
import polars as pl
import pytest

from rovellons import h5, h9


def test_glm_recovers_a_lower_share_over_siliceous_rock():
    rng = np.random.default_rng(4)
    m = 200_000
    t = rng.uniform(4.5, 22, m)
    e = rng.uniform(0, 2, m)
    c = rng.uniform(0, 1.5, m)
    s = rng.uniform(0, 1, m)
    k = rng.uniform(0, 1, m) * (1 - s)
    eta = -2 - 0.02 * (t - 11) ** 2 - 0.6 * s + 0.2 * k
    n = rng.integers(1, 6, m)
    y = rng.binomial(n, 1 / (1 + np.exp(-eta)))
    beta, ok = h5.fit_binomial(h9.design(t, e, c, s, k), y, n)
    assert ok
    out = h9.summary(beta)
    assert out["d"] == pytest.approx(-0.8, abs=0.08)
    assert out["siliceous_vs_mixed"] == pytest.approx(-0.6, abs=0.08)


def test_decision_follows_the_preregistered_rule():
    assert h9.h9_decision(-0.9, -0.3) == "supported"
    assert h9.h9_decision(-0.2, -0.05) == "not-supported"  # clear but within the margin
    assert h9.h9_decision(-0.1, 0.2) == "not-supported"
    assert h9.h9_decision(0.1, 0.6) == "not-supported"  # opposite direction
    assert h9.h9_decision(-0.6, 0.1) == "inconclusive"


def test_rows_keep_autumn_weeks_in_cells_with_enough_forest(monkeypatch):
    base = pl.DataFrame(
        {
            "cell": pl.Series([1, 1, 2, 3], dtype=pl.UInt64),
            "week_start": [
                date(2015, 9, 7),
                date(2015, 8, 3),
                date(2015, 10, 5),
                date(2015, 11, 2),
            ],
        }
    )
    monkeypatch.setattr(h9.h5, "rows", lambda b: b)
    lith = pl.DataFrame(
        {
            "cell": pl.Series([1, 2, 3], dtype=pl.UInt64),
            "n_px": [h9.MIN_PX, h9.MIN_PX - 1, 5000],
            "frac_siliceous": [0.5, 0.0, 1.0],
            "frac_carbonate": [0.25, 1.0, 0.0],
        }
    )
    out = h9.rows(base, lith).sort("cell")
    assert out["cell"].to_list() == [1, 3]
    assert out["S"].to_list() == [0.5, 1.0] and out["K"].to_list() == [0.25, 0.0]
