"""Partial effects of M1 and the effort-covariate sensitivity model."""

import numpy as np
import polars as pl
import pytest

from rovellons import effects, models
from tests.test_models import rows

pytestmark = pytest.mark.filterwarnings("ignore:Bitwise inversion:DeprecationWarning:pygam")


@pytest.fixture(scope="module")
def data():
    return rows(2000, seed=4).with_columns((pl.col("n_pres_obsdays") > 0).alias("pres"))


def test_contrast_matches_partial_dependence(data):
    gam = effects.fit_main(data, lam=10.0)
    X = models.features(data)
    x_lo, x_hi = np.median(X, axis=0), np.median(X, axis=0)
    x_lo[0], x_hi[0] = 20.0, 120.0
    c = effects.contrast(gam, 0, x_lo, x_hi)
    pd = gam.partial_dependence(term=0, X=np.vstack([x_lo, x_hi]))
    assert c["estimate"] == pytest.approx(pd[1] - pd[0])
    assert c["lo"] < c["estimate"] < c["hi"]


def test_rain_effect_is_positive_in_both_models(data):
    main_gam = effects.fit_main(data, 10.0)
    main = effects.summary_contrasts(main_gam, models.features(data))
    sens = effects.summary_contrasts(effects.fit_effort(data, 10.0), effects.effort_matrix(data))
    rain = "28-day rain (P + √P)"
    by_term = {c["term"]: c for c in main}
    assert effects.direction(by_term[rain]) == "+"
    assert effects.direction(next(c for c in sens if c["term"] == rain)) == "+"
    # No effect was simulated for p_season.
    assert effects.direction(by_term["p_season"]) == "0"
    smooths = effects.smooth_summary(main_gam, models.features(data))
    assert len(smooths[0]["curve"]["x"]) == effects.GRID_POINTS


def test_effort_term_is_unpenalised_and_positive(data):
    sens = effects.fit_effort(data, lam=1000.0)
    effort_idx = len(models.SMOOTH) + 1 + len(models.LINEAR)
    assert sens.terms[effort_idx].penalties == [None]
    coef = sens.coef_[sens.terms.get_coef_indices(effort_idx)][0]
    assert coef > 0.3  # more fungal observer-days, more chance of a recorded presence


def test_direction():
    assert effects.direction({"lo": 0.1, "hi": 0.5}) == "+"
    assert effects.direction({"lo": -0.5, "hi": -0.1}) == "−"
    assert effects.direction({"lo": -0.1, "hi": 0.5}) == "0"


def test_joint_contrast_adds_estimates_and_uses_covariance(data):
    gam = effects.fit_main(data, lam=10.0)
    X = models.features(data)
    x_lo, x_hi = np.median(X, axis=0), np.median(X, axis=0)
    tmax, tmin = models.SMOOTH.index("tmax_14d"), models.SMOOTH.index("tmin_14d")
    x_hi[tmax] += 5.0
    x_hi[tmin] += 5.0
    a, b = effects.contrast(gam, tmax, x_lo, x_hi), effects.contrast(gam, tmin, x_lo, x_hi)
    both = effects.contrast(gam, (tmax, tmin), x_lo, x_hi)
    assert both["estimate"] == pytest.approx(a["estimate"] + b["estimate"])
    assert both["hi"] - both["lo"] > 0


def test_temperature_contrasts_stay_inside_the_data(data):
    out = effects.temperature_contrasts(effects.fit_main(data, 10.0), models.features(data))
    assert [c["term"] for c in out] == ["warmer (mean T)", "wider diurnal range"]
    assert all(c["x_lo"] < c["x_hi"] for c in out)


def test_phenology_reports_fitted_and_observed_by_month(data):
    out = effects.phenology(effects.fit_main(data, 10.0), data)
    assert {r["group"] for r in out} == {"coldest fifth", "warmest fifth"}
    assert all(0 < r["fitted"] < 1 and 1 <= r["month"] <= 12 for r in out)


def test_contrast_rows_differ_only_in_the_contrasted_inputs(data):
    gam = effects.fit_main(data, lam=10.0)
    X = models.features(data)
    n_s = len(models.SMOOTH)
    rain = effects.linear_contrast(gam, X, "rain", models.RAIN)
    lo, hi = np.array(rain["row_lo"]), np.array(rain["row_hi"])
    p_col = n_s + 2 + models.LINEAR.index("p_28d")
    assert np.flatnonzero(lo != hi).tolist() == [p_col, p_col + 1]  # P and √P together
    assert hi[p_col + 1] == pytest.approx(np.sqrt(hi[p_col]))
    warm = effects.temperature_contrasts(gam, X)[0]
    lo, hi = np.array(warm["row_lo"]), np.array(warm["row_hi"])
    tmax, tmin = models.SMOOTH.index("tmax_14d"), models.SMOOTH.index("tmin_14d")
    assert np.flatnonzero(lo != hi).tolist() == [tmax, tmin]
    assert (hi[tmax] - hi[tmin]) == pytest.approx(lo[tmax] - lo[tmin])  # same diurnal range
