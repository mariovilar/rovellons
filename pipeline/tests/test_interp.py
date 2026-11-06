"""Daymet / meteoland precipitation interpolation core (arm B of ADR-0017)."""

import numpy as np
import pytest

from rovellons import interp


def test_kernel_is_truncated_gaussian():
    w = interp.kernel(np.array([0.0, 50.0, 100.0, 150.0]), 100.0, 3.0)
    assert w[0] == pytest.approx(1 - np.exp(-3.0))
    assert w[1] == pytest.approx(np.exp(-0.75) - np.exp(-3.0))
    assert w[2] == pytest.approx(0.0) and w[3] == 0.0


def test_adaptive_radius_reaches_about_n_stations():
    xs, ys = np.meshgrid(np.arange(0, 400_001, 10_000.0), np.arange(0, 400_001, 10_000.0))
    st = np.c_[xs.ravel(), ys.ravel()]
    pts = np.c_[np.linspace(150_000, 250_000, 11), np.full(11, 200_000.0)]
    dist = np.hypot(*(pts[:, None, :] - st[None, :, :]).transpose(2, 0, 1))
    w = interp.adaptive_weights(dist, alpha=5.0, n=20.0, p=interp.Params())
    counts = (w > 0).sum(axis=1)
    assert 12 <= counts.mean() <= 30  # "N is the average number of non-zero weights"


def test_smooth_weights_only_wet_days():
    precip = np.array([[0.0], [10.0], [0.0], [0.0], [20.0]])
    out = interp.smooth(precip, st=5)
    # day 2: taper 1,2,3,2,1 over days 0..4; wet days 1 (weight 2) and 4 (weight 1)
    assert out[2, 0] == pytest.approx((2 * 10 + 1 * 20) / 3)
    assert out[0, 0] == pytest.approx(10.0)  # only day 1 wet within reach (weight 2)
    assert interp.smooth(np.zeros((4, 1)), 5).max() == 0.0


def test_pair_regression_recovers_an_elevation_gradient():
    z = np.array([[0.0, 200.0, 400.0, 800.0, 1200.0]])
    b = 2e-4
    p = np.exp(2 * b * z)  # (p1 − p2)/(p1 + p2) = tanh(b (z1 − z2)) ≈ b·Δz
    w = np.ones_like(z)
    b0, b1 = interp.pair_regression(w, p, z, interp.Params(pairs="ordered"))
    assert b0[0] == pytest.approx(0.0, abs=1e-12)
    assert b1[0] == pytest.approx(b, rel=0.05)
    dry = np.zeros_like(z)
    assert interp.pair_regression(w, dry, z)[1][0] == 0.0


def _setup(n=40, seed=0):
    rng = np.random.default_rng(seed)
    st = rng.uniform(0, 100_000, (n, 2))
    z_st = rng.uniform(0, 1500, n)
    pts = np.array([[50_000.0, 50_000.0], [20_000.0, 80_000.0]])
    dist = np.hypot(*(pts[:, None, :] - st[None, :, :]).transpose(2, 0, 1))
    return dist, z_st


def test_interpolate_day_dry_wet_and_missing():
    dist, z_st = _setup()
    zp = np.array([500.0, 500.0])
    dry = np.zeros(len(z_st))
    assert interp.interpolate_day(dist, zp, z_st, dry, dry).tolist() == [0.0, 0.0]
    wet = np.full(len(z_st), 8.0)
    out = interp.interpolate_day(dist, zp, z_st, wet, wet)
    assert out == pytest.approx([8.0, 8.0])  # no gradient when all stations agree
    missing = np.full(len(z_st), np.nan)
    assert np.isnan(interp.interpolate_day(dist, zp, z_st, missing, missing)).all()


def test_interpolate_day_follows_an_elevation_gradient():
    dist, z_st = _setup(n=60, seed=1)
    precip = 5.0 * np.exp(2 * 3e-4 * z_st)  # wetter uphill
    low = interp.interpolate_day(dist, np.array([100.0, 100.0]), z_st, precip, precip)
    high = interp.interpolate_day(dist, np.array([1400.0, 1400.0]), z_st, precip, precip)
    assert (high > low).all()
    assert interp.interpolate_day(
        dist, np.array([100.0, 100.0]), z_st, precip, precip, interp.Params(f_max=0.0)
    ) == pytest.approx(
        interp.interpolate_day(
            dist, np.array([1400.0, 1400.0]), z_st, precip, precip, interp.Params(f_max=0.0)
        )
    )  # no extrapolation allowed: the same weighted mean


def test_uniform_smoothing_averages_wet_days_within_st():
    precip = np.array([[0.0], [10.0], [0.0], [0.0], [0.0], [0.0], [0.0], [20.0]])
    out = interp.smooth(precip, st=5, mode="uniform")
    # day 3: days 0..7 are within ±5; wet days 1 and 7 → (10 + 20) / 2
    assert out[3, 0] == pytest.approx(15.0)
    assert out[0, 0] == pytest.approx(10.0)  # day 7 is 7 days away: out of reach


def test_top_k_keeps_station_order():
    w = np.array([[0.1, 0.0, 0.9, 0.5]])
    ww, ids = interp.top_k(w, np.array([10, 11, 12, 13]))
    assert ids.tolist() == [[10, 12, 13]] and ww.tolist() == [[0.1, 0.9, 0.5]]


def test_meteoland_regression_matches_its_formula():
    rng = np.random.default_rng(4)
    k = 6
    w = rng.uniform(0.1, 1, (1, k))
    p = rng.uniform(0, 10, (1, k))
    p[0, 2] = 0.0  # a dry station
    z = rng.uniform(0, 1500, (1, k))
    prm = interp.Params.meteoland()
    b0, b1 = interp.pair_regression(w, p, z, prm, n_stations=10)
    # by hand: pairs i > j, n = 10·9/2 = 45 pairs in all, the k·(k−1)/2 here carry the weight
    xs, ys, ws = [], [], []
    for i in range(k):
        for j in range(i):
            s = p[0, i] + p[0, j]
            xs.append(z[0, i] - z[0, j])
            ys.append((p[0, i] - p[0, j]) / s if s > 0 else 0.0)
            ws.append(w[0, i] * w[0, j])
    x, y, wt, n = np.array(xs), np.array(ys), np.array(ws), 45.0
    mx, my = (x * wt).sum() / n, (y * wt).sum() / n
    wn = n / wt.sum() * wt
    b = ((wn * x * y).sum() - n * mx * my) / ((wn * x * x).sum() - n * mx * mx)
    assert b1[0] == pytest.approx(b) and b0[0] == pytest.approx(my - b * mx)
