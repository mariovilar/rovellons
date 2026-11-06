"""H8 north-facing test: interaction recovery and the pre-registered rule."""

import numpy as np
import pytest

from rovellons import h5, h8


def test_glm_recovers_a_north_effect_that_fades_with_elevation():
    rng = np.random.default_rng(2)
    m = 200_000
    t = rng.uniform(4.5, 22, m)
    e = rng.uniform(0, 2, m)
    c = rng.uniform(0, 1.5, m)
    north = rng.uniform(-0.5, 0.5, m)
    # north-facing helps by 1.0 logit per unit N at sea level, nothing at 2 km; no season change
    eta = -2 - 0.02 * (t - 11) ** 2 + north * (1.0 - 0.5 * e)
    n = rng.integers(1, 6, m)
    k = rng.binomial(n, 1 / (1 + np.exp(-eta)))
    beta, ok = h5.fit_binomial(h8.design(t, e, c, north), k, n)
    assert ok
    s = h8.summary(beta, dn=0.5, e_lo=0.1, e_hi=1.5, e_mid=0.6)
    assert s["d_elevation"] == pytest.approx(0.5 * -0.5 * 1.4, abs=0.06)
    assert s["d_season"] == pytest.approx(0.0, abs=0.06)
    assert s["nu_mid"] == pytest.approx(0.5 * (1.0 - 0.3), abs=0.04)


def test_north_contrast_is_linear_in_elevation_and_week():
    beta = np.zeros(len(h8.TERMS))
    beta[h8.TERMS.index("N")] = 1.0
    beta[h8.TERMS.index("Nt")] = 0.1
    assert h8.north_contrast(beta, 0.5, 0.3, h5.T0) == pytest.approx(0.5)
    assert h8.north_contrast(beta, 0.5, 0.3, h5.T0 + 2) == pytest.approx(0.6)


def test_part_decision_follows_the_preregistered_rule():
    assert h8.part_decision(-0.1, 0.2) == "not-supported"  # relevant change excluded both ways
    assert h8.part_decision(0.05, 0.2) == "not-supported"  # clear but too small
    assert h8.part_decision(0.05, 0.6) == "supported"
    assert h8.part_decision(-0.9, -0.1) == "supported"  # either direction
    assert h8.part_decision(-0.3, 0.4) == "inconclusive"
    assert h8.part_decision(-0.223, 0.1) == "inconclusive"  # touches the margin


def test_overall_decision():
    assert h8.h8_decision("supported", "inconclusive") == "supported"
    assert h8.h8_decision("not-supported", "supported") == "supported"
    assert h8.h8_decision("not-supported", "not-supported") == "not-supported"
    assert h8.h8_decision("not-supported", "inconclusive") == "inconclusive"
