"""Temporal aggregation: daily ERA5-Land values → weekly features per grid point (ADR-0013).

No leakage: every feature of ISO week w uses days up to the Sunday before w starts (the
"cutoff"). Windows count back from the cutoff: day 1 is that Sunday, so ``p_7d`` covers days
1–7 and ``p_d8_14`` days 8–14. Definitions: docs/data/weekly-table.md.
"""

from datetime import date, timedelta

import polars as pl

FIRST_WEEK = date.fromisocalendar(1997, 1, 1)  # Monday 1996-12-30
SEASON_START_MONTH = 8  # season year August–July (owner's decision, 2026-10-24)

P_WINDOWS = (7, 14, 21, 28, 35)
P_LAGS = ((8, 14), (15, 21), (22, 28), (29, 35))
WET_WINDOWS = (7, 14, 28, 35)
T_WINDOWS = (7, 14, 28)
WET_DAY_MM = 1.0
# Below this 28-day total the window counts as dry: the max-day share is undefined (null) and
# p_28d_dry is set. Same value as the wet-day threshold (owner's decision, 2026-10-24) [INF].
DRY_TOTAL_MM = 1.0

VALUE_COLUMNS = ("p_mm", "tmax_c", "tmin_c")


def check_complete(daily: pl.DataFrame) -> None:
    """Every point must have one row per day over the same range and no missing values."""
    per_point = daily.group_by("point_id").agg(
        pl.len().alias("n"),
        pl.col("date").n_unique().alias("n_unique"),
        pl.col("date").min().alias("first"),
        pl.col("date").max().alias("last"),
    )
    if per_point["first"].n_unique() > 1 or per_point["last"].n_unique() > 1:
        raise ValueError("grid points cover different date ranges")
    span = (per_point["last"][0] - per_point["first"][0]).days + 1
    bad = per_point.filter((pl.col("n") != span) | (pl.col("n_unique") != span))
    if bad.height:
        raise ValueError(f"{bad.height} grid points have missing or duplicated days")
    nulls = daily.select(pl.col(VALUE_COLUMNS).null_count()).row(0)
    if any(nulls):
        raise ValueError(f"missing values in {dict(zip(VALUE_COLUMNS, nulls, strict=True))}")


def season_year() -> pl.Expr:
    d = pl.col("date")
    return (d.dt.year() - (d.dt.month() < SEASON_START_MONTH).cast(pl.Int32)).alias("season")


def daily_features(daily: pl.DataFrame) -> pl.DataFrame:
    """Each row holds the features of windows that end on that day."""
    check_complete(daily)
    p, tmax, tmin, month = pl.col("p_mm"), pl.col("tmax_c"), pl.col("tmin_c"), pl.col("month")
    point, point_season = "point_id", ["point_id", "season"]

    df = daily.sort(point, "date").with_columns(
        season_year(), pl.col("date").dt.month().alias("month")
    )

    def season_mean(values: pl.Expr, months: tuple[int, ...]) -> pl.Expr:
        inside = month.is_in(months)
        total = pl.when(inside).then(values).otherwise(0.0).cum_sum().over(point_season)
        days = inside.cast(pl.Int32).cum_sum().over(point_season)
        return pl.when(days > 0).then(total / days)

    wet = (p >= WET_DAY_MM).cast(pl.Int32)
    df = df.with_columns(
        *[p.rolling_sum(n, min_samples=n).over(point).alias(f"p_{n}d") for n in P_WINDOWS],
        *[
            p.shift(a - 1)
            .rolling_sum(b - a + 1, min_samples=b - a + 1)
            .over(point)
            .alias(f"p_d{a}_{b}")
            for a, b in P_LAGS
        ],
        *[wet.rolling_sum(n, min_samples=n).over(point).alias(f"wet_{n}d") for n in WET_WINDOWS],
        p.rolling_max(28, min_samples=28).over(point).alias("_p_28d_max"),
        *[tmax.rolling_mean(n, min_samples=n).over(point).alias(f"tmax_{n}d") for n in T_WINDOWS],
        *[tmin.rolling_mean(n, min_samples=n).over(point).alias(f"tmin_{n}d") for n in T_WINDOWS],
        p.cum_sum().over(point_season).alias("p_season"),
        *[
            pl.when(month == m).then(p).otherwise(0.0).cum_sum().over(point_season).alias(name)
            for m, name in ((9, "p_sep"), (10, "p_oct"), (11, "p_nov"))
        ],
        season_mean(tmax, (8, 9)).alias("tmax_augsep"),
        season_mean(tmax, (10, 11)).alias("tmax_octnov"),
        # A season is usable only if the data start on or before its first day.
        (
            pl.col("date").min().over(point_season)
            == pl.date(pl.col("season"), SEASON_START_MONTH, 1)
        ).alias("_season_complete"),
    )
    season_cols = ["p_season", "p_sep", "p_oct", "p_nov", "tmax_augsep", "tmax_octnov"]
    return df.with_columns(
        pl.when(pl.col("p_28d") >= DRY_TOTAL_MM)
        .then(pl.col("_p_28d_max") / pl.col("p_28d"))
        .alias("p_28d_maxshare"),
        (pl.col("p_28d") < DRY_TOTAL_MM).alias("p_28d_dry"),
        *[pl.when(pl.col("_season_complete")).then(pl.col(c)).alias(c) for c in season_cols],
    ).drop("_p_28d_max", "_season_complete", "month")


FEATURES = (
    *[f"p_{n}d" for n in P_WINDOWS],
    *[f"p_d{a}_{b}" for a, b in P_LAGS],
    *[f"wet_{n}d" for n in WET_WINDOWS],
    "p_28d_maxshare",
    "p_28d_dry",
    "p_season",
    "p_sep",
    "p_oct",
    "p_nov",
    *[f"tmax_{n}d" for n in T_WINDOWS],
    *[f"tmin_{n}d" for n in T_WINDOWS],
    "tmax_augsep",
    "tmax_octnov",
)


def last_complete_week(last_weather_day: date, today: date) -> date:
    """Monday of the latest ISO week that has ended and whose cutoff has weather data."""
    last_ended = today - timedelta(days=today.isoweekday() + 6)  # Monday of last week
    last_with_weather = last_weather_day + timedelta(days=1)
    last_with_weather -= timedelta(days=last_with_weather.isoweekday() - 1)
    return min(last_ended, last_with_weather)


def point_week_features(daily: pl.DataFrame, first_week: date, last_week: date) -> pl.DataFrame:
    """Weekly features per grid point: the daily features read on each week's cutoff."""
    if first_week.isoweekday() != 1 or last_week.isoweekday() != 1:
        raise ValueError("weeks are identified by their Monday")
    feats = daily_features(daily)
    weekly = (
        feats.filter(pl.col("date").dt.weekday() == 7)
        .with_columns((pl.col("date") + timedelta(days=1)).alias("week_start"))
        .filter(pl.col("week_start").is_between(first_week, last_week))
        .rename({"date": "weather_cutoff"})
    )
    n_weeks = (last_week - first_week).days // 7 + 1
    if weekly["week_start"].n_unique() != n_weeks:
        raise ValueError("weather data do not cover every requested week")
    return weekly.select(
        "point_id",
        "week_start",
        pl.col("week_start").dt.iso_year().alias("iso_year"),
        pl.col("week_start").dt.week().alias("iso_week"),
        "weather_cutoff",
        *[
            pl.col(c).cast(pl.Int16)
            if c.startswith("wet_")
            else pl.col(c)
            if c == "p_28d_dry"
            else pl.col(c).cast(pl.Float32)
            for c in FEATURES
        ],
    )
