"""Forecast rows, M2 predictions, term contributions and pushes (ADR-0021, ADR-0022).

``rows`` builds one row per frozen cell and week from the newest weather; ``predict`` adds the
frozen M2's probability, its 95% interval and the logit contribution of each term group;
``push_baseline`` and ``pushes`` code which inputs push a week above or below the cell's usual
level for that ISO week. Nothing here writes to disk: storing the rows is a later step.

The weather is read from the daily inputs, not from the weekly table: the table stops at the
last week that has ended (``weather.last_complete_week``), while a forecast for week *w* needs
only the weather to the Sunday before *w*, so it can exist while *w* is still running [INF].
"""

from datetime import date, timedelta

import numpy as np
import polars as pl
from pygam.terms import Intercept, LinearTerm, SplineTerm, TensorTerm

from rovellons import frozen, grid, h10, m2, models, paths, splits, weather
from rovellons.ingest import era5land

PUSH_LOGIT = 0.2
PRED_CHUNK_ROWS = 400_000
# Days before a week's Monday that its inputs read (plan 4, Task 1b): the 14-day temperature means
# (``weather.daily_features``) and the 28-day rain sum end on the cutoff, the Sunday before.
TEMP_DAYS = 14
RAIN_DAYS = 28
INPUTS = ("tmax_14d", "tmin_14d", "p_28d", "p_oct", "clim_tmax")
ROW_COLUMNS = (
    "cell",
    "week_start",
    "iso_week",
    "season",
    "n_pres_obsdays",
    "n_bg_obsdays",
    *INPUTS,
)
# Term groups of the frozen M2, in pygam term order: (name, term indices).
TERM_GROUPS = (
    ("c_tmax", (0,)),
    ("c_tmin", (1,)),
    ("c_season", (2,)),  # the week × climate tensor
    ("c_rain", (3, 4)),  # p_28d, sqrt_p_28d
    ("c_october", (5, 6)),  # oct_p, oct_sqrt_p
    ("c_intercept", (7,)),
)
CONTRIBUTIONS = tuple(name for name, _ in TERM_GROUPS)
PUSH_TERMS = ("rain", "october", "tmax", "tmin")
PUSH_COLUMNS = tuple(f"c_{t}" for t in PUSH_TERMS)
INTERVAL_TOL = 1e-12


def last_forecast_week(weather_end: date) -> date:
    """The Monday after the latest Sunday on or before ``weather_end``."""
    sunday = weather_end - timedelta(days=weather_end.isoweekday() % 7)
    return sunday + timedelta(days=1)


# --- rows -----------------------------------------------------------------------------------


def _cell_points(cells: pl.DataFrame, daily: pl.DataFrame) -> pl.DataFrame:
    """``cell``, ``point_id`` of the frozen cells: each cell's nearest grid point among the points
    of ``daily`` (``grid.cell_point_map``, the map ``table.build`` writes for its own cells).

    Computed on each call, so the frozen path does not depend on ``h3r7_cell_point.parquet``
    holding every frozen cell, which a newer GBIF download can break (ADR-0023 open point 2).
    ``era5land.load_daily`` keeps the same points with or without a window of days. [DATA]
    2026-11-17, data clone: 622 points in each window tried (seasons 1996, 2010, 2026) and in the
    whole table; the map equals ``h3r7_cell_point.parquet`` on all 6,455 frozen cells; 0.07–0.09 s
    per call.
    """
    points = daily.select("point_id", "lat", "lon").unique().sort("point_id")
    return grid.cell_point_map(cells["cell"].to_numpy(), points).select("cell", "point_id")


def _counts(first_week: date, last_week: date, cells: pl.DataFrame) -> pl.DataFrame:
    return (
        pl.scan_parquet(paths.processed() / "h3r7_week.parquet")
        .select(pl.col("cell").cast(pl.UInt64), "week_start", "n_pres_obsdays", "n_bg_obsdays")
        .filter(
            pl.col("week_start").is_between(first_week, last_week)
            & pl.col("cell").is_in(cells["cell"].implode())
        )
        .collect()
    )


def _rain_days(first_week: date, last_week: date) -> tuple[date, date]:
    """The days of rain weeks ``first_week`` … ``last_week`` need (``rain_arms.rain_features``):
    from the first cutoff's 28-day window or 1 August of its season (``p_season``, ``p_oct``),
    whichever is earlier, to the last cutoff. Later cutoffs start their windows later."""
    cutoff = first_week - timedelta(days=1)
    season = cutoff.year - (cutoff.month < weather.SEASON_START_MONTH)
    season_start = date(season, weather.SEASON_START_MONTH, 1)
    return min(first_week - timedelta(days=RAIN_DAYS), season_start), last_week - timedelta(days=1)


def _with_rain(rows: pl.DataFrame, first_week: date, last_week: date) -> pl.DataFrame:
    """``rows`` with M2's XEMA rain inputs, computed as ``m2.with_xema_rain`` does but on the
    days ``_rain_days`` only, read once and checked.

    The sums are differences of running sums started on the window's first day instead of the
    file's. In general they can differ from the whole-file sums in the last bits (rounding of a
    float64 running sum of at most ≈ 5·10^4 mm, of order 10^-11 mm, far below the 1e-9 gate on
    ``p``), and they are deterministic: a season's window start is fixed by its first week
    [INF]. They are exactly equal while every value is a multiple of 2^-29 mm and the running
    sums stay within 53 bits: checked on ``rain_xema.nc`` of 2026-11-16 only (largest cell total
    48,938 mm, 45 bits) [DATA]; days appended later by ``extend_xema`` need not keep it."""
    need_first, need_last = _rain_days(first_week, last_week)
    days, rain, cells = m2.xema_daily(need_first, need_last)
    if not days:
        raise ValueError(f"rain_xema.nc has no day from {need_first} to {need_last}")
    if days[-1] < need_last:
        raise ValueError(
            f"rain_xema.nc ends on {days[-1]}; week {last_week} needs rain to {need_last}"
        )
    if days[0] > need_first:
        raise ValueError(
            f"rain_xema.nc starts on {days[0]}; week {first_week} needs rain from {need_first}"
        )
    absent = set(rows["cell"].unique().to_list()) - {int(c) for c in cells}
    if absent:
        raise ValueError(f"{len(absent)} frozen cells are absent from rain_xema.nc")
    return h10.with_rain(rows, days, rain, cells)


def _with_fill(daily: pl.DataFrame, fill: pl.DataFrame, need_last: date) -> pl.DataFrame:
    """``daily`` continued by the Open-Meteo days of ``fill`` (ADR-0024) after its last day, up to
    ``need_last``. Every point of ``daily`` must have every one of those days, which must follow
    ``daily``'s last day without a gap.

    The filled days carry ``p_mm = 0``: ERA5-Land rain is not an M2 input (its rain is XEMA's,
    ``_with_rain``), and ``rows`` keeps only the temperature means of the weekly features."""
    last = daily["date"].max()
    days = (
        fill.filter((pl.col("date") > last) & (pl.col("date") <= need_last))["date"]
        .unique()
        .sort()
        .to_list()
    )
    if not days:
        return daily
    if days != [last + timedelta(days=k + 1) for k in range(len(days))]:
        raise ValueError(f"the temperature fill does not continue the weather after {last}")
    points = daily.select("point_id", "lat", "lon").unique()
    added = points.join(pl.DataFrame({"date": days}), how="cross").join(
        fill.select(pl.col("point_id").cast(daily.schema["point_id"]), "date", "tmax_c", "tmin_c"),
        on=["point_id", "date"],
        how="left",
    )
    if added["tmax_c"].null_count() or added["tmin_c"].null_count():
        raise ValueError("the temperature fill lacks points of the weather")
    added = added.with_columns(pl.lit(0.0).alias("p_mm"))
    return pl.concat([daily, added.select(daily.columns).cast(daily.schema)])


def _check_inputs(rows: pl.DataFrame) -> None:
    """A missing (null or NaN) model input raises, naming the column and its first week."""
    for col in INPUTS:
        bad = rows.filter(pl.col(col).is_null() | pl.col(col).is_nan())
        if bad.height:
            raise ValueError(
                f"missing {col} in {bad.height} rows, first in week {bad['week_start'].min()}"
            )


def _check_cell_weeks(
    base: pl.DataFrame, cells: pl.DataFrame, first_week: date, last_week: date
) -> None:
    """``base`` must hold each frozen cell × week exactly once. ``point_week_features`` checks
    only the weeks over all points, so a point without one Sunday would lose its cells' rows."""
    weeks = pl.DataFrame({"week_start": pl.date_range(first_week, last_week, "1w", eager=True)})
    expected = cells.select("cell").join(weeks, how="cross")
    missing = expected.join(base, on=["cell", "week_start"], how="anti").sort("week_start", "cell")
    if missing.height:
        cell, week = missing.row(0)
        raise ValueError(
            f"{missing.height} cell-weeks have no weather row, first: cell {cell}, week {week}"
        )
    if base.height != expected.height:
        raise ValueError(f"{base.height} rows for {expected.height} cell-weeks (duplicates)")


def rows(first_week: date, last_week: date, fill: pl.DataFrame | None = None) -> pl.DataFrame:
    """One row per frozen cell × week, weeks ``first_week`` … ``last_week`` (Mondays).

    Cells are exactly ``frozen.cells()`` in their sorted order, within each week; rows are sorted
    by week, then cell. Temperatures come from ``era5land.load_daily`` through the cell → point
    map of ``_cell_points``, rain from ``rain_xema.nc``, ``clim_tmax`` from ``frozen.cells()``.
    The counts are the table's, and 0 where the table has no row (weeks after its last week, or a
    frozen cell the table lacks). Rain is ``m2.with_xema_rain``'s, read once and checked. Raises
    ``ValueError`` when the weather or the rain do not reach the Sunday before ``last_week``, when
    a grid point of a frozen cell has no weather, when a cell-week has no weather row, or when a
    model input is missing.

    ``fill`` (ADR-0024): Open-Meteo daily Tmax and Tmin (``point_id``, ``date``, ``tmax_c``,
    ``tmin_c``) for the days after the last ERA5-Land day, appended by ``_with_fill`` before the
    weekly means; days the weeks do not need are ignored.

    Only the days the weeks need are read (plan 4, Task 1b; ADR-0023 decision 14): weather from
    ``TEMP_DAYS`` before ``first_week``, rain from ``_rain_days``, both to the last cutoff.
    [DATA] 2026-11-17, data clone, macOS arm64, against the stored hindcast of 2026-11-16: the
    14-day temperature means equal those of the whole history bit for bit (seasons 1996, 2010,
    2026, leads of 14, 15 and 21 days); ``p`` is bit-identical in all 31 seasons (after run A);
    the ten float columns (``p``, ``p_lo``, ``p_hi``, the contributions, ``p_28d``) are equal in
    seasons 1996, 2010 and 2026, every numeric column in 1996 and 2026. The other columns of the
    other seasons were not compared; that they are equal too is [INF]. One call's peak RSS fell
    from 4.53, 3.99 and 3.81 GB to 0.78, 0.89 and 0.64 GB.
    """
    if first_week.isoweekday() != 1 or last_week.isoweekday() != 1 or last_week < first_week:
        raise ValueError("weeks are identified by their Monday, first_week <= last_week")
    cells = frozen.cells().select("cell", "clim_tmax")
    daily, _ = era5land.load_daily(
        first_week - timedelta(days=TEMP_DAYS), last_week - timedelta(days=1)
    )
    if daily.is_empty():
        raise ValueError("weather data do not cover every requested week")
    if fill is not None and fill.height:
        daily = _with_fill(daily, fill, last_week - timedelta(days=1))
    point_weeks = weather.point_week_features(daily, first_week, last_week).select(
        "point_id", "week_start", "iso_week", "tmax_14d", "tmin_14d"
    )
    cell_points = _cell_points(cells, daily)
    del daily
    no_weather = cell_points.join(point_weeks, on="point_id", how="anti")["point_id"].n_unique()
    if no_weather:
        raise ValueError(f"{no_weather} grid points of frozen cells have no weather")
    base = (
        cell_points.join(point_weeks, on="point_id")
        .join(cells, on="cell", how="left")
        .with_columns(splits.season())
    )
    _check_cell_weeks(base, cells, first_week, last_week)
    counts = _counts(first_week, last_week, cells)
    out = (
        _with_rain(base, first_week, last_week)
        .join(counts, on=["cell", "week_start"], how="left")
        .with_columns(pl.col("n_pres_obsdays", "n_bg_obsdays").fill_null(0).cast(pl.UInt32))
        .select(ROW_COLUMNS)
        .sort("week_start", "cell")
    )
    _check_inputs(out)
    return out


# --- predictions ----------------------------------------------------------------------------


def _check_terms(model: frozen.FrozenM2) -> None:
    """The frozen M2 must have the terms ``TERM_GROUPS`` assumes, on ``models.features``'s
    columns: smooths of the two temperatures, the week × climate tensor, four linear rain terms
    and the intercept."""
    gam = model.gam
    terms = list(gam.terms)
    n_smooth = len(model.smooth)
    expected = [
        (SplineTerm, [0]),
        (SplineTerm, [1]),
        (TensorTerm, [n_smooth, n_smooth + 1]),
        *[(LinearTerm, [n_smooth + 2 + j]) for j in range(len(models.LINEAR))],
        (Intercept, []),
    ]
    got = [
        (type(t), [] if t.feature is None else [int(f) for f in np.atleast_1d(t.feature)])
        for t in terms
    ]
    if (
        model.smooth != ["tmax_14d", "tmin_14d"]
        or models.LINEAR != ("p_28d", "sqrt_p_28d", "oct_p", "oct_sqrt_p")
        or len(got) != len(expected)
        or any(g[0] is not e[0] or g[1] != e[1] for g, e in zip(got, expected, strict=True))
    ):
        raise ValueError(
            f"the model's terms differ from M2's: {[t.__class__.__name__ for t in terms]}"
        )
    indices = np.concatenate([gam.terms.get_coef_indices(i) for i in range(len(terms))])
    if not np.array_equal(np.sort(indices), np.arange(len(gam.coef_))):
        raise ValueError("the model's terms do not cover its coefficients once each")


def _predict_chunk(gam, X: np.ndarray) -> dict[str, np.ndarray]:
    """``p`` exactly as ``gam.predict_proba``, ``p_lo``/``p_hi`` exactly as
    ``gam.confidence_intervals(X, width=0.95)``, sharing one model matrix."""
    M = gam._modelmat(X)  # what predict_proba and confidence_intervals build
    lp = gam._linear_predictor(modelmat=M)
    p = gam.link.mu(lp, gam.distribution)
    ci = gam._get_quantiles(X, width=0.95, quantiles=None, modelmat=M, lp=lp, prediction=False)
    out = {"p": p, "p_lo": ci[:, 0], "p_hi": ci[:, 1]}
    for name, idx in TERM_GROUPS:
        cols = np.concatenate([gam.terms.get_coef_indices(i) for i in idx])
        out[name] = np.asarray(M[:, cols] @ gam.coef_[cols]).ravel()
    return out


def predict(rows: pl.DataFrame, model: frozen.FrozenM2) -> pl.DataFrame:
    """``rows`` with ``p``, ``p_lo``, ``p_hi`` and the logit contributions ``CONTRIBUTIONS``.

    ``p`` equals ``gam.predict_proba``. For a ``LogisticGAM``, pygam's
    ``confidence_intervals(X, width=0.95)`` returns probabilities: the 2.5% and 97.5% normal
    quantiles of the linear predictor (``lp ± 1.96·se``, covariance ``statistics_["cov"]``)
    passed through the inverse logit (pygam ``_get_quantiles``, ``xform=True``; checked on the
    frozen M2, 2026-11-13) [INF]. Since ``lp − 1.96·se <= lp <= lp + 1.96·se``, a bound can
    cross ``p`` only by rounding in the inverse logit; ``p_lo <= p <= p_hi`` is enforced by
    clipping a crossing of at most ``INTERVAL_TOL`` and raising on a larger one. None occurred on
    the frozen M2's training rows [DATA].

    Contributions are on the logit scale, one per term group of ``TERM_GROUPS`` (model matrix
    columns of the group times their coefficients); they sum to ``logit(p)`` up to rounding.
    Rows are processed in chunks of ``PRED_CHUNK_ROWS``.
    """
    _check_terms(model)
    parts = []
    for start in range(0, rows.height, PRED_CHUNK_ROWS):
        X = models.features(rows.slice(start, PRED_CHUNK_ROWS), model.smooth)
        parts.append(_predict_chunk(model.gam, X))
    cols = ("p", "p_lo", "p_hi", *CONTRIBUTIONS)
    out = {c: np.concatenate([part[c] for part in parts]) if parts else np.empty(0) for c in cols}
    p, lo, hi = out["p"], out["p_lo"], out["p_hi"]
    n_nan = {c: int(np.isnan(out[c]).sum()) for c in ("p", "p_lo", "p_hi")}
    if any(n_nan.values()):
        raise ValueError(f"NaN predictions: {n_nan}")
    worst = max(float(np.max(lo - p, initial=0.0)), float(np.max(p - hi, initial=0.0)))
    if worst > INTERVAL_TOL:
        raise ValueError(f"the 95% interval misses p by {worst:.3g}")
    out["p_lo"], out["p_hi"] = np.minimum(lo, p), np.maximum(hi, p)
    return rows.with_columns(pl.Series(c, out[c], dtype=pl.Float64) for c in cols)


# --- pushes ---------------------------------------------------------------------------------


def push_baseline(train_preds: pl.DataFrame) -> pl.DataFrame:
    """Mean of ``PUSH_COLUMNS`` per ``cell`` × ``iso_week`` over seasons ≤ 2022 (training)."""
    return (
        train_preds.filter(pl.col("season") <= frozen.SEASONS_MAX)
        .group_by("cell", "iso_week")
        .agg(pl.col(PUSH_COLUMNS).mean())
        .sort("cell", "iso_week")
    )


def _with_week_53(baseline: pl.DataFrame) -> pl.DataFrame:
    """Add ISO week 53 for cells that lack it: the mean of the cell's weeks 52 and 1 [INF]."""
    has_53 = baseline.filter(pl.col("iso_week") == 53).select("cell")
    fill = (
        baseline.filter(pl.col("iso_week").is_in([52, 1]))
        .join(has_53, on="cell", how="anti")
        .group_by("cell")
        .agg(pl.len().alias("_n"), pl.col(PUSH_COLUMNS).mean())
        .filter(pl.col("_n") == 2)
        .select(
            "cell", pl.lit(53).cast(baseline["iso_week"].dtype).alias("iso_week"), *PUSH_COLUMNS
        )
    )
    return pl.concat([baseline, fill])


def pushes(preds: pl.DataFrame, baseline: pl.DataFrame) -> pl.DataFrame:
    """``preds`` with ``push: UInt8 = Σ_k (s_k + 1)·3^k``, k over ``PUSH_TERMS`` in order.

    ``s_k`` is +1 if the contribution minus its ``push_baseline`` is above ``PUSH_LOGIT``, −1 if
    it is below −``PUSH_LOGIT``, else 0. A row whose cell × ISO week has no baseline raises,
    except ISO week 53 (only some years have one), which falls back to the mean of the cell's
    weeks 52 and 1 [INF].
    """
    base = _with_week_53(baseline).rename({c: f"_b_{c}" for c in PUSH_COLUMNS})
    joined = preds.join(
        base.with_columns(pl.col("iso_week").cast(preds["iso_week"].dtype)),
        on=["cell", "iso_week"],
        how="left",
        maintain_order="left",
    )
    missing = joined.filter(pl.col(f"_b_{PUSH_COLUMNS[0]}").is_null())
    if missing.height:
        first = missing.row(0, named=True)
        raise ValueError(
            f"{missing.height} rows have no push baseline, e.g. cell {first['cell']}, "
            f"ISO week {first['iso_week']}"
        )
    code = pl.lit(0, dtype=pl.Int32)
    for k, c in enumerate(PUSH_COLUMNS):
        d = pl.col(c) - pl.col(f"_b_{c}")
        s = pl.when(d > PUSH_LOGIT).then(1).when(d < -PUSH_LOGIT).then(-1).otherwise(0)
        code = code + (s + 1) * 3**k
    return joined.with_columns(code.cast(pl.UInt8).alias("push")).drop(
        f"_b_{c}" for c in PUSH_COLUMNS
    )
