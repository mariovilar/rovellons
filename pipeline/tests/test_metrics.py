"""Metrics for the binomial share (ADR-0015)."""

import math

import numpy as np
import pytest

from rovellons import metrics


def test_binomial_deviance_is_zero_for_a_perfect_fit_and_per_observer_day():
    assert metrics.binomial_deviance([1, 0], [4, 3], [0.25, 0.0]) == pytest.approx(0, abs=1e-9)
    # y = n = 2 at p = 0.5: 2 · 2 · ln 2 over 2 observer-days
    assert metrics.binomial_deviance([2], [2], [0.5]) == pytest.approx(2 * math.log(2))
    worse = metrics.binomial_deviance([1, 0], [4, 3], [0.1, 0.2])
    assert worse > 0.1


def test_auc():
    label = np.array([True, True, False, False])
    assert metrics.auc([0.9, 0.8, 0.2, 0.1], label) == 1.0
    assert metrics.auc([0.1, 0.2, 0.8, 0.9], label) == 0.0
    assert metrics.auc([0.5, 0.5, 0.5, 0.5], label) == 0.5
    assert math.isnan(metrics.auc([0.1, 0.2], np.array([True, True])))


def test_boyce_is_one_when_presences_grow_with_score():
    rng = np.random.default_rng(0)
    score = rng.uniform(0, 1, 20_000)
    pres = score[rng.uniform(0, 1, score.size) < score**2]  # presence probability rises
    assert metrics.boyce(pres, score) > 0.95
    assert math.isnan(metrics.boyce(pres, np.full(10, 0.3)))
    assert math.isnan(metrics.boyce(pres, np.where(score > 0.5, 0.9, 0.1)))  # two values


def test_calibration_bins_have_equal_observer_days():
    p = np.linspace(0.01, 0.1, 10)
    out = metrics.calibration(np.ones(10), np.full(10, 10), p, bins=5)
    assert out["observer_days"].to_list() == [20] * 5
    assert out["predicted"][0] == pytest.approx(0.015)
    assert out["observed"].to_list() == [0.1] * 5
