"""The forecast store: hindcast files, the write-once live archive, labels and run logs."""

import json
from datetime import UTC, date, datetime, timedelta, timezone
from pathlib import Path

import polars as pl
import pytest

from rovellons import forecast
from rovellons import forecast_store as fs

LIVE_WEEK = date(2026, 11, 16)
COMPUTED = datetime(2026, 11, 21, 8, 0, tzinfo=UTC)


def preds(week=LIVE_WEEK, p=0.1, n_bg=5, cells=(1, 2)):
    n = len(cells)
    season = week.year - (week.month < 8)
    data = {
        "cell": pl.Series(cells, dtype=pl.UInt64),
        "week_start": pl.Series([week] * n, dtype=pl.Date),
        "season": pl.Series([season] * n, dtype=pl.Int32),
    }
    for c in ("p", "p_lo", "p_hi", *forecast.CONTRIBUTIONS, "p_28d"):
        data[c] = pl.Series([p] * n, dtype=pl.Float64)
    data["push"] = pl.Series([4] * n, dtype=pl.UInt8)
    data["aoa_inside"] = pl.Series([True] * n, dtype=pl.Boolean)
    data["n_pres_obsdays"] = pl.Series([1] * n, dtype=pl.UInt32)
    data["n_bg_obsdays"] = pl.Series([n_bg] * n, dtype=pl.UInt32)
    return pl.DataFrame(data).select(fs.COLUMNS)


@pytest.fixture(autouse=True)
def _root(data_root):
    return data_root


def test_labels():
    assert fs.label(date(2022, 11, 7), None) == "training"
    assert fs.label(date(2025, 11, 3), None) == "test"
    assert fs.label(LIVE_WEEK, datetime(2026, 11, 21, tzinfo=UTC)) == "live"
    assert fs.label(LIVE_WEEK, datetime(2026, 11, 22, 23, 0, tzinfo=UTC)) == "live"
    assert fs.label(LIVE_WEEK, datetime(2026, 11, 23, tzinfo=UTC)) == "retro"
    with pytest.raises(ValueError):
        fs.label(LIVE_WEEK, None)


def test_label_uses_the_utc_date():
    late = datetime(2026, 11, 22, 23, 30, tzinfo=timezone(timedelta(hours=-2)))  # 23 Nov UTC
    assert fs.label(LIVE_WEEK, late) == "retro"


def test_evaluated_window():
    assert fs.evaluated_window(date(2026, 8, 31)) is False
    assert fs.evaluated_window(date(2026, 9, 7)) is True
    assert fs.evaluated_window(date(2026, 12, 28)) is True


def test_root_follows_the_data_root(tmp_path, monkeypatch):
    assert fs.root() == tmp_path / "forecast"
    other = tmp_path / "other"
    monkeypatch.setenv("ROVELLONS_DATA", str(other))
    assert fs.root() == other / "forecast"


def test_write_live_never_overwrites():
    path = fs.write_live(LIVE_WEEK, preds(), COMPUTED)
    before = path.read_bytes()
    with pytest.raises(fs.LiveExists):
        fs.write_live(LIVE_WEEK, preds(p=0.9), COMPUTED + timedelta(days=1))
    assert path.read_bytes() == before
    assert path.name == "week=2026-11-16.parquet"
    assert not list(path.parent.glob("*.part"))


def test_write_live_adds_label_and_utc_computed_at():
    path = fs.write_live(
        LIVE_WEEK, preds(), datetime(2026, 11, 21, 10, tzinfo=timezone(timedelta(hours=2)))
    )
    df = pl.read_parquet(path)
    assert df.columns == [
        *fs.COLUMNS,
        "computed_at",
        "label",
        "temp_filled_days",
        "temp_fill_source",
    ]
    assert set(df["label"]) == {"live"}
    assert df["computed_at"][0] == datetime(2026, 11, 21, 8, tzinfo=UTC)
    assert df.schema["computed_at"] == pl.Datetime("us", "UTC")
    assert set(df["temp_filled_days"]) == {0} and df["temp_fill_source"].null_count() == df.height


def test_write_live_records_the_temperature_fill():
    path = fs.write_live(LIVE_WEEK, preds(), COMPUTED, temp_filled_days=3, temp_fill_source="X")
    df = pl.read_parquet(path)
    assert df.schema["temp_filled_days"] == pl.UInt8 and set(df["temp_filled_days"]) == {3}
    assert set(df["temp_fill_source"]) == {"X"}
    fs.write_hindcast(fs._season_of(LIVE_WEEK), preds())
    assert fs.read_season(fs._season_of(LIVE_WEEK)).columns == [*fs.COLUMNS, "label", "computed_at"]


def test_write_live_wants_a_source_exactly_with_filled_days():
    for days, source in ((3, None), (0, "X"), (-1, None), (256, "X")):
        with pytest.raises(ValueError, match="fill source"):
            fs.write_live(
                LIVE_WEEK, preds(), COMPUTED, temp_filled_days=days, temp_fill_source=source
            )
    assert fs.live_weeks() == []


def test_write_live_rejects_naive_time_and_old_seasons():
    with pytest.raises(ValueError):
        fs.write_live(LIVE_WEEK, preds(), datetime(2026, 11, 21, 8))
    old = date(2026, 7, 27)  # season 2025
    with pytest.raises(ValueError):
        fs.write_live(old, preds(week=old), COMPUTED)
    assert fs.live_weeks() == []


def test_write_live_rejects_a_foreign_week():
    with pytest.raises(ValueError):
        fs.write_live(LIVE_WEEK, preds(week=LIVE_WEEK + timedelta(days=7)), COMPUTED)
    with pytest.raises(ValueError):
        fs.write_live(LIVE_WEEK, pl.concat([preds(), preds(week=date(2026, 11, 9))]), COMPUTED)
    assert fs.live_weeks() == []


def test_schema_is_exact():
    ok = preds()
    with pytest.raises(ValueError):
        fs.write_live(LIVE_WEEK, ok.drop("push"), COMPUTED)
    with pytest.raises(ValueError):
        fs.write_live(LIVE_WEEK, ok.with_columns(extra=pl.lit(1)), COMPUTED)
    with pytest.raises(ValueError):
        fs.write_live(LIVE_WEEK, ok.with_columns(pl.col("push").cast(pl.Int64)), COMPUTED)
    with pytest.raises(ValueError):
        fs.write_live(LIVE_WEEK, pl.concat([ok, ok]), COMPUTED)
    with pytest.raises(ValueError):
        fs.write_hindcast(2026, ok.drop("p"))
    assert not fs.root().exists() or not list(fs.root().rglob("*.parquet"))


def test_columns_are_reordered_and_float32_input_is_widened():
    shuffled = preds().select(reversed(fs.COLUMNS)).with_columns(pl.col("p_28d").cast(pl.Float32))
    path = fs.write_hindcast(2026, shuffled)
    df = pl.read_parquet(path)
    assert df.columns == list(fs.COLUMNS)
    assert df.schema["p_28d"] == pl.Float64


def test_hindcast_rejects_rows_outside_the_season():
    with pytest.raises(ValueError):
        fs.write_hindcast(2025, preds())  # week of season 2026
    with pytest.raises(ValueError):
        fs.write_hindcast(2026, pl.concat([preds(), preds(week=date(2025, 11, 3))]))


def test_hindcast_overwrites():
    fs.write_hindcast(2026, preds(p=0.1))
    path = fs.write_hindcast(2026, preds(p=0.3))
    assert path.name == "season=2026.parquet"
    assert pl.read_parquet(path)["p"].to_list() == [0.3, 0.3]
    assert not list(path.parent.glob("*.part"))


def test_read_season_prefers_live_predictions_but_new_counts():
    fs.write_hindcast(2026, preds(p=0.1, n_bg=5))
    fs.write_live(LIVE_WEEK, preds(p=0.2, n_bg=1), COMPUTED)
    df = fs.read_season(2026)
    assert set(df["p"]) == {0.2}
    assert set(df["n_bg_obsdays"]) == {5}
    assert set(df["label"]) == {"live"}
    assert df["computed_at"][0] == COMPUTED


def test_read_season_mixes_live_files_from_before_and_after_the_fill_columns():
    # Live files written before ADR-0024 lack temp_filled_days and temp_fill_source; the
    # cloud run of 2026-12-02 failed concatenating one of them with a new one.
    nov23 = date(2026, 11, 23)
    fs.write_hindcast(2026, pl.concat([preds(), preds(week=nov23)]))
    fs.write_live(LIVE_WEEK, preds(p=0.2), COMPUTED)
    old = fs.live_path(LIVE_WEEK)
    pl.read_parquet(old).drop("temp_filled_days", "temp_fill_source").write_parquet(old)
    fs.write_live(nov23, preds(week=nov23, p=0.3), COMPUTED, 3, "Open-Meteo test")
    df = fs.read_season(2026)
    assert df.columns == [*fs.COLUMNS, "label", "computed_at"]
    assert df.group_by("week_start").agg(pl.col("p").first()).sort("week_start").rows() == [
        (LIVE_WEEK, 0.2),
        (nov23, 0.3),
    ]


def test_read_season_labels_old_seasons_without_computed_at():
    fs.write_hindcast(2022, preds(week=date(2022, 11, 7)))
    fs.write_hindcast(2024, preds(week=date(2024, 11, 4)))
    train, test = fs.read_season(2022), fs.read_season(2024)
    assert set(train["label"]) == {"training"} and set(test["label"]) == {"test"}
    assert train["computed_at"].null_count() == train.height
    assert test["computed_at"].null_count() == test.height


def test_read_season_requires_the_live_file_of_a_live_week_and_sorts():
    both = pl.concat([preds(week=date(2026, 11, 23), cells=(2, 1)), preds(cells=(2, 1))])
    fs.write_hindcast(2026, both)
    with pytest.raises(ValueError, match="2026-11-16"):
        fs.read_season(2026)
    fs.write_live(LIVE_WEEK, preds(p=0.2, cells=(2, 1)), COMPUTED)
    with pytest.raises(ValueError, match="2026-11-23"):
        fs.read_season(2026)
    fs.write_live(date(2026, 11, 23), preds(week=date(2026, 11, 23), cells=(1, 2)), COMPUTED)
    df = fs.read_season(2026)
    assert df.select("week_start", "cell").rows() == [
        (LIVE_WEEK, 1),
        (LIVE_WEEK, 2),
        (date(2026, 11, 23), 1),
        (date(2026, 11, 23), 2),
    ]
    assert df.columns == [*fs.COLUMNS, "label", "computed_at"]


def test_refresh_counts_changes_only_the_counts():
    hind = preds(cells=(3, 1, 2))
    fs.write_hindcast(2026, hind)
    counts = pl.DataFrame(
        {
            "cell": pl.Series([1, 3], dtype=pl.UInt64),
            "week_start": [LIVE_WEEK, LIVE_WEEK],
            "n_pres_obsdays": pl.Series([7, 8], dtype=pl.UInt32),
            "n_bg_obsdays": pl.Series([9, 10], dtype=pl.UInt32),
        }
    )
    path = fs.refresh_counts(2026, counts)
    out = pl.read_parquet(path)
    assert out["cell"].to_list() == [3, 1, 2]
    assert out.drop("n_pres_obsdays", "n_bg_obsdays").equals(
        hind.drop("n_pres_obsdays", "n_bg_obsdays")
    )
    assert out["n_pres_obsdays"].to_list() == [8, 7, 0]
    assert out["n_bg_obsdays"].to_list() == [10, 9, 0]
    assert out.schema == hind.schema
    assert not list(path.parent.glob("*.part"))


def test_refresh_counts_needs_a_hindcast():
    counts = preds().select("cell", "week_start", "n_pres_obsdays", "n_bg_obsdays")
    with pytest.raises(FileNotFoundError):
        fs.refresh_counts(2026, counts)


def test_live_weeks_sorted_and_strict():
    fs.write_live(date(2026, 11, 23), preds(week=date(2026, 11, 23)), COMPUTED)
    fs.write_live(LIVE_WEEK, preds(), COMPUTED)
    assert fs.live_weeks() == [LIVE_WEEK, date(2026, 11, 23)]
    (fs.root() / "live" / "junk.parquet").write_bytes(b"")
    with pytest.raises(ValueError):
        fs.live_weeks()


def test_live_weeks_empty_without_directory():
    assert fs.live_weeks() == []


def test_run_ids_and_logs():
    rid = fs.new_run_id()
    assert len(rid) == 16 and rid.endswith("Z") and rid[8] == "T"
    log = {"run_id": "20261113T080000Z", "bundle_hash": "abc"}
    path = fs.write_run(log)
    assert path == fs.root() / "runs" / "20261113T080000Z.json"
    assert path.read_text() == json.dumps(log, indent=2)
    with pytest.raises(FileExistsError):
        fs.write_run({**log, "bundle_hash": "other"})
    assert json.loads(path.read_text())["bundle_hash"] == "abc"


def test_read_runs_sorted_and_skips_rebuilds():
    fs.write_run({"run_id": "20261114T080000Z", "n": 2})
    fs.write_run({"run_id": "20261113T080000Z", "n": 1})
    (fs.root() / "runs" / "rebuild-20261115T080000Z.json").write_text("{}")
    assert [r["n"] for r in fs.read_runs()] == [1, 2]


def test_read_runs_without_directory():
    assert fs.read_runs() == []


# --- fix round 1 ------------------------------------------------------------------------------


def _leftovers(directory):
    return [f.name for f in directory.iterdir() if f.name.startswith(".")]


def test_write_live_loses_a_race_without_changing_the_winner(monkeypatch):
    real_link = fs.os.link
    dest = fs.live_path(LIVE_WEEK)

    def racing_link(src, dst, *args, **kwargs):
        dest.write_bytes(b"winner")  # another writer publishes between check and publish
        return real_link(src, dst, *args, **kwargs)

    monkeypatch.setattr(fs.os, "link", racing_link)
    with pytest.raises(fs.LiveExists):
        fs.write_live(LIVE_WEEK, preds(), COMPUTED)
    assert dest.read_bytes() == b"winner"
    assert _leftovers(dest.parent) == []
    assert [f.name for f in dest.parent.iterdir()] == [dest.name]


def test_write_live_removes_its_temp_file_on_any_error(monkeypatch):
    def broken_link(*args, **kwargs):
        raise OSError("disk")

    monkeypatch.setattr(fs.os, "link", broken_link)
    with pytest.raises(OSError):
        fs.write_live(LIVE_WEEK, preds(), COMPUTED)
    assert list((fs.root() / "live").iterdir()) == []


def test_write_live_leaves_no_temp_file_on_success():
    path = fs.write_live(LIVE_WEEK, preds(), COMPUTED)
    assert [f.name for f in path.parent.iterdir()] == [path.name]


def test_dot_files_are_ignored_but_other_junk_raises():
    fs.write_live(LIVE_WEEK, preds(), COMPUTED)
    (fs.root() / "live" / ".DS_Store").write_bytes(b"")
    (fs.root() / "live" / ".tmp-abc").write_bytes(b"")
    assert fs.live_weeks() == [LIVE_WEEK]
    fs.write_run({"run_id": "20261113T080000Z", "n": 1})
    (fs.root() / "runs" / ".DS_Store").write_bytes(b"")
    (fs.root() / "runs" / ".tmp-abc").write_text("{")
    assert [r["n"] for r in fs.read_runs()] == [1]
    (fs.root() / "live" / "week=2026-11-16.parquet.part").write_bytes(b"")
    with pytest.raises(ValueError):
        fs.live_weeks()


def test_only_p_28d_is_widened_from_float32():
    with pytest.raises(ValueError, match="p_lo"):
        fs.write_hindcast(2026, preds().with_columns(pl.col("p_lo").cast(pl.Float32)))
    with pytest.raises(ValueError, match="p"):
        fs.write_live(LIVE_WEEK, preds().with_columns(pl.col("p").cast(pl.Float32)), COMPUTED)


def test_writers_refuse_a_wrong_season_column():
    wrong = preds().with_columns(pl.lit(2025, dtype=pl.Int32).alias("season"))
    with pytest.raises(ValueError, match="season"):
        fs.write_live(LIVE_WEEK, wrong, COMPUTED)
    with pytest.raises(ValueError, match="season"):
        fs.write_hindcast(2026, wrong)
    assert fs.live_weeks() == []


@pytest.mark.parametrize(
    "column", ["p", "p_lo", "p_hi", *forecast.CONTRIBUTIONS, "push", "p_28d", "aoa_inside"]
)
def test_writers_refuse_nulls(column):
    bad = preds().with_columns(
        pl.when(pl.col("cell") == 1).then(None).otherwise(pl.col(column)).alias(column)
    )
    with pytest.raises(ValueError, match=column):
        fs.write_live(LIVE_WEEK, bad, COMPUTED)
    with pytest.raises(ValueError, match=column):
        fs.write_hindcast(2026, bad)


@pytest.mark.parametrize("column", ["p", "p_lo", "p_hi", *forecast.CONTRIBUTIONS, "p_28d"])
def test_writers_refuse_nan(column):
    bad = preds().with_columns(
        pl.when(pl.col("cell") == 1).then(float("nan")).otherwise(pl.col(column)).alias(column)
    )
    with pytest.raises(ValueError, match=column):
        fs.write_live(LIVE_WEEK, bad, COMPUTED)
    with pytest.raises(ValueError, match=column):
        fs.write_hindcast(2026, bad)


def test_write_run_loses_a_race_without_changing_the_winner(monkeypatch):
    real_link = fs.os.link
    dest = fs.root() / "runs" / "20261113T080000Z.json"

    def racing_link(src, dst, *args, **kwargs):
        dest.write_text("winner")
        return real_link(src, dst, *args, **kwargs)

    monkeypatch.setattr(fs.os, "link", racing_link)
    with pytest.raises(FileExistsError):
        fs.write_run({"run_id": "20261113T080000Z"})
    assert dest.read_text() == "winner"
    assert [f.name for f in dest.parent.iterdir()] == [dest.name]


def test_write_run_leaves_no_temp_file_when_the_log_cannot_be_written():
    with pytest.raises(TypeError):
        fs.write_run({"run_id": "20261113T080000Z", "bad": object()})
    assert list((fs.root() / "runs").iterdir()) == []


def test_concurrent_run_writers_do_not_share_a_temp_name(monkeypatch):
    seen = []
    real_link = fs.os.link

    def spy(src, dst, *args, **kwargs):
        seen.append(Path(src).name)
        return real_link(src, dst, *args, **kwargs)

    monkeypatch.setattr(fs.os, "link", spy)
    fs.write_run({"run_id": "20261113T080000Z"})
    fs.write_run({"run_id": "20261113T080001Z"})
    assert len(set(seen)) == 2
    assert all(name.startswith(".") for name in seen)
