"""Final evaluation: the run-once guard and the pre-registered statistics and rules."""

import numpy as np
import polars as pl
import pytest

from rovellons import final


def test_refuses_without_the_flag_and_after_a_run(tmp_path, monkeypatch):
    monkeypatch.setenv("ROVELLONS_DATA", str(tmp_path))
    with pytest.raises(final.NotAuthorised, match="--final-evaluation"):
        final.test_rows(confirm=False)
    with pytest.raises(final.NotAuthorised):
        final.run(confirm=False)
    (tmp_path / "processed").mkdir()
    (tmp_path / "processed" / final.FINAL).write_text("{}")
    with pytest.raises(final.NotAuthorised, match="already run"):
        final.run(confirm=True)


def test_complete_drops_rows_missing_a_model_input():
    rows = pl.DataFrame({c: [1.0, 2.0, 3.0] for c in [*final.COLUMNS, "clim_tmax"]})
    rows = rows.with_columns(pl.Series("p_28d", [1.0, None, 3.0]))
    out, dropped = final.complete(rows)
    assert out.height == 2 and dropped == {"null_counts": {"p_28d": 1}, "rows_dropped": 1}


def test_fit_offset_recovers_a_known_step():
    rng = np.random.default_rng(0)
    x = rng.integers(0, 2, 20000).astype(float)
    off = rng.normal(-2, 0.5, 20000)
    n = np.full(20000, 5.0)
    k = rng.binomial(5, 1 / (1 + np.exp(-(off + 0.4 * x)))).astype(float)
    beta, se, ok = final.fit_offset(x, k, n, off)
    assert ok and abs(beta - 0.4) < 3 * se and 0 < se < 0.05


def test_week_bootstrap_resamples_whole_weeks():
    weeks = np.array([1, 1, 2, 2, 3])
    n = np.array([2.0, 2.0, 1.0, 1.0, 4.0])
    a = np.array([1.0, 1.0, 3.0, 3.0, 2.0])
    boot = final.week_bootstrap(weeks, {"a": a, "same": a.copy()}, n, 200, 0)
    assert np.allclose(final.relative(boot["a"], boot["same"]), 0)
    # each resample's pooled deviance lies between the weeks' own ratios (0.5 and 3)
    assert boot["a"].min() >= 0.5 and boot["a"].max() <= 3
    assert len(np.unique(boot["a"].round(9))) > 3


def test_m2_rule_needs_a_clear_gain_of_half_a_percent():
    assert final.m2_decision(-0.02, -0.03, -0.01) == "M2 better"
    assert final.m2_decision(-0.003, -0.004, -0.001) == "M2 not better"
    assert final.m2_decision(0.01, -0.002, 0.03) == "M2 not better"
    assert final.m2_decision(-0.01, -0.04, 0.02) == "inconclusive"


def test_baseline_rule():
    assert final.baseline_decision(-0.1, -0.01) == "beats"
    assert final.baseline_decision(0.01, 0.1) == "worse"
    assert final.baseline_decision(-0.1, 0.1) == "tie"


def test_confirmatory_rules():
    assert final.h14_decision(0.8, 0.1, 1.5) == "supported"
    assert final.h14_decision(0.1, 0.05, 0.2) == "not-supported"
    assert final.h14_decision(0.1, -0.5, 0.7) == "inconclusive"
    assert final.h11_episode_decision(-0.8, -1.5, -0.1) == "supported"
    assert final.h11_episode_decision(-0.05, -0.2, 0.1) == "not-supported"
    assert final.h11_episode_decision(-0.3, -1.0, 0.4) == "inconclusive"


def test_profile_interval_contiguity():
    assert final.contiguous([60, 70, 80])
    assert not final.contiguous([20, 120, 170])


def test_fit_offset_reports_separation_as_not_converged():
    x = np.r_[np.ones(30), np.zeros(70)]
    k = np.r_[np.zeros(30), np.ones(70)]  # no success where x = 1
    beta, se, ok = final.fit_offset(x, k, np.full(100, 3.0), np.full(100, -1.0))
    assert not ok and beta < -5 and np.isnan(se)
