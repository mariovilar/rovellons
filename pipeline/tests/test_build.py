"""End to end on the synthetic data root: loaders, table and diagnostics."""

import json
from datetime import date

import h3
import numpy as np
import polars as pl
import pytest

from rovellons import diagnostics, grid, table, weather
from rovellons.ingest import era5land, gbif

from .conftest import LATS, LONS, SEA

TODAY = date(1997, 3, 12)  # last ended week: Mon 1997-03-03


def test_load_daily_joins_sources_and_drops_sea(data_root):
    daily, prov = era5land.load_daily()
    assert daily["point_id"].n_unique() == len(LATS) * len(LONS) - 1
    sea_id = era5land.point_id(np.array([SEA[0]]), np.array([SEA[1]]))[0]
    assert sea_id not in daily["point_id"].to_list()
    assert daily["p_mm"].min() >= 0
    assert 10 < daily["tmax_c"].mean() < 30 and daily["tmin_c"].mean() < daily["tmax_c"].mean()
    assert prov["first_day"] == "1996-08-01"
    weather.check_complete(daily)


def test_point_id_is_unique_on_the_grid():
    lat, lon = np.meshgrid(
        np.round(np.arange(40.0, 43.0, 0.1), 1), np.round(np.arange(0.0, 3.6, 0.1), 1)
    )
    ids = era5land.point_id(lat.ravel(), lon.ravel())
    assert len(np.unique(ids)) == ids.size


def test_build_table(data_root):
    manifest = table.build(TODAY)
    out = pl.read_parquet(data_root / "processed" / "h3r7_week.parquet")
    cells = pl.read_parquet(data_root / "processed" / "h3r7_cell_point.parquet")

    assert manifest["last_week"] == "1997-03-03"
    assert manifest["weeks"] == 10  # 1996-12-30 … 1997-03-03
    assert out.height == manifest["cells"] * manifest["weeks"] == cells.height * 10
    assert out.select("cell", "week_start").is_unique().all()
    assert manifest["gbif"]["deliciosi"]["doi"] == "10.15468/dl.K1"

    # Presences: records 1, 2 and 8 share a cell and ISO week (1997-W03); 7 is in the buffer.
    week3 = out.filter(pl.col("week_start") == date(1997, 1, 13), pl.col("pres"))
    assert week3.select("n_pres_records", "n_pres_obsdays").rows() == [(3, 2)]
    assert out["n_pres_records"].sum() == 4
    buffer_cell = grid.cells_for_points(np.array([41.785]), np.array([1.80]))[0]
    assert buffer_cell in cells["cell"].to_list()

    # Background: the lichen record counts only in the sensitivity column; two anonymous
    # herbarium records on one day are one observer-day.
    bg = week3.row(0, named=True)
    assert (bg["n_bg_records"], bg["n_bg_incl_lichens_records"]) == (4, 5)
    assert bg["n_bg_obsdays"] == 3  # Ana × 2 days + unknown@ds-herb
    assert manifest["background_lichenized_removed"] == 1

    # Weather reaches every cell through its grid point; windows are full from 1997-W01.
    assert out["p_35d"].null_count() == 0 and out["p_season"].null_count() == 0
    assert cells["point_distance_km"].max() < 8
    sample = cells.row(0, named=True)
    assert h3.is_valid_cell(sample["cell_h3"])


def test_build_logs_filters(data_root):
    log = dict(map(tuple, table.build(TODAY)["gbif"]["deliciosi"]["filters"]))
    assert log["downloaded"] == 9
    assert log["day-level date"] == 8
    assert log["missing uncertainty not on a 10 km UTM centre"] == 6
    assert log["duplicate occurrenceID removed"] == 5
    assert log["cross-dataset copies removed"] == 4


def test_diagnostics_report(data_root, monkeypatch):
    titles = {
        "ds-obs": "Observations",
        "ds-lichen": "LiquenCAT",
        "ds-herb": "Herbarium",
        "ds-other": "Other",
    }
    monkeypatch.setattr(gbif, "dataset_titles", lambda keys: {k: titles[k] for k in keys})
    report = diagnostics.run(date(1997, 3, 9))
    assert "doi:10.15468/dl.K1" in report
    assert "Day-level dates by dataset and decade" in report
    assert "| Herbarium | 2 | 2 | 100.0 |" in report  # no recordedBy, kept background
    assert (data_root / "processed" / "diagnostics.md").exists()


def test_day_level_share():
    df = pl.DataFrame(
        {"dataset": ["a", "a", "a", "b"], "date_precision": ["day", "day", "month", "year"]}
    )
    out = diagnostics.day_level_share(df, ["dataset"])
    assert out.rows() == [("a", 3, 2, 66.7), ("b", 1, 0, 0.0)]


def test_build_without_downloads_explains(tmp_path, monkeypatch):
    monkeypatch.setenv("ROVELLONS_DATA", str(tmp_path))
    with pytest.raises(FileNotFoundError, match="rovellons ingest gbif"):
        gbif.latest("deliciosi")


def test_manifest_is_json(data_root):
    table.build(TODAY)
    json.loads((data_root / "processed" / "h3r7_week.manifest.json").read_text())
