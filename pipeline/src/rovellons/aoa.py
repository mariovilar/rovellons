"""Area of applicability of the frozen M2 (ADR-0008): which cell-weeks lie outside its training.

ADR-0008 requires maps to carry an area-of-applicability mask. ``docs/modeling/validation.md``
gives the reason (more predictors widened the area climatically unlike the training data, and
the models overestimated productivity on the coast; thesis Ch. I, §3.3, p. 52 [@morera2024phd]
`[THESIS]`) and names the approach: Meyer & Pebesma 2021, a dissimilarity index to the training
data in predictor space `[INF]`. That paper has no citekey or note in ``docs/literature/`` yet,
so nothing here is claimed about it beyond that sentence.

The choices below are this project's `[INF]`:

- predictors ``AOA_VARS``: M2's inputs, with the week phase as its sine and cosine;
- standardised with the training mean and the population SD (``ddof=0``), equal weights;
- training points: the rows ``frozen.fit_m2`` fits on (``frozen.training_rows``);
- ``d_mean``: mean Euclidean distance over all pairs of distinct training points;
- DI of a point: distance to the nearest training point / ``d_mean``;
- training DI: distance to the nearest training point in another ``spatial_fold`` / ``d_mean``;
- threshold: ``Q75 + 1.5·IQR`` of the training DI (numpy ``percentile``, linear); inside when
  ``DI <= threshold``.

A row with a missing or non-finite predictor raises: it is never marked inside or outside.
"""

import math
from dataclasses import dataclass
from pathlib import Path

import numpy as np
import polars as pl
from scipy.spatial.distance import pdist
from sklearn.neighbors import NearestNeighbors

from rovellons import models, paths

AOA_VARS = ("tmax_14d", "tmin_14d", "p_28d", "oct_p", "week_sin", "week_cos", "clim_tmax")
CHUNK_ROWS = 400_000  # rows standardised and queried at a time in ``di``


@dataclass(frozen=True)
class AOA:
    mean: np.ndarray
    sd: np.ndarray
    train: np.ndarray  # standardised training points, one row each
    d_mean: float
    threshold: float


def aoa_path() -> Path:
    return paths.data_root() / "forecast" / "model" / "aoa.npz"


def features(rows: pl.DataFrame) -> np.ndarray:
    """The ``AOA_VARS`` columns as floats; ``week_phase`` and ``oct_p`` as in ``models.DERIVED``.

    Raises ``ValueError`` naming the predictors that are missing or non-finite.
    """
    derived = [models.DERIVED[c].alias(c) for c in ("week_phase", "oct_p") if c not in rows.columns]
    angle = 2 * math.pi * pl.col("week_phase")
    x = (
        rows.with_columns(derived)
        .with_columns(angle.sin().alias("week_sin"), angle.cos().alias("week_cos"))
        .select(pl.col(AOA_VARS).cast(pl.Float64))
        .to_numpy()
    )
    bad = (~np.isfinite(x)).sum(axis=0)
    if bad.any():
        counts = {v: int(n) for v, n in zip(AOA_VARS, bad, strict=True) if n}
        raise ValueError(f"missing or non-finite predictors (rows per column): {counts}")
    return x


def _index(points: np.ndarray) -> NearestNeighbors:
    """Exact Euclidean nearest neighbour (a k-d tree, not the dot-product shortcut)."""
    return NearestNeighbors(n_neighbors=1, algorithm="kd_tree").fit(points)


def cross_fold_distances(z: np.ndarray, folds: np.ndarray) -> np.ndarray:
    """For each point, the distance to the nearest point of ``z`` in another fold."""
    labels = np.unique(folds)
    if len(labels) < 2:
        raise ValueError(f"cross-fold neighbours need at least two folds, got {labels.tolist()}")
    out = np.empty(len(z))
    for fold in labels:
        own = folds == fold
        out[own] = _index(z[~own]).kneighbors(z[own])[0][:, 0]
    return out


def threshold(train_di: np.ndarray) -> float:
    """``Q75 + 1.5·IQR`` of the training DI."""
    q75, q25 = np.percentile(train_di, 75), np.percentile(train_di, 25)
    return float(q75 + 1.5 * (q75 - q25))


def fit(train_rows: pl.DataFrame, fold_col: str = "spatial_fold") -> AOA:
    x = features(train_rows)
    n_null = train_rows[fold_col].null_count()
    if n_null:
        raise ValueError(f"{n_null} training rows have no {fold_col}")
    constant = [v for v, r in zip(AOA_VARS, np.ptp(x, axis=0), strict=True) if r == 0]
    if constant:
        raise ValueError(f"predictors with zero SD in training: {constant}")
    mean, sd = x.mean(axis=0), x.std(axis=0)
    z = (x - mean) / sd
    d_mean = float(pdist(z).mean())  # the condensed pair distances, i < j
    train_di = cross_fold_distances(z, train_rows[fold_col].to_numpy()) / d_mean
    return AOA(mean, sd, z, d_mean, threshold(train_di))


def di(model: AOA, rows: pl.DataFrame) -> np.ndarray:
    """Dissimilarity index of each row; one neighbour index, rows in chunks of ``CHUNK_ROWS``."""
    nn = _index(model.train)
    out = np.empty(rows.height)
    for start in range(0, rows.height, CHUNK_ROWS):
        z = (features(rows.slice(start, CHUNK_ROWS)) - model.mean) / model.sd
        out[start : start + len(z)] = nn.kneighbors(z)[0][:, 0]
    out /= model.d_mean
    return out


def inside(model: AOA, rows: pl.DataFrame) -> np.ndarray:
    return di(model, rows) <= model.threshold


def save(model: AOA, path: Path | None = None) -> None:
    """Write ``model`` and ``AOA_VARS`` to ``path`` (default ``aoa_path()``) atomically."""
    path = aoa_path() if path is None else path
    path.parent.mkdir(parents=True, exist_ok=True)
    part = path.with_name(path.name + ".part")
    with open(part, "wb") as f:
        np.savez(
            f,
            mean=model.mean,
            sd=model.sd,
            train=model.train,
            d_mean=np.float64(model.d_mean),
            threshold=np.float64(model.threshold),
            vars=np.array(AOA_VARS),
        )
    part.replace(path)


def load(path: Path | None = None) -> AOA:
    """Read a model written by ``save``; refuse one built on other variables than ``AOA_VARS``."""
    path = aoa_path() if path is None else path
    # The file is opened here so it is closed also when numpy cannot read it (a truncated zip).
    with open(path, "rb") as fh, np.load(fh, allow_pickle=False) as f:
        stored = tuple(str(v) for v in f["vars"])
        if stored != AOA_VARS:
            raise ValueError(f"{path} was built on the variables {stored}, not {AOA_VARS}")
        return AOA(f["mean"], f["sd"], f["train"], float(f["d_mean"]), float(f["threshold"]))
