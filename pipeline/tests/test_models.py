"""M1 (ADR-0016): weighted Bernoulli expansion, GAM and boosting."""

from datetime import date, timedelta

import numpy as np
import polars as pl
import pytest

from rovellons import metrics, models

# pygam 0.12 negates a bool with `~` (deprecated in Python 3.14); not our code.
pytestmark = pytest.mark.filterwarnings("ignore:Bitwise inversion:DeprecationWarning:pygam")


def rows(n=400, seed=0, effect=True):
    """Synthetic cell-weeks: the share rises with p_28d when ``effect``."""
    rng = np.random.default_rng(seed)
    rain = rng.uniform(0, 150, n)
    trials = rng.integers(1, 6, n)
    share = np.where(rain > 70, 0.25, 0.02) if effect else np.full(n, 0.05)
    hits = rng.binomial(trials, share)
    weeks = [date(2005, 9, 5) + timedelta(weeks=int(k)) for k in rng.integers(0, 520, n)]
    return pl.DataFrame(
        {
            "week_start": weeks,
            "n_pres_obsdays": hits,
            "n_bg_obsdays": trials,
            "p_28d": rain,
            "p_oct": rng.uniform(0, 250, n),
            "wet_28d": rng.integers(0, 15, n).astype(float),
            "p_season": rng.uniform(0, 600, n),
            "tmax_14d": rng.uniform(5, 25, n),
            "tmin_14d": rng.uniform(-2, 12, n),
            "clim_tmax": rng.uniform(12, 24, n),
            "spatial_fold": rng.integers(0, 3, n),
            "env_fold": rng.integers(0, 3, n),
        }
    )


def test_week_phase_is_cyclic_in_zero_one():
    df = pl.DataFrame({"week_start": [date(2001, 1, 1), date(2004, 12, 27), date(2001, 7, 2)]})
    phase = models.with_phase(df)["week_phase"].to_list()
    assert phase[0] == 0.0 and 0.98 < phase[1] < 1.0 and phase[2] == pytest.approx(182 / 365)


def test_expand_keeps_the_binomial_likelihood():
    df = rows(5).with_columns(
        pl.Series("n_pres_obsdays", [0, 1, 2, 0, 3]), pl.Series("n_bg_obsdays", [1, 1, 4, 2, 3])
    )
    X, y, w = models.expand(df)
    assert w.sum() == df["n_bg_obsdays"].sum() and (w > 0).all()
    assert w[y == 1].sum() == 6 and w[y == 0].sum() == 5
    assert X.shape == (len(y), len(models.FEATURES))
    # Weighted Bernoulli log-likelihood equals the binomial one (up to the binomial constant).
    p = 0.3
    bern = (w * np.where(y == 1, np.log(p), np.log(1 - p))).sum()
    hits, n = df["n_pres_obsdays"].to_numpy(), df["n_bg_obsdays"].to_numpy()
    assert bern == pytest.approx((hits * np.log(p) + (n - hits) * np.log(1 - p)).sum())


@pytest.mark.parametrize(
    "make",
    [
        lambda: models.gam_predictor(1.0),
        lambda: models.boost_predictor({"learning_rate": 0.1, "max_depth": 2, "max_iter": 50}),
    ],
)
def test_models_learn_a_rain_effect(make):
    train, test = rows(1500, seed=1), rows(600, seed=2)
    p = make()(train, test)
    assert p.shape == (test.height,) and ((p > 0) & (p < 1)).all()
    y, n = test["n_pres_obsdays"].to_numpy(), test["n_bg_obsdays"].to_numpy()
    const = np.full(test.height, y.sum() / n.sum())
    assert metrics.binomial_deviance(y, n, p) < metrics.binomial_deviance(y, n, const)
    wet = test["p_28d"].to_numpy() > 70
    assert p[wet].mean() > 3 * p[~wet].mean()


def test_tune_picks_the_lowest_deviance():
    data = rows(300, seed=3)
    good = models.gam_predictor(1.0)
    candidates = {"good": good, "bad": lambda train, test: np.full(test.height, 0.9)}
    best, scores = models.tune(data, candidates)
    assert best == "good" and {s["candidate"] for s in scores} == {"good", "bad"}


def test_gam_has_separate_penalties_for_smooths_and_tensor():
    gam = models.gam((1000.0, 0.1))
    lams = [t.lam for t in gam.terms if not t.isintercept]
    assert lams[: len(models.SMOOTH)] == [[1000.0]] * len(models.SMOOTH)
    assert lams[len(models.SMOOTH)] == [[0.1], [0.1]]  # tensor: one per margin
    assert models._pair(5.0) == (5.0, 5.0)


def test_tuned_lams_come_from_the_m1_tuning(tmp_path, monkeypatch):
    monkeypatch.setenv("ROVELLONS_DATA", str(tmp_path))
    with pytest.raises(FileNotFoundError):
        models.tuned_lams()
    (tmp_path / "processed").mkdir(exist_ok=True)  # tuned_lams already made it
    (tmp_path / "processed" / "m1.json").write_text(
        '{"tuning": {"gam": {"chosen_lams": [1000, 1]}}}'
    )
    assert models.tuned_lams() == (1000.0, 1.0)
