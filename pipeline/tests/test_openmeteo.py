"""Open-Meteo temperature tail (ADR-0024): daily reduction, offsets, the stored tail and the fill.
No network: ``_get`` is replaced by synthetic answers and pauses are skipped."""

import json
from datetime import date, timedelta

import polars as pl
import pytest

from rovellons.ingest import openmeteo as om


def _location(start: date, hours: list[float | None]) -> dict:
    """One location of an Open-Meteo answer: hourly values from 00 UTC of ``start``."""
    stamps = [
        f"{(start + timedelta(days=h // 24)).isoformat()}T{h % 24:02d}:00"
        for h in range(len(hours))
    ]
    return {"elevation": 500.0, "hourly": {"time": stamps, "temperature_2m": hours}}


def test_weight_counts_a_call_per_point_and_two_weeks():
    assert om.weight(50, 8) == 50
    assert om.weight(50, 28) == 100
    assert om.weight(2, 91) == pytest.approx(13.0)


def test_daily_extremes_keep_only_days_with_24_hours():
    day = date(2026, 11, 20)
    hours = [float(h) for h in range(24)] + [5.0, None, *[1.0] * 22] + [3.0] * 10
    out = om.daily_extremes([_location(day, hours)], [7])
    # day 1: 0..23; day 2 lacks one value; day 3 has 10 hours only
    assert out.to_dicts() == [{"point_id": 7, "date": day, "tmax_c": 23.0, "tmin_c": 0.0}]
    with pytest.raises(ValueError, match="expected 2 locations"):
        om.daily_extremes([_location(day, hours)], [7, 8])


def test_offsets_are_mean_differences_over_shared_days():
    d1, d2, d3 = date(2024, 9, 1), date(2024, 9, 2), date(2024, 9, 3)
    ifs = pl.DataFrame(
        {
            "point_id": [1, 1, 1, 2],
            "date": [d1, d2, d3, d1],
            "tmax_c": [21.0, 23.0, 99.0, 10.0],
            "tmin_c": [10.0, 12.0, 99.0, 0.0],
        }
    )
    era = pl.DataFrame(
        {
            "point_id": [1, 1, 2],
            "date": [d1, d2, d1],
            "tmax_c": [20.0, 21.0, 11.0],
            "tmin_c": [11.0, 12.0, 1.0],
        }
    )
    out = om.offsets(ifs, era)
    assert out.to_dicts() == [
        {"point_id": 1, "tmax_k": 1.5, "tmin_k": -0.5, "n_days": 2},
        {"point_id": 2, "tmax_k": -1.0, "tmin_k": -1.0, "n_days": 1},
    ]


def test_correct_subtracts_offsets_and_drops_points_without_them():
    ifs = pl.DataFrame(
        {
            "point_id": [1, 2],
            "date": [date(2026, 11, 1)] * 2,
            "tmax_c": [20.0, 20.0],
            "tmin_c": [10.0, 10.0],
        }
    )
    offs = pl.DataFrame({"point_id": [1], "tmax_k": [0.5], "tmin_k": [-1.0]})
    assert om.correct(ifs, offs).to_dicts() == [
        {"point_id": 1, "date": date(2026, 11, 1), "tmax_c": 19.5, "tmin_c": 11.0}
    ]


def _tail(days: list[date], points=(1, 2), base: float = 10.0) -> pl.DataFrame:
    rows = [
        {"point_id": p, "date": d, "tmax_c": base + i, "tmin_c": base - 5 + i, "fetched_at": None}
        for i, d in enumerate(days)
        for p in points
    ]
    return pl.DataFrame(rows, schema=om.TAIL_SCHEMA)


def test_merge_tail_replaces_fetched_days_and_drops_old_ones():
    today = date(2026, 12, 1)
    old = _tail([date(2026, 9, 1), date(2026, 11, 28), date(2026, 11, 29)])
    new = _tail([date(2026, 11, 29), date(2026, 11, 30)], base=30.0)
    out = om.merge_tail(old, new, today)
    assert sorted(set(out["date"].to_list())) == [
        date(2026, 11, 28),
        date(2026, 11, 29),
        date(2026, 11, 30),
    ]
    assert out.filter(pl.col("date") == date(2026, 11, 29))["tmax_c"].to_list() == [30.0, 30.0]


def test_fill_takes_consecutive_complete_days_up_to_k_max_and_until():
    after = date(2026, 11, 20)
    tail = _tail([after + timedelta(days=k) for k in range(1, 8)])
    days = lambda df: sorted(set(df["date"].to_list()))  # noqa: E731
    assert days(om.fill(after, date(2026, 11, 30), [1, 2], tail)) == [
        after + timedelta(days=k) for k in range(1, om.K_MAX + 1)
    ]
    assert days(om.fill(after, date(2026, 11, 22), [1, 2], tail)) == [
        date(2026, 11, 21),
        date(2026, 11, 22),
    ]
    assert om.fill(after, after, [1, 2], tail).is_empty()
    # a day without point 2 stops the fill there
    holed = tail.filter(~((pl.col("date") == date(2026, 11, 23)) & (pl.col("point_id") == 2)))
    assert days(om.fill(after, date(2026, 11, 30), [1, 2], holed)) == [
        date(2026, 11, 21),
        date(2026, 11, 22),
    ]
    # a tail that starts later than after + 1 fills nothing
    assert om.fill(date(2026, 11, 18), date(2026, 11, 30), [1, 2], tail).is_empty()
    # only the requested points are returned
    assert set(om.fill(after, date(2026, 11, 30), [1], tail)["point_id"]) == {1}


def test_fill_without_a_tail_file_is_empty(frozen_dir):
    assert om.fill(date(2026, 11, 20), date(2026, 11, 30), [1]).is_empty()


def _write_offsets(model: str = om.MODEL) -> None:
    om.offsets_path().parent.mkdir(parents=True, exist_ok=True)
    points = [
        {
            "point_id": 1,
            "lat": 41.1,
            "lon": 1.5,
            "elevation_m": 400.0,
            "tmax_k": 1.0,
            "tmin_k": -1.0,
            "n_days": 182,
        },
        {
            "point_id": 2,
            "lat": 41.2,
            "lon": 1.5,
            "elevation_m": 900.0,
            "tmax_k": 0.0,
            "tmin_k": 0.5,
            "n_days": 182,
        },
    ]
    om.offsets_path().write_text(json.dumps({"model": model, "points": points}))


def test_load_offsets_checks_the_model(frozen_dir):
    _write_offsets("icon_seamless")
    with pytest.raises(ValueError, match="icon_seamless"):
        om.load_offsets()


def test_fetch_tail_stores_corrected_complete_past_days(frozen_dir, monkeypatch):
    _write_offsets()
    today = date(2026, 12, 1)
    start = today - timedelta(days=om.PAST_DAYS)
    calls = []

    def get(url, params):
        calls.append((url, params))
        n_hours = (om.PAST_DAYS + 1) * 24
        a = [20.0] * n_hours
        b = [10.0] * n_hours
        b[24 * 3 + 5] = None  # point 2 lacks an hour on start + 3 days
        return [_location(start, a), _location(start, b)]

    monkeypatch.setattr(om, "_get", get)
    monkeypatch.setattr(om.time, "sleep", lambda s: None)
    last = om.fetch_tail(today)
    assert last == today - timedelta(days=1)
    url, params = calls[0]
    assert url == om.LIVE and params["models"] == "ecmwf_ifs"
    assert params["elevation"] == "400,900" and params["latitude"] == "41.1,41.2"
    tail = om.read_tail()
    days = sorted(set(tail["date"].to_list()))
    # today is not past; start + 3 lacks a point and is not stored
    assert days == [start + timedelta(days=k) for k in range(om.PAST_DAYS) if k != 3]
    one = tail.filter(pl.col("date") == start).sort("point_id")
    assert one["tmax_c"].to_list() == [19.0, 10.0] and one["tmin_c"].to_list() == [21.0, 9.5]
    assert tail["fetched_at"].null_count() == 0


def test_fetch_tail_without_offsets_raises(frozen_dir, monkeypatch):
    monkeypatch.setattr(om, "_get", lambda url, params: pytest.fail("no request without offsets"))
    with pytest.raises(FileNotFoundError):
        om.fetch_tail(date(2026, 12, 1))
