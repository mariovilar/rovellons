"""Temporal aggregation: daily → weekly features per grid point."""

from datetime import date, timedelta

import polars as pl
import pytest

from rovellons import weather


def daily(start=date(1996, 8, 1), end=date(1997, 9, 30), points=(1,), p=None, tmax=None, tmin=None):
    days = pl.date_range(start, end, "1d", eager=True).to_list()
    rows = []
    for pid in points:
        for i, d in enumerate(days):
            rows.append(
                {
                    "point_id": pid,
                    "date": d,
                    "p_mm": float(p(d, i, pid)) if p else 1.0,
                    "tmax_c": float(tmax(d)) if tmax else 20.0,
                    "tmin_c": float(tmin(d)) if tmin else 10.0,
                }
            )
    return pl.DataFrame(rows)


def week(df, monday, first=None):
    out = weather.point_week_features(df, first or monday, monday)
    return out.filter(pl.col("week_start") == monday).row(0, named=True)


MON = date(1997, 1, 13)


def test_p7_is_the_previous_iso_week_and_ignores_the_response_week():
    # Rain only on the Monday that opens the response week, and on the Sunday before it.
    def p(d, i, pid):
        return {MON: 100.0, MON - timedelta(days=1): 5.0}.get(d, 0.0)

    df = daily(p=p)
    this = week(df, MON)
    nxt = week(df, MON + timedelta(days=7))
    assert this["weather_cutoff"] == MON - timedelta(days=1)
    assert this["p_7d"] == pytest.approx(5.0)  # no leakage of the 100 mm
    assert nxt["p_7d"] == pytest.approx(100.0)
    assert nxt["p_d8_14"] == pytest.approx(5.0)


def test_rolling_and_lagged_sums_cover_the_right_days():
    df = daily(p=lambda d, i, pid: i)  # day index as rain: every window sum is unique
    row = week(df, MON)
    idx = {
        d: i
        for i, d in enumerate(
            pl.date_range(date(1996, 8, 1), date(1997, 9, 30), "1d", eager=True).to_list()
        )
    }
    cutoff = idx[MON - timedelta(days=1)]

    def back(a, b):  # days a..b before the week, day 1 = cutoff
        return sum(cutoff - k + 1 for k in range(a, b + 1))

    for n in weather.P_WINDOWS:
        assert row[f"p_{n}d"] == pytest.approx(back(1, n))
    for a, b in weather.P_LAGS:
        assert row[f"p_d{a}_{b}"] == pytest.approx(back(a, b))
    assert row["p_35d"] == pytest.approx(
        row["p_7d"] + sum(row[f"p_d{a}_{b}"] for a, b in weather.P_LAGS)
    )


def test_wet_days_use_one_millimetre_inclusive():
    pattern = [0.9, 1.0, 1.1, 0.0, 3.0, 0.99, 1.0]
    df = daily(p=lambda d, i, pid: pattern[(d - MON).days % 7])
    assert week(df, MON)["wet_7d"] == 4


def test_max_share_is_null_when_dry_and_flagged():
    dry_from = MON - timedelta(days=28)
    df = daily(p=lambda d, i, pid: 0.0 if d >= dry_from else 4.0)
    row = week(df, MON)
    assert row["p_28d"] == 0.0
    assert row["p_28d_maxshare"] is None
    assert row["p_28d_dry"] is True

    df = daily(p=lambda d, i, pid: 10.0 if d == MON - timedelta(days=3) else 1.0)
    row = week(df, MON)
    assert row["p_28d_dry"] is False
    assert row["p_28d_maxshare"] == pytest.approx(10.0 / 37.0)

    # 0.6 mm in 28 days is below the 1 mm threshold: still dry.
    df = daily(
        p=lambda d, i, pid: 0.6 if d == MON - timedelta(days=3) else (0.0 if d >= dry_from else 4.0)
    )
    row = week(df, MON)
    assert row["p_28d"] == pytest.approx(0.6)
    assert row["p_28d_maxshare"] is None and row["p_28d_dry"] is True


def test_season_accumulator_spans_new_year_and_resets_on_1_august():
    df = daily()  # 1 mm every day from 1996-08-01
    jan = week(df, MON)
    assert jan["p_season"] == pytest.approx((MON - date(1996, 8, 1)).days)
    aug = week(df, date(1997, 8, 11))  # cutoff 1997-08-10
    assert aug["p_season"] == pytest.approx(10.0)
    jul = week(df, date(1997, 7, 28))  # cutoff 1997-07-27, still the 1996 season
    assert jul["p_season"] == pytest.approx((date(1997, 7, 28) - date(1996, 8, 1)).days)


def test_month_totals_are_to_date_then_closed():
    df = daily()
    mid_oct = week(df, date(1996, 10, 14))  # cutoff Sun 1996-10-13
    assert (mid_oct["p_sep"], mid_oct["p_oct"], mid_oct["p_nov"]) == (30.0, 13.0, 0.0)
    jan = week(df, MON)
    assert (jan["p_sep"], jan["p_oct"], jan["p_nov"]) == (30.0, 31.0, 30.0)


def test_temperature_means():
    def tmax(d):
        return {8: 30.0, 9: 20.0, 10: 15.0, 11: 5.0}.get(d.month, 0.0) + (d.year - 1996)

    df = daily(tmax=tmax, tmin=lambda d: -1.0)
    sep = week(df, date(1996, 9, 9))  # cutoff 1996-09-08: Aug (31 d at 30) + 8 d at 20
    assert sep["tmax_augsep"] == pytest.approx((31 * 30 + 8 * 20) / 39)
    assert sep["tmax_octnov"] is None
    assert sep["tmax_7d"] == pytest.approx(20.0)
    assert sep["tmin_28d"] == pytest.approx(-1.0)
    dec = week(df, date(1996, 12, 2))  # Aug–Sep and Oct–Nov both closed
    assert dec["tmax_augsep"] == pytest.approx((31 * 30 + 30 * 20) / 61)
    assert dec["tmax_octnov"] == pytest.approx((31 * 15 + 30 * 5) / 61)


def test_windows_are_null_until_full():
    df = daily()
    first = weather.point_week_features(df, date(1996, 8, 5), date(1996, 9, 9))
    row = first.filter(pl.col("week_start") == date(1996, 8, 5)).row(0, named=True)
    assert row["p_7d"] is None and row["tmax_7d"] is None
    row = first.filter(pl.col("week_start") == date(1996, 9, 9)).row(0, named=True)
    assert row["p_35d"] == pytest.approx(35.0)


def test_season_features_null_when_data_start_after_1_august():
    df = daily(start=date(1996, 9, 1))
    assert week(df, MON)["p_season"] is None
    assert week(df, date(1997, 8, 11))["p_season"] == pytest.approx(10.0)


def test_points_do_not_mix():
    df = daily(points=(1, 2), p=lambda d, i, pid: 0.0 if pid == 1 else 2.0)
    out = weather.point_week_features(df, MON, MON).sort("point_id")
    assert out["p_7d"].to_list() == [0.0, 14.0]


def test_missing_day_raises():
    df = daily().filter(pl.col("date") != date(1996, 11, 5))
    with pytest.raises(ValueError, match="missing or duplicated"):
        weather.point_week_features(df, MON, MON)


def test_uncovered_week_raises():
    with pytest.raises(ValueError, match="do not cover"):
        weather.point_week_features(daily(end=date(1997, 1, 31)), MON, date(1997, 3, 3))


@pytest.mark.parametrize(
    ("monday", "label"),
    [
        (date(1996, 12, 30), (1997, 1)),
        (date(2020, 12, 28), (2020, 53)),
        (date(2021, 1, 4), (2021, 1)),
    ],
)
def test_iso_labels(monday, label):
    df = daily(start=monday - timedelta(days=40), end=monday + timedelta(days=7))
    row = week(df, monday)
    assert (row["iso_year"], row["iso_week"]) == label


def test_first_week_is_1997_w01():
    assert weather.FIRST_WEEK.isocalendar()[:2] == (1997, 1)


@pytest.mark.parametrize(
    ("last_weather", "today", "expected"),
    [
        (date(2026, 10, 18), date(2026, 10, 24), date(2026, 10, 12)),  # week 12–18 ended
        (date(2026, 10, 10), date(2026, 10, 24), date(2026, 10, 5)),  # weather is the limit
        (date(2026, 10, 25), date(2026, 10, 26), date(2026, 10, 19)),  # Monday: last week ended
    ],
)
def test_last_complete_week(last_weather, today, expected):
    assert weather.last_complete_week(last_weather, today) == expected
