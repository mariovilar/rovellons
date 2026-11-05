"""Pre-registered H1 and H14 rules and their implementation."""

from datetime import date

import numpy as np
import polars as pl
import pytest

from rovellons import hypothesis_tests as ht
from tests.test_models import rows

pytestmark = pytest.mark.filterwarnings("ignore:Bitwise inversion:DeprecationWarning:pygam")


def c(term, est, lo, hi):
    return {"term": term, "estimate": est, "lo": lo, "hi": hi}


def blocks(*specs):
    return [c(t, *s) for t, s in zip(ht.LAG_BLOCKS, specs, strict=True)]


@pytest.mark.parametrize(
    ("specs", "expected"),
    [
        # largest positive in 15–21, clear, block 1–7 smaller
        (
            ((0.2, -0.1, 0.5), (0.4, 0.0, 0.8), (0.9, 0.3, 1.5), (0.1, -0.2, 0.4), (0, -1, 1)),
            "supported",
        ),
        # largest positive in 1–7 and clear
        (
            ((1.0, 0.4, 1.6), (0.4, 0.1, 0.8), (0.2, -0.2, 0.6), (0, -1, 1), (0, -1, 1)),
            "not-supported",
        ),
        # largest positive in 22–28 and clear
        (
            ((0.1, -0.2, 0.4), (0.2, -0.1, 0.5), (0.3, -0.1, 0.7), (0.8, 0.2, 1.4), (0, -1, 1)),
            "not-supported",
        ),
        # nothing clear
        (
            ((0.1, -0.2, 0.4), (0.2, -0.1, 0.5), (0.3, -0.1, 0.7), (0.2, -0.2, 0.6), (0, -1, 1)),
            "inconclusive",
        ),
        # largest positive in 8–14 but not clear; the clear one is 15–21: neither rule fires
        (
            ((0.1, -0.2, 0.4), (0.9, -0.1, 1.9), (0.5, 0.1, 0.9), (0, -1, 1), (0, -1, 1)),
            "inconclusive",
        ),
    ],
)
def test_h1_decision(specs, expected):
    assert ht.h1_decision(blocks(*specs)) == expected


@pytest.mark.parametrize(
    ("step", "interval", "cv", "expected"),
    [
        ((0.8, 0.3, 1.3), (60, 90), (0.30, 0.31), "supported"),
        ((0.8, 0.3, 1.3), (60, 90), (0.32, 0.31), "inconclusive"),  # CV worse than M1
        ((0.8, 0.3, 1.3), (120, 160), (0.30, 0.31), "not-supported as stated"),
        ((0.2, -0.3, 0.7), (60, 90), (0.30, 0.31), "not-supported"),
        ((-0.8, -1.3, -0.3), (60, 90), (0.30, 0.31), "inconclusive"),  # clear negative step
    ],
)
def test_h14_decision(step, interval, cv, expected):
    assert ht.h14_decision(c("step", *step), interval, *cv) == expected


def h_rows(n, seed, lag_block=None, sep_threshold=None):
    df = rows(n, seed=seed, effect=False)
    rng = np.random.default_rng(seed + 100)
    lags = {b: rng.uniform(0, 60, n) for b in ht.LAG_BLOCKS}
    p_sep = rng.uniform(0, 160, n)
    logit = np.full(n, -3.0)
    if lag_block:
        logit += 0.04 * lags[lag_block]
    if sep_threshold:
        logit += 1.5 * (p_sep >= sep_threshold)
    share = 1 / (1 + np.exp(-logit))
    trials = df["n_bg_obsdays"].to_numpy()
    hits = rng.binomial(trials, share)
    months = rng.choice([10, 11, 12], n)
    weeks = pl.Series(
        "week_start", [date(2005 + k % 15, int(months[k]), 3 + k % 20) for k in range(n)]
    )
    return df.with_columns(
        *[pl.Series(b, v) for b, v in lags.items()],
        pl.Series("p_sep", p_sep),
        pl.Series("n_pres_obsdays", hits),
        pl.Series("pres", hits > 0),
        weeks,
    )


def test_h1_finds_the_simulated_lag_block():
    out = ht.run_h1(h_rows(3000, seed=5, lag_block="p_d15_21"), 100.0)
    top = max(out["contrasts"], key=lambda r: r["estimate"])
    assert top["term"] == "p_d15_21" and top["lo"] > 0
    assert out["decision"] == "supported"


def test_h14_profile_finds_the_simulated_breakpoint():
    out = ht.run_h14(h_rows(3000, seed=6, sep_threshold=90), 100.0)
    assert abs(out["best"]["breakpoint_mm"] - 90) <= 10
    assert out["profile_interval_mm"][0] <= 90 <= out["profile_interval_mm"][1]
    assert out["best"]["lo"] > 0
    assert out["decision"] == "not-supported as stated"  # 90 mm: interval misses 60–80


def test_h3a_decision_needs_eight_of_ten_folds():
    folds = range(10)
    clear = {
        "linear": {f: 0.40 for f in folds},
        "log": {f: 0.39 for f in folds},
        "hump": {f: 0.41 for f in folds},
        "spline": {f: 0.395 for f in folds},
    }
    decision, detail = ht.h3a_decision(clear)
    assert decision == "supported: log" and detail["beats_spline"] is True
    # log better than linear in only 7 folds: no single winner
    close = dict(clear, linear={f: 0.39 - 0.001 * (f < 3) + 0.001 * (f >= 3) for f in folds})
    close["log"] = {f: 0.39 for f in folds}
    assert ht.h3a_decision(close)[0] == "inconclusive"


@pytest.mark.parametrize(
    ("b1", "b2", "opt", "beyond", "expected"),
    [
        ((-0.03, -0.05, -0.01), (0.6, 0.3, 0.9), (110, 70, 160), (-0.5, -1, 0), "supported"),
        ((-0.03, -0.05, -0.01), (0.6, 0.3, 0.9), (110, 20, 260), (-0.5, -1, 0), "inconclusive"),
        (
            (-0.03, -0.05, -0.01),
            (0.9, 0.5, 1.3),
            (200, 180, 215),
            (-0.1, -1, 0),
            "not-supported as stated",
        ),
        ((0.01, 0.002, 0.02), (0.1, -0.2, 0.4), None, (0.8, 0.2, 1.4), "not-supported"),
        ((-0.01, -0.03, 0.01), (0.2, -0.1, 0.5), None, (0.1, -0.4, 0.6), "inconclusive"),
    ],
)
def test_h3b_decision(b1, b2, opt, beyond, expected):
    optimum = c("opt", *opt) if opt else None
    out = ht.h3b_decision(c("b1", *b1), c("b2", *b2), optimum, c("d", *beyond), (39.0, 220.0))
    assert out == expected


def test_h3b_recovers_a_simulated_october_hump():
    rng = np.random.default_rng(7)
    n = 6000
    df = rows(n, seed=7, effect=False)
    p_oct = rng.uniform(0, 300, n)
    logit = -3.0 - 0.03 * p_oct + 0.6 * np.sqrt(p_oct)  # optimum (0.6 / 0.06)² = 100 mm
    hits = rng.binomial(df["n_bg_obsdays"].to_numpy(), 1 / (1 + np.exp(-logit)))
    months = rng.choice([11, 12], n)
    weeks = [date(2005 + k % 15, int(months[k]), 3 + k % 20) for k in range(n)]
    data = df.with_columns(
        pl.Series("p_oct", p_oct),
        pl.Series("n_pres_obsdays", hits),
        pl.Series("pres", hits > 0),
        pl.Series("week_start", weeks),
    )
    out = ht.run_h3b(data, 100.0)
    assert out["optimum_mm"]["lo"] <= 100 <= out["optimum_mm"]["hi"]
    assert out["decision"] == "supported"
