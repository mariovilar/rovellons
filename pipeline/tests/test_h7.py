"""H7 basal-area test: contrast recovery, the pre-registered rule and row selection."""

from datetime import date

import numpy as np
import polars as pl
import pytest

from rovellons import h5, h7


def test_glm_recovers_a_share_that_falls_with_basal_area():
    rng = np.random.default_rng(3)
    m = 200_000
    t = rng.uniform(4.5, 22, m)
    e = rng.uniform(0, 2, m)
    c = rng.uniform(0, 1.5, m)
    g = rng.uniform(12, 36, m)
    # Bonet-like ratio of humps: −1.5 ln G + 0.02 G
    eta = 1 - 0.02 * (t - 11) ** 2 - 1.5 * np.log(g) + 0.02 * g
    n = rng.integers(1, 6, m)
    k = rng.binomial(n, 1 / (1 + np.exp(-eta)))
    beta, ok = h5.fit_binomial(h7.design(t, e, c, g), k, n)
    assert ok
    true = -1.5 * np.log(32 / 16) + 0.02 * 16
    assert h7.contrast(beta, 16, 32) == pytest.approx(true, abs=0.08)


def test_summary_contrasts_are_relative_to_the_median():
    beta = np.zeros(len(h7.TERMS))
    beta[h7.TERMS.index("G")] = 0.1
    gq = {0.1: 10.0, 0.25: 15.0, 0.5: 20.0, 0.75: 25.0, 0.9: 30.0}
    s = h7.summary(beta, gq)
    assert s["d"] == pytest.approx(2.0)
    assert s["vs_median_p50"] == 0 and s["vs_median_p90"] == pytest.approx(1.0)


def test_decision_follows_the_preregistered_rule():
    assert h7.h7_decision(-0.9, -0.3) == "supported"
    assert h7.h7_decision(-0.2, -0.05) == "not-supported"  # clear but within the margin
    assert h7.h7_decision(-0.1, 0.2) == "not-supported"
    assert h7.h7_decision(0.1, 0.6) == "not-supported"  # opposite direction
    assert h7.h7_decision(-0.6, 0.1) == "inconclusive"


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
            "t": [5.0, 0.0, 9.0, 13.0],
        }
    )
    monkeypatch.setattr(h7.h5, "rows", lambda b: b)
    ba = pl.DataFrame(
        {
            "cell": pl.Series([1, 2, 3], dtype=pl.UInt64),
            "g_mean": [20.0, 25.0, 30.0],
            "n_px": [h7.MIN_PX, h7.MIN_PX - 1, 5000],
        }
    )
    out = h7.rows(base, ba).sort("cell")
    assert out["cell"].to_list() == [1, 3]  # August week and the thin-forest cell dropped
    assert out["lnG"].to_list() == pytest.approx([np.log(20), np.log(30)])
    assert out["season"].to_list() == [2015, 2015]
