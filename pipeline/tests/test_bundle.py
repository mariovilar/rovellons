"""The web data bundle: contract models, writer, validator and the frozen bands."""

import gzip
import json
import shutil
from datetime import UTC, date, datetime, timedelta
from pathlib import Path

import h3
import numpy as np
import pandas as pd
import polars as pl
import pytest
import xarray as xr

from rovellons import aoa, bundle, contract, forest_layer, frozen, paths, rain_arms
from rovellons import forecast_store as fs
from rovellons.forecast import CONTRIBUTIONS
from rovellons.ingest import era5land

THROUGH = {
    "xema": date(2026, 8, 20),
    "era5land": date(2026, 8, 21),
    "gbif_created": date(2026, 10, 20),
}
THRESHOLDS = [1000, 2000, 3000, 4000]
SEASON_A, SEASON_B = 2025, 2026
WEEKS_A = [date(2026, 7, 13), date(2026, 7, 20), date(2026, 7, 27)]
WEEKS_B = [date(2026, 8, 3), date(2026, 8, 10), date(2026, 8, 17)]
SHARES = [0.5, 0.2, 0.95, 0.10, 0.05]  # the last cell is not forest


def _cell_ids() -> list[int]:
    start = h3.latlng_to_cell(41.7, 1.8, 7)
    return sorted(h3.str_to_int(c) for c in h3.grid_disk(start, 1))[:5]


CELLS = _cell_ids()
FOREST = CELLS[:4]


def _preds(weeks, season, seed, cells=CELLS):
    rng = np.random.default_rng(seed)
    n = len(weeks) * len(cells)
    p = rng.uniform(0, 1, n)
    p[:2] = [0.00004, 1.0]
    data = {
        "cell": pl.Series(list(cells) * len(weeks), dtype=pl.UInt64),
        "week_start": pl.Series([w for w in weeks for _ in cells], dtype=pl.Date),
        "season": pl.Series([season] * n, dtype=pl.Int32),
        "p": p,
        "p_lo": p * 0.5,
        "p_hi": np.minimum(1.0, p * 1.5 + 0.00005),
    }
    for c in CONTRIBUTIONS:
        data[c] = rng.normal(0, 0.1, n)
    data["push"] = pl.Series(rng.integers(0, 81, n), dtype=pl.UInt8)
    data["p_28d"] = rng.uniform(0, 120, n)
    data["aoa_inside"] = pl.Series(rng.uniform(size=n) > 0.3, dtype=pl.Boolean)
    data["n_pres_obsdays"] = pl.Series(rng.integers(0, 3, n), dtype=pl.UInt32)
    data["n_bg_obsdays"] = pl.Series(rng.integers(0, 5, n), dtype=pl.UInt32)
    return pl.DataFrame(data).select(fs.COLUMNS)


@pytest.fixture
def store(frozen_dir):
    """Frozen files, the AOA, the table manifest and a store of seasons 2025 and 2026."""
    cells = pl.DataFrame(
        {
            "cell": pl.Series(CELLS, dtype=pl.UInt64),
            "clim_tmax": [20.0] * 5,
            "forest_share": SHARES,
        }
    )
    frozen.write_cells(cells)
    frozen._write(
        "manifest",
        {"pickle_sha256": "ab" * 32, "gbif": {"deliciosi": {"doi": "10.1/b"}, "fungi": {}}},
    )
    frozen._write("bands", {"thresholds_e4": THRESHOLDS})
    aoa.save(aoa.AOA(np.zeros(7), np.ones(7), np.zeros((3, 7)), 1.0, 1.7))
    table = {q: {"doi": f"10.1/{q}", "key": f"K-{q}"} for q in ("deliciosi", "fungi")}
    (paths.processed() / "h3r7_week.manifest.json").write_text(json.dumps({"gbif": table}))
    for season, weeks, seed in ((SEASON_A, WEEKS_A, 1), (SEASON_B, WEEKS_B, 2)):
        fs.write_hindcast(season, _preds(weeks, season, seed))
    for i, week in enumerate(WEEKS_B):  # the last week is computed after its Sunday
        computed = datetime.combine(week, datetime.min.time(), UTC) + timedelta(
            days=3 + 7 * (i == 2)
        )
        fs.write_live(week, _preds([week], SEASON_B, 10 + i), computed)
    _provenance("ab" * 32)
    return frozen_dir


def _provenance(digest: str) -> None:
    """``store_provenance.json`` as ``update`` writes it after a full run."""
    path = fs.provenance_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps({"pickle_sha256": digest, "aoa_sha256": "0", "cells_sha256": "0"}))


def _read(path: Path):
    return json.loads(gzip.decompress(path.read_bytes()))


def _write_gz(path: Path, obj) -> None:
    path.write_bytes(gzip.compress(json.dumps(obj).encode(), 9, mtime=0))


def test_e4_encoding_keeps_order():
    p = np.array([0.0, 0.00004, 0.5, 1.0])
    lo = np.array([0.0, 0.00001, 0.4, 0.99])
    hi = np.array([0.00001, 0.00009, 0.6, 1.0])
    p_e4, lo_e4, hi_e4 = bundle.encode(p, lo, hi)
    assert p_e4.tolist() == [0, 0, 5000, 10000]
    assert (lo_e4 <= p_e4).all()
    assert (p_e4 <= hi_e4).all()
    assert hi_e4.tolist() == [1, 1, 6000, 10000]


def test_bundle_round_trip_validates(store):
    path = bundle.write(run_id="r1", data_through=THROUGH)
    assert path == fs.root() / "bundle"
    assert bundle.validate(path) == []
    manifest = contract.Manifest.model_validate_json((path / "manifest.json").read_text())
    assert manifest.seasons == [SEASON_A, SEASON_B]
    assert manifest.first_week == WEEKS_A[0] and manifest.latest_week == WEEKS_B[-1]
    assert manifest.band_thresholds_e4 == THRESHOLDS
    assert manifest.aoa_threshold == 1.7
    assert manifest.model.pickle_sha256 == "ab" * 32
    assert manifest.model.frozen_sha256 == "ab" * 32
    assert manifest.model.accepted_differences is False
    assert manifest.gbif_dois == ["10.1/b", "10.1/deliciosi", "10.1/fungi"]
    assert sorted(manifest.live_sha256) == [w.isoformat() for w in WEEKS_B]
    assert manifest.attribution and not any("10.1/" in a for a in manifest.attribution)
    cells = contract.Cells.model_validate_json((path / "cells.json").read_text())
    assert cells.h3 == sorted(h3.int_to_str(c) for c in FOREST)
    assert cells.forest_share_pct == [50, 20, 95, 10]
    hind = pl.concat([pl.read_parquet(fs.hindcast_path(s)) for s in (SEASON_A, SEASON_B)])
    hind = hind.filter(pl.col("cell").is_in(FOREST)).group_by("cell").sum().sort("cell")
    assert cells.finds_total == hind["n_pres_obsdays"].to_list()
    assert cells.effort_total == hind["n_bg_obsdays"].to_list()
    season = contract.Season.model_validate(_read(path / "seasons" / "2026.json.gz"))
    assert [w.label for w in season.weeks] == ["live", "live", "retro"]
    assert season.weeks[0].computed_at is not None
    assert [w.evaluated_window for w in season.weeks] == [False, False, False]
    assert len(season.p_e4) == 3 and len(season.p_e4[0]) == 4


def test_season_content_matches_the_store(store):
    path = bundle.write(data_through=THROUGH)
    season = _read(path / "seasons" / "2025.json.gz")
    detail = _read(path / "seasons" / "2025.detail.json.gz")
    df = fs.read_season(SEASON_A).filter(pl.col("cell").is_in(FOREST)).sort("week_start", "cell")
    p = df["p"].to_numpy().reshape(3, 4)
    inside = df["aoa_inside"].to_numpy().reshape(3, 4)
    assert season["p_e4"] == np.rint(p * 1e4).astype(int).tolist()
    assert season["outside_aoa"] == [np.flatnonzero(~r).tolist() for r in inside]
    n_bg = df["n_bg_obsdays"].to_numpy().reshape(3, 4)
    n_pres = df["n_pres_obsdays"].to_numpy().reshape(3, 4)
    finds = [
        [w, c, int(n_pres[w, c]), int(n_bg[w, c])]
        for w, c in zip(*np.nonzero(n_bg > 0), strict=True)
    ]
    assert season["finds"] == finds
    assert detail["push"] == df["push"].to_numpy().reshape(3, 4).tolist()
    assert detail["p28_mm"] == np.rint(df["p_28d"].to_numpy().reshape(3, 4)).astype(int).tolist()
    assert detail["season"] == SEASON_A


def test_files_are_byte_identical_on_a_second_write(store):
    path = bundle.write(run_id="r1", data_through=THROUGH)
    first = {f.name: f.read_bytes() for f in (path / "seasons").iterdir()}
    assert sorted(first) == [
        "2025.detail.json.gz",
        "2025.json.gz",
        "2026.detail.json.gz",
        "2026.json.gz",
    ]
    path = bundle.write(run_id="r1", data_through=THROUGH)
    assert first == {f.name: f.read_bytes() for f in (path / "seasons").iterdir()}
    assert (path / "seasons" / "2025.json.gz").read_bytes()[:3] == b"\x1f\x8b\x08"


def test_write_without_bands_names_the_command(store):
    (store / "bands.json").unlink()
    with pytest.raises(bundle.BandsMissing, match="rovellons freeze bands"):
        bundle.write(data_through=THROUGH)
    assert not (fs.root() / "bundle").exists()


def test_failed_write_keeps_the_old_bundle(store, monkeypatch):
    path = bundle.write(run_id="old", data_through=THROUGH)
    before = {f.relative_to(path): f.read_bytes() for f in path.rglob("*") if f.is_file()}
    real = fs.read_season

    def broken(season):
        if season == SEASON_B:
            raise RuntimeError("boom")
        return real(season)

    monkeypatch.setattr(fs, "read_season", broken)
    with pytest.raises(RuntimeError, match="boom"):
        bundle.write(run_id="new", data_through=THROUGH)
    after = {f.relative_to(path): f.read_bytes() for f in path.rglob("*") if f.is_file()}
    assert before == after
    assert [p.name for p in path.parent.iterdir() if p.name.startswith(".")] == []


def test_a_rewrite_leaves_no_stale_season_file(store):
    path = bundle.write(data_through=THROUGH)
    (path / "seasons" / "1999.json.gz").write_bytes(b"stale")
    path = bundle.write(data_through=THROUGH)
    assert not (path / "seasons" / "1999.json.gz").exists()
    assert bundle.validate(path) == []


def test_validate_catches_week_gap(store):
    path = bundle.write(data_through=THROUGH)
    file = path / "seasons" / "2025.json.gz"
    season = _read(file)
    for key in ("weeks", "p_e4"):
        del season[key][1]
    season["outside_aoa"].pop(1)
    _write_gz(file, season)
    errors = bundle.validate(path)
    assert any("contiguous" in e for e in errors)


def test_validate_catches_changed_live_file(store):
    path = bundle.write(data_through=THROUGH)
    live = fs.live_path(WEEKS_B[0])
    live.write_bytes(live.read_bytes() + b"x")
    assert any("live_sha256" in e for e in bundle.validate(path))


def test_validate_catches_size_budget(store, monkeypatch):
    path = bundle.write(data_through=THROUGH)
    monkeypatch.setattr(bundle, "SEASON_MAX_GZIP_BYTES", 10)
    assert any("bytes" in e and "2025" in e for e in bundle.validate(path))
    monkeypatch.undo()
    monkeypatch.setattr(bundle, "BUNDLE_MAX_BYTES", 10)
    assert any("bundle" in e for e in bundle.validate(path))


def test_validate_catches_an_extra_and_a_missing_season_file(store):
    path = bundle.write(data_through=THROUGH)
    (path / "seasons" / "notes.txt").write_text("x")
    assert any("notes.txt" in e for e in bundle.validate(path))
    (path / "seasons" / "notes.txt").unlink()
    (path / "seasons" / "2026.detail.json.gz").unlink()
    assert any("2026.detail.json.gz" in e for e in bundle.validate(path))


def test_validate_catches_bad_values(store):
    path = bundle.write(data_through=THROUGH)
    file = path / "seasons" / "2025.detail.json.gz"
    detail = _read(file)
    detail["push"][0][0] = 81
    detail["lo_e4"][0][0] = detail["hi_e4"][0][0] + 1
    _write_gz(file, detail)
    errors = bundle.validate(path)
    assert any("push" in e for e in errors)
    assert any("lo_e4" in e for e in errors)


def test_validate_catches_a_ragged_array(store):
    path = bundle.write(data_through=THROUGH)
    file = path / "seasons" / "2025.json.gz"
    season = _read(file)
    season["p_e4"][2].pop()
    _write_gz(file, season)
    assert any("shape" in e for e in bundle.validate(path))


def test_validate_reads_the_disk_not_memory(store):
    path = bundle.write(data_through=THROUGH)
    shutil.rmtree(path / "seasons")
    errors = bundle.validate(path)
    assert any("2025.json.gz" in e for e in errors)


def test_validate_accepts_equal_thresholds_and_rejects_descending(store):
    frozen._write("bands", {"thresholds_e4": [10, 10, 10, 10]})
    path = bundle.write(data_through=THROUGH)
    assert bundle.validate(path) == []
    manifest = json.loads((path / "manifest.json").read_text())
    manifest["band_thresholds_e4"] = [10, 9, 10, 10]
    (path / "manifest.json").write_text(json.dumps(manifest))
    assert any("band_thresholds_e4" in e for e in bundle.validate(path))


def test_schemas_committed_match_models(tmp_path):
    written = contract.export_schemas(tmp_path)
    assert sorted(p.name for p in written) == [
        "cells.schema.json",
        "manifest.schema.json",
        "season.schema.json",
        "season_detail.schema.json",
    ]
    committed = paths.repo_root() / "contracts" / "bundle"
    for file in written:
        assert file.read_bytes() == (committed / file.name).read_bytes(), file.name


CONTRACT_MODELS = (
    contract.Manifest,
    contract.ModelInfo,
    contract.DataThrough,
    contract.Cells,
    contract.Week,
    contract.Season,
    contract.SeasonDetail,
)


@pytest.mark.parametrize("model", CONTRACT_MODELS, ids=lambda m: m.__name__)
def test_every_contract_field_has_a_description(model):
    """The schemas alone must be enough to decode the bundle (final review M2)."""
    assert model.__doc__ and "\n" not in model.__doc__.strip()
    assert [name for name, f in model.model_fields.items() if not f.description] == []


def test_contract_descriptions_state_the_decode_rules():
    fields = {name: f.description for name, f in contract.Season.model_fields.items()}
    detail = {name: f.description for name, f in contract.SeasonDetail.model_fields.items()}
    assert "[week_idx, cell_idx, n_pres, n_bg]" in fields["finds"]
    assert "round(p * 10000)" in fields["p_e4"]
    assert "Base-3" in detail["push"] and "push_terms" in detail["push"]
    assert "rounded to whole mm" in detail["p28_mm"]
    bands = contract.Manifest.model_fields["band_thresholds_e4"].description
    assert "number of thresholds that are <= its p_e4" in bands
    assert "gzip" in contract.Season.__doc__ and "gzip" in contract.SeasonDetail.__doc__


def test_content_hash_ignores_generated_at_run_id_and_data_through(store):
    path = bundle.write(run_id="r1", data_through=THROUGH)
    first = bundle.content_hash(path)
    manifest = json.loads((path / "manifest.json").read_text())
    manifest["generated_at"] = "2030-01-01T00:00:00Z"
    manifest["run_id"] = "other"
    (path / "manifest.json").write_text(json.dumps(manifest))
    assert bundle.content_hash(path) == first
    later = {
        "xema": date(2026, 8, 25),
        "era5land": date(2026, 8, 22),
        "gbif_created": date(2026, 10, 27),
    }
    assert bundle.content_hash(bundle.write(run_id="r2", data_through=later)) == first
    manifest["first_week"] = "2020-01-06"
    (path / "manifest.json").write_text(json.dumps(manifest))
    assert bundle.content_hash(path) != first


# --- bands ------------------------------------------------------------------------------------


def _bands_store(p_by_season, shares=SHARES, extra_rows=True):
    """Hindcast files for 1996-2025: an October week (values from ``p_by_season``) and a June
    week (p = 0.99, outside the bands' months) per season."""
    cells = pl.DataFrame(
        {
            "cell": pl.Series(CELLS, dtype=pl.UInt64),
            "clim_tmax": [20.0] * 5,
            "forest_share": shares,
        }
    )
    frozen.write_cells(cells)
    for season in range(1996, 2026):
        weeks = [date(season, 10, 6)] + ([date(season + 1, 6, 1)] if extra_rows else [])
        ps = p_by_season(season)
        df = _preds(weeks, season, season)
        df = df.with_columns(
            pl.when(pl.col("week_start") == weeks[0])
            .then(pl.Series(ps * len(weeks)))
            .otherwise(0.99)
            .alias("p")
        )
        fs.write_hindcast(season, df)


def test_freeze_bands_uses_the_higher_percentile(frozen_dir):
    # 60 forest cell-week values, e4 = 100, 200, ..., 6000 (two cells x 30 seasons)
    def values(season):
        k = (season - 1996) * 2
        return [(k + 1) * 0.01, (k + 2) * 0.01, 0.99, 0.99, 0.99]  # cells 3-4 are not used

    _bands_store(values, shares=[0.5, 0.5, 0.01, 0.01, 0.01])  # two forest cells
    out = frozen.freeze_bands()
    # linear interpolation would give 1280, 2460, 3640, 4820: "higher" takes data values
    assert out == [1300, 2500, 3700, 4900]
    assert json.loads((frozen_dir / "bands.json").read_text()) == {"thresholds_e4": out}
    assert (frozen_dir / "bands.json").read_text().endswith("}\n")


def test_freeze_bands_warns_on_equal_thresholds(frozen_dir, capsys):
    _bands_store(lambda season: [0.2] * 5)
    out = frozen.freeze_bands()
    assert out == [2000] * 4
    assert "equal" in capsys.readouterr().out
    assert json.loads((frozen_dir / "bands.json").read_text())["thresholds_e4"] == out


def test_freeze_bands_needs_every_season(frozen_dir):
    _bands_store(lambda season: [0.2] * 5)
    fs.hindcast_path(2010).unlink()
    with pytest.raises(FileNotFoundError, match="2010"):
        frozen.freeze_bands()
    assert not (frozen_dir / "bands.json").exists()


# --- data_through -----------------------------------------------------------------------------


def _time_file(path: Path, times) -> None:
    dims = ("valid_time", "latitude", "longitude")
    coords = {"valid_time": times, "latitude": [41.7], "longitude": [1.8]}
    xr.Dataset({"v": (dims, np.zeros((len(times), 1, 1)))}, coords=coords).to_netcdf(
        path, engine="h5netcdf"
    )


def test_data_through_reads_the_three_dates(frozen_dir):
    days = pd.date_range("2026-07-01", "2026-09-02", freq="D").values.astype("datetime64[D]")
    xr.Dataset(
        {"p_mm": (("date", "cell"), np.zeros((len(days), 2), dtype="float32"))},
        coords={"date": days, "cell": np.array([1, 2], dtype="uint64")},
    ).to_netcdf(paths.processed() / rain_arms.XEMA_FILE, engine="h5netcdf")
    raw = paths.raw("era5land")
    for name, last in (("edh_tp_daily.nc", "2026-08-31"), ("edh_t2m_daily.nc", "2026-09-01")):
        t = pd.date_range("2026-08-01", last, freq="D")
        _time_file(raw / name, t)
    _time_file(raw / era5land.TAIL_FILE, pd.date_range("2026-08-25", "2026-09-05", freq="D"))
    assert era5land.weather_end() == date(2026, 9, 5)
    (raw / era5land.TAIL_FILE).unlink()
    assert era5land.weather_end() == date(2026, 8, 31)
    table = {
        "deliciosi": {"doi": "d1", "key": "K1"},
        "fungi": {"doi": "d2", "key": "K2"},
    }
    (paths.processed() / "h3r7_week.manifest.json").write_text(json.dumps({"gbif": table}))
    for query, key, created in (("deliciosi", "K1", "2026-10-20"), ("fungi", "K2", "2026-10-18")):
        meta = paths.raw("gbif") / query / key
        meta.mkdir(parents=True)
        (meta / f"{key}.zip").write_bytes(b"")
        (meta / "metadata.json").write_text(
            json.dumps({"created": created + "T10:00:00.000+00:00"})
        )
    assert bundle.data_through() == {
        "xema": date(2026, 9, 2),
        "era5land": date(2026, 8, 31),
        "gbif_created": date(2026, 10, 18),
    }


# --- command line -----------------------------------------------------------------------------


def test_cli_bundle_validates_and_exits_non_zero_on_errors(store, capsys, monkeypatch):
    from rovellons import cli

    monkeypatch.setattr(bundle, "_data_through", lambda: THROUGH)
    cli.main(["bundle"])
    out = capsys.readouterr().out
    assert "total" in out and "largest season file" in out
    cli.main(["bundle", "--validate-only"])
    (fs.root() / "bundle" / "seasons" / "2025.detail.json.gz").unlink()
    with pytest.raises(SystemExit) as stop:
        cli.main(["bundle", "--validate-only"])
    assert stop.value.code == 1
    assert "2025.detail.json.gz" in capsys.readouterr().out


# --- fix round 1 ------------------------------------------------------------------------------


def test_e4_encoding_pins_halves_and_float_error():
    # x.5 exactly representable: round half to even; 0.00015 is 1.4999999999999998 in float64
    p = np.array([0.00005, 0.00015, 0.00025, 0.00035, 0.00045])
    assert bundle.encode_p(p).tolist() == [0, 1, 2, 4, 4]
    # 0.57 * 1e4 = 5699.999999999999 and 0.29 * 1e4 = 2900.0 in float64
    p_e4, lo, hi = bundle.encode(np.array([0.5]), np.array([0.57]), np.array([0.29]))
    assert lo.tolist() == [int(np.floor(0.57 * 1e4))] == [5699]
    assert hi.tolist() == [int(np.ceil(0.29 * 1e4))] == [2900]
    p_e4, lo, hi = bundle.encode(np.array([0.57]), np.array([0.57]), np.array([0.57]))
    assert lo[0] <= p_e4[0] <= hi[0]
    p_e4, lo, hi = bundle.encode(np.array([0.29]), np.array([0.29]), np.array([0.29]))
    assert lo[0] <= p_e4[0] <= hi[0]


def test_encode_rejects_nan():
    ok = np.array([0.1])
    nan = np.array([np.nan])
    with pytest.raises(ValueError):
        bundle.encode_p(nan)
    for args in ((nan, ok, ok), (ok, nan, ok), (ok, ok, nan)):
        with pytest.raises(ValueError):
            bundle.encode(*args)


def test_failed_swap_restores_the_old_bundle(store, monkeypatch):
    path = bundle.write(run_id="old", data_through=THROUGH)
    before = bundle.content_hash(path)
    manifest = (path / "manifest.json").read_bytes()
    real = Path.rename

    def rename(self, target):
        if ".tmp-" in self.name:
            raise OSError("swap failed")
        return real(self, target)

    with monkeypatch.context() as m:
        m.setattr(Path, "rename", rename)
        with pytest.raises(OSError, match="swap failed"):
            bundle.write(run_id="new", data_through=THROUGH)
    assert bundle.validate(path) == []
    assert bundle.content_hash(path) == before
    assert (path / "manifest.json").read_bytes() == manifest
    assert [p.name for p in path.parent.iterdir() if p.name.startswith(".")] == []


BIG = sorted(h3.str_to_int(c) for c in h3.grid_disk(h3.latlng_to_cell(41.7, 1.8, 7), 2))[:14]


def _big_store(shuffle=True):
    """14 cells (13 forest), shuffled rows, a different count per cell and week."""
    cells = pl.DataFrame(
        {
            "cell": pl.Series(BIG, dtype=pl.UInt64),
            "clim_tmax": [20.0] * 14,
            "forest_share": [0.5] * 13 + [0.01],
        }
    )
    frozen.write_cells(cells)
    for week in fs.live_weeks():
        fs.live_path(week).unlink()
    for season, weeks, seed in ((SEASON_A, WEEKS_A, 1), (SEASON_B, WEEKS_B, 2)):
        df = _preds(weeks, season, seed, BIG)
        k = np.arange(df.height)
        df = df.with_columns(
            n_pres_obsdays=pl.Series((k * 7 + 1) % 5, dtype=pl.UInt32),
            n_bg_obsdays=pl.Series((k * 3) % 11, dtype=pl.UInt32),
        )
        shuffled = df.sample(fraction=1.0, shuffle=True, seed=5) if shuffle else df
        fs.write_hindcast(season, shuffled)
        if season == SEASON_B:
            for week in weeks:
                rows = df.filter(pl.col("week_start") == week).sample(fraction=1.0, shuffle=True)
                when = datetime.combine(week, datetime.min.time(), UTC) + timedelta(days=3)
                fs.write_live(week, rows, when)
    return df


def _rows(season):
    return list(pl.read_parquet(fs.hindcast_path(season)).iter_rows(named=True))


def test_cell_totals_and_arrays_follow_cells_order_with_shuffled_rows(store):
    _big_store()
    path = bundle.write(data_through=THROUGH)
    assert bundle.validate(path) == []
    cells = contract.Cells.model_validate_json((path / "cells.json").read_text())
    forest = sorted(h3.int_to_str(c) for c in BIG[:13])
    assert cells.h3 == forest
    finds = dict.fromkeys(forest, 0)
    effort = dict.fromkeys(forest, 0)
    for season in (SEASON_A, SEASON_B):
        for r in _rows(season):
            name = h3.int_to_str(r["cell"])
            if name in finds:
                finds[name] += r["n_pres_obsdays"]
                effort[name] += r["n_bg_obsdays"]
    assert cells.finds_total == [finds[n] for n in forest]
    assert cells.effort_total == [effort[n] for n in forest]
    assert len(set(cells.effort_total)) > 5
    # independent pivot of season 2025 (hindcast) into weeks x forest cells
    rows = {(r["week_start"], h3.int_to_str(r["cell"])): r for r in _rows(SEASON_A)}
    season = _read(path / "seasons" / "2025.json.gz")
    detail = _read(path / "seasons" / "2025.detail.json.gz")
    assert season["p_e4"] == [[round(rows[w, n]["p"] * 1e4) for n in forest] for w in WEEKS_A]
    assert detail["push"] == [[rows[w, n]["push"] for n in forest] for w in WEEKS_A]
    assert detail["hi_e4"] == [
        [int(np.ceil(rows[w, n]["p_hi"] * 1e4)) for n in forest] for w in WEEKS_A
    ]
    assert season["outside_aoa"] == [
        [i for i, n in enumerate(forest) if not rows[w, n]["aoa_inside"]] for w in WEEKS_A
    ]


def _rewrite_2025(change):
    df = pl.read_parquet(fs.hindcast_path(SEASON_A))
    fs.write_hindcast(SEASON_A, change(df))


def test_content_hash_sees_season_and_detail_changes(store):
    first = bundle.content_hash(bundle.write(data_through=THROUGH))
    # season file only: p moves inside its interval (p_lo and p_hi stay the same; the bundle
    # stays valid, which ``write`` now checks)
    _rewrite_2025(lambda df: df.with_columns(p=(pl.col("p_lo") + pl.col("p_hi")) / 2))
    second = bundle.content_hash(bundle.write(data_through=THROUGH))
    assert second != first
    # detail file only: rain moves by 50 mm
    _rewrite_2025(lambda df: df.with_columns(p_28d=pl.col("p_28d") + 50))
    third_path = bundle.write(data_through=THROUGH)
    assert bundle.content_hash(third_path) not in (first, second)


@pytest.mark.parametrize(
    ("name", "change"),
    [
        ("2026.json.gz", lambda s: s["weeks"][0].update(label="retro")),
        ("2025.json.gz", lambda s: s["finds"].pop()),
        ("2025.json.gz", lambda s: s["outside_aoa"][0].append(3)),
    ],
)
def test_content_hash_sees_labels_finds_and_masks(store, name, change):
    path = bundle.write(data_through=THROUGH)
    first = bundle.content_hash(path)
    season = _read(path / "seasons" / name)
    change(season)
    _write_gz(path / "seasons" / name, season)
    assert bundle.content_hash(path) != first


def test_content_hash_sees_a_live_file_change(store):
    path = bundle.write(data_through=THROUGH)
    first = bundle.content_hash(path)
    manifest = json.loads((path / "manifest.json").read_text())
    manifest["live_sha256"][WEEKS_B[0].isoformat()] = "0" * 64
    (path / "manifest.json").write_text(json.dumps(manifest))
    assert bundle.content_hash(path) != first


def test_write_validates_before_the_swap_and_keeps_the_old_bundle(store, monkeypatch):
    path = bundle.write(run_id="old", data_through=THROUGH)
    before = {f.relative_to(path): f.read_bytes() for f in path.rglob("*") if f.is_file()}
    monkeypatch.setattr(bundle, "SEASON_MAX_GZIP_BYTES", 10)
    with pytest.raises(bundle.BundleInvalid) as invalid:
        bundle.write(run_id="new", data_through=THROUGH)
    assert invalid.value.errors and all("bytes" in e for e in invalid.value.errors)
    after = {f.relative_to(path): f.read_bytes() for f in path.rglob("*") if f.is_file()}
    assert before == after
    assert [p.name for p in path.parent.iterdir() if p.name.startswith(".")] == []


def test_cli_bundle_reports_an_invalid_write(store, capsys, monkeypatch):
    from rovellons import cli

    monkeypatch.setattr(bundle, "_data_through", lambda: THROUGH)
    monkeypatch.setattr(bundle, "SEASON_MAX_GZIP_BYTES", 10)
    with pytest.raises(SystemExit) as stop:
        cli.main(["bundle"])
    assert stop.value.code == 1
    assert "2025.json.gz" in capsys.readouterr().out
    assert not bundle.bundle_dir().exists()


def test_validate_requires_every_live_week_in_live_sha256(store):
    path = bundle.write(data_through=THROUGH)
    manifest = json.loads((path / "manifest.json").read_text())
    del manifest["live_sha256"][WEEKS_B[1].isoformat()]
    (path / "manifest.json").write_text(json.dumps(manifest))
    assert any(WEEKS_B[1].isoformat() in e and "live_sha256" in e for e in bundle.validate(path))
    manifest["live_sha256"][WEEKS_B[1].isoformat()] = "0" * 64
    (path / "manifest.json").write_text(json.dumps(manifest))
    assert any("live_sha256" in e for e in bundle.validate(path))


# --- final review: the pickle that produced the store (I4), kept live hashes (I3) ---------------


def test_a_standalone_write_needs_the_store_provenance(store, capsys, monkeypatch):
    from rovellons import cli

    fs.provenance_path().unlink()
    with pytest.raises(bundle.ProvenanceMissing, match="store_provenance.json"):
        bundle.write(data_through=THROUGH)
    monkeypatch.setattr(bundle, "_data_through", lambda: THROUGH)
    with pytest.raises(SystemExit) as stop:
        cli.main(["bundle"])
    assert stop.value.code == 1
    assert "store_provenance.json" in capsys.readouterr().out
    assert not bundle.bundle_dir().exists()


def test_a_standalone_write_names_the_rebuilt_pickle_of_the_store(store):
    _provenance("cd" * 32)
    side = {
        "pickle_sha256": "cd" * 32,
        "reference_max_abs": 1e-4,
        "clim_tmax_max_abs": 0.0,
        "stations_equal": True,
        "accepted_differences": True,
    }
    frozen.sidecar_path().write_text(json.dumps(side))
    path = bundle.write(data_through=THROUGH)
    model = contract.Manifest.model_validate_json((path / "manifest.json").read_text()).model
    assert model.pickle_sha256 == "cd" * 32
    assert model.frozen_sha256 == "ab" * 32
    assert model.accepted_differences is True
    _provenance("ef" * 32)  # no sidecar names this pickle
    with pytest.raises(frozen.FrozenMismatch):
        bundle.write(data_through=THROUGH)


def test_write_refuses_a_changed_live_hash_and_keeps_the_old_bundle(store):
    path = bundle.write(data_through=THROUGH)
    before = {f.relative_to(path): f.read_bytes() for f in path.rglob("*") if f.is_file()}
    week = WEEKS_B[0]
    fs.live_path(week).unlink()
    fs.write_live(week, _preds([week], SEASON_B, 99), datetime(2026, 8, 5, tzinfo=UTC))
    assert bundle.validate(path)  # the old bundle no longer matches the disk
    with pytest.raises(bundle.BundleInvalid) as invalid:
        bundle.write(data_through=THROUGH)
    assert invalid.value.errors == [
        f"live_sha256 of week {week} is missing or changed since the previous bundle"
    ]
    after = {f.relative_to(path): f.read_bytes() for f in path.rglob("*") if f.is_file()}
    assert after == before
    assert [p.name for p in path.parent.iterdir() if p.name.startswith(".")] == []


def test_write_may_add_live_weeks(store):
    path = bundle.write(data_through=THROUGH)
    old = bundle.manifest_live_sha256(path)
    week = WEEKS_B[-1] + timedelta(days=7)
    preds = _preds([*WEEKS_B, week], SEASON_B, 2)
    fs.write_hindcast(SEASON_B, preds)
    when = datetime(2026, 8, 25, tzinfo=UTC)
    fs.write_live(week, preds.filter(pl.col("week_start") == week), when)
    path = bundle.write(data_through=THROUGH)
    new = bundle.manifest_live_sha256(path)
    assert sorted(new) == sorted([*old, week.isoformat()])
    assert {k: new[k] for k in old} == old
    assert bundle.manifest_live_sha256(path.parent / "nothing") is None


# --- the forest layer (ADR-0026) ----------------------------------------------------------------


def _layer(frozen_dir, names, tiles=1):
    """A committed forest layer of ``tiles`` 2 × 2 images for the forest cells ``names``."""
    (frozen_dir / forest_layer.DIR).mkdir(exist_ok=True)
    meta_tiles = []
    for i in range(tiles):
        path = f"{forest_layer.DIR}/forest_0{i}.png"
        arr = forest_layer.rgba(np.array([[0, 1], [2, 0]], dtype=np.uint16))
        (frozen_dir / path).write_bytes(forest_layer.png_rgba(arr))
        meta_tiles.append(
            {
                "path": path,
                "bounds": [1.0, 41.0, 2.0, 42.0],
                "width": 2,
                "height": 2,
                "forest_px": 2,
            }
        )
    meta = {
        "resolution_m": 50,
        "cells_sha256": forest_layer.cells_sha256(names),
        "source_sha256": "0" * 64,
        "tiles": meta_tiles,
    }
    (frozen_dir / forest_layer.META).write_text(json.dumps(meta))


def _names():
    return sorted(h3.int_to_str(c) for c in FOREST)


def test_bundle_carries_the_forest_layer(store):
    _layer(store, _names(), tiles=2)
    path = bundle.write(run_id="r1", data_through=THROUGH)
    assert bundle.validate(path) == []
    m = contract.Manifest.model_validate_json((path / "manifest.json").read_text())
    assert m.forest_layer is not None and m.forest_layer.resolution_m == 50
    assert [t.path for t in m.forest_layer.tiles] == [
        "forest/forest_00.png",
        "forest/forest_01.png",
    ]
    assert (path / "forest" / "forest_01.png").read_bytes() == (
        store / "forest" / "forest_01.png"
    ).read_bytes()


def test_bundle_without_a_forest_layer_has_none(store):
    path = bundle.write(run_id="r1", data_through=THROUGH)
    m = contract.Manifest.model_validate_json((path / "manifest.json").read_text())
    assert m.forest_layer is None and not (path / "forest").exists()


def test_bundle_refuses_a_layer_built_for_other_cells(store):
    _layer(store, _names()[:-1])
    with pytest.raises(bundle.ForestLayerStale, match="freeze forest-layer"):
        bundle.write(run_id="r1", data_through=THROUGH)


def test_validate_catches_a_missing_or_wrong_size_tile(store):
    _layer(store, _names())
    path = bundle.write(run_id="r1", data_through=THROUGH)
    manifest = json.loads((path / "manifest.json").read_text())
    manifest["forest_layer"]["tiles"][0]["width"] = 3
    (path / "manifest.json").write_text(json.dumps(manifest))
    assert any("is not 3 x 2" in e for e in bundle.validate(path))
    (path / "forest" / "forest_00.png").unlink()
    assert any("missing" in e for e in bundle.validate(path))
