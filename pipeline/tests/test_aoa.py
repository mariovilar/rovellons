"""Area of applicability of the frozen M2 (ADR-0008): dissimilarity index and threshold."""

from datetime import date, timedelta

import numpy as np
import polars as pl
import pytest
from scipy.spatial.distance import cdist

from rovellons import aoa

FREE = ("tmax_14d", "tmin_14d", "p_28d", "p_oct", "clim_tmax")  # inputs a row sets freely


def _rows(n: int, seed: int, n_folds: int = 4) -> pl.DataFrame:
    """Rows with the forecast inputs; weeks in September–December, some in November–December."""
    rng = np.random.default_rng(seed)
    weeks = [date(2020, 9, 7) + timedelta(weeks=int(i)) for i in rng.integers(0, 16, n)]
    tmax = rng.normal(22, 4, n)
    return pl.DataFrame(
        {
            "week_start": weeks,
            "tmax_14d": tmax,
            "tmin_14d": tmax - 8 + rng.normal(0, 1, n),
            "p_28d": rng.gamma(2, 20, n),
            "p_oct": rng.gamma(2, 30, n),
            "clim_tmax": rng.normal(20, 2, n),
            "spatial_fold": rng.integers(0, n_folds, n),
        }
    )


def _brute_cross_fold(z: np.ndarray, folds: np.ndarray) -> np.ndarray:
    d = cdist(z, z)
    d[folds[:, None] == folds[None, :]] = np.inf
    return d.min(axis=1)


def test_training_point_has_zero_di():
    train = _rows(200, 1)
    model = aoa.fit(train)
    assert aoa.di(model, train.head(1))[0] == 0.0
    assert np.all(aoa.di(model, train) == 0.0)


def test_far_point_outside():
    train = _rows(200, 1)
    model = aoa.fit(train)
    # 100 SDs away on every axis a row sets freely; the week axes are bounded (sin, cos)
    idx = [aoa.AOA_VARS.index("oct_p" if col == "p_oct" else col) for col in FREE]
    shifted = [
        pl.lit(model.mean[j] + 100 * model.sd[j]).alias(col)
        for col, j in zip(FREE, idx, strict=True)
    ]
    november = pl.lit(date(2020, 11, 2)).alias("week_start")  # oct_p equals p_oct
    far = train.head(1).with_columns(november, *shifted)
    z = (aoa.features(far)[0] - model.mean) / model.sd
    assert z[idx] == pytest.approx(np.full(len(idx), 100.0))
    assert not aoa.inside(model, far)[0]
    assert aoa.inside(model, train).all()


def test_threshold_definition():
    v = np.array([1.0, 2.0, 3.0, 4.0, 10.0]) / 2.5
    q25, q75 = np.percentile(v, 25), np.percentile(v, 75)
    assert aoa.threshold(v) == q75 + 1.5 * (q75 - q25)

    train = _rows(150, 2)
    model = aoa.fit(train)
    x = aoa.features(train)
    z = (x - x.mean(axis=0)) / x.std(axis=0)
    pairs = cdist(z, z)[np.triu_indices(len(z), k=1)]
    d_mean = pairs.mean()
    tdi = _brute_cross_fold(z, train["spatial_fold"].to_numpy()) / d_mean
    q25, q75 = np.percentile(tdi, 25), np.percentile(tdi, 75)
    assert model.d_mean == pytest.approx(d_mean, rel=1e-12)
    assert model.threshold == pytest.approx(q75 + 1.5 * (q75 - q25), rel=1e-12)


def test_cross_fold_neighbour_excludes_own_fold():
    z = np.array([[0.0, 0.0], [0.0, 0.0], [3.0, 4.0], [6.0, 8.0]])
    folds = np.array([0, 0, 1, 1])
    np.testing.assert_array_equal(aoa.cross_fold_distances(z, folds), [5.0, 5.0, 5.0, 10.0])

    train = _rows(120, 3)
    point = _rows(1, 99).with_columns(pl.lit(9, dtype=pl.Int64).alias("spatial_fold"))
    twin = pl.concat([point, point])  # two identical points, both in fold 9
    train = pl.concat([train, twin])
    x = aoa.features(train)
    z = (x - x.mean(axis=0)) / x.std(axis=0)
    got = aoa.cross_fold_distances(z, train["spatial_fold"].to_numpy())
    assert np.all(got[-2:] > 0)
    np.testing.assert_allclose(got, _brute_cross_fold(z, train["spatial_fold"].to_numpy()))


def test_single_fold_raises():
    with pytest.raises(ValueError, match="fold"):
        aoa.fit(_rows(50, 4, n_folds=1))


def test_zero_sd_predictor_raises():
    train = _rows(50, 4).with_columns(pl.lit(20.0).alias("clim_tmax"))
    with pytest.raises(ValueError, match="clim_tmax"):
        aoa.fit(train)


@pytest.mark.parametrize("bad", [None, float("nan"), float("inf")])
def test_missing_predictor_raises(bad):
    model = aoa.fit(_rows(50, 5))
    rows = _rows(10, 6).with_columns(
        pl.when(pl.int_range(pl.len()) == 3).then(bad).otherwise(pl.col("p_28d")).alias("p_28d")
    )
    with pytest.raises(ValueError, match="p_28d"):
        aoa.inside(model, rows)
    with pytest.raises(ValueError, match="p_28d"):
        aoa.fit(rows)


def test_di_matches_brute_force_across_chunks(monkeypatch):
    train = _rows(100, 7)
    model = aoa.fit(train)
    query = _rows(53, 8)
    monkeypatch.setattr(aoa, "CHUNK_ROWS", 10)
    z = (aoa.features(query) - model.mean) / model.sd
    expected = cdist(z, model.train).min(axis=1) / model.d_mean
    np.testing.assert_allclose(aoa.di(model, query), expected, rtol=1e-12)
    np.testing.assert_array_equal(aoa.inside(model, query), expected <= model.threshold)


def test_save_load_round_trip(tmp_path, monkeypatch):
    monkeypatch.setenv("ROVELLONS_DATA", str(tmp_path / "root"))
    model = aoa.fit(_rows(80, 9))
    assert aoa.aoa_path() == tmp_path / "root" / "forecast" / "model" / "aoa.npz"
    aoa.save(model)
    back = aoa.load()
    for name in ("mean", "sd", "train"):
        np.testing.assert_array_equal(getattr(back, name), getattr(model, name))
    assert (back.d_mean, back.threshold) == (model.d_mean, model.threshold)
    assert [p.name for p in aoa.aoa_path().parent.iterdir()] == ["aoa.npz"]


def test_load_refuses_other_variables(tmp_path, monkeypatch):
    path = tmp_path / "aoa.npz"
    aoa.save(aoa.fit(_rows(80, 9)), path)
    monkeypatch.setattr(aoa, "AOA_VARS", (*aoa.AOA_VARS[:-1], "elevation"))
    with pytest.raises(ValueError, match="variables"):
        aoa.load(path)
