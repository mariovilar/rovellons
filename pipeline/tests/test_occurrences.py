"""Record-level rules: date precision, UTM grid centres, observers, filters."""

import zipfile
from datetime import date

import numpy as np
import polars as pl
import pytest
import shapely
from pyproj import Transformer
from shapely.geometry import box

from rovellons import occurrences as occ
from rovellons.ingest import boundary


@pytest.mark.parametrize(
    ("value", "precision", "day"),
    [
        ("2010-10-15", "day", date(2010, 10, 15)),
        ("2010-10-15T09:30:00", "day", date(2010, 10, 15)),
        ("2010-10-15T00:00:00Z", "day", date(2010, 10, 15)),
        ("2010-10-15/2010-10-15", "day", date(2010, 10, 15)),
        ("2010-10-15/2010-10-18", "week", None),
        ("2010-10", "month", None),
        ("2010-10-01/2010-10-31", "month", None),
        ("2010", "year", None),
        ("2010-09/2010-11", "year", None),
        ("2001/2010", "coarser", None),
        ("2010-10-18/2010-10-15", "unparsed", None),
        ("2010-13-01", "unparsed", None),
        ("15/10/2010", "unparsed", None),
        ("", "missing", None),
        (None, "missing", None),
    ],
)
def test_classify_event_date(value, precision, day):
    assert occ.classify_event_date(value) == (precision, day)


def _from_utm(crs, x, y):
    lon, lat = Transformer.from_crs(crs, "EPSG:4326", always_xy=True).transform(x, y)
    return np.atleast_1d(lat), np.atleast_1d(lon)


@pytest.mark.parametrize("crs", ["EPSG:25831", "EPSG:23031"])
def test_utm_centroid_flags(crs):
    xs = np.array([431_500.0, 435_000.0, 431_800.0, 431_510.0])
    ys = np.array([4_617_500.0, 4_615_000.0, 4_617_500.0, 4_617_490.0])
    lat, lon = _from_utm(crs, xs, ys)
    on_1km, on_10km = occ.utm_centroid_flags(lat, lon)
    # 1 km centre; 10 km centre; 300 m off a centre; 10 m off (within tolerance)
    assert on_1km.tolist() == [True, False, False, True]
    assert on_10km.tolist() == [False, True, False, False]


def test_observer_key():
    df = pl.DataFrame(
        {
            "recordedBy": ["  Josep  Vilà ", "JOSEP VILA", "A. Pérez | B. Soler", None, ""],
            "datasetKey": ["d1", "d1", "d1", "d2", "d3"],
        }
    )
    keys = df.select(occ.observer_key())["observer"].to_list()
    assert keys == ["josep vila", "josep vila", "a. perez | b. soler", "unknown@d2", "unknown@d3"]


# A 20 × 20 km square around 41.7 N 1.8 E as the study area.
AREA_WGS = box(1.70, 41.60, 1.94, 41.78)


@pytest.fixture
def area():
    return boundary.clip_area(AREA_WGS, buffer_m=0.0)


def record(**kw):
    base = {
        "gbifID": 1,
        "datasetKey": "d1",
        "occurrenceID": None,
        "class": "Agaricomycetes",
        "species": "Lactarius deliciosus",
        "taxonKey": 5248629,
        "decimalLatitude": 41.7012,
        "decimalLongitude": 1.8034,
        "coordinateUncertaintyInMeters": 707.0,
        "eventDate": "2005-10-20",
        "year": 2005,
        "basisOfRecord": "HUMAN_OBSERVATION",
        "recordedBy": "someone",
        "occurrenceStatus": "PRESENT",
    }
    return base | kw


def frame(rows):
    return pl.DataFrame(rows, schema_overrides={"coordinateUncertaintyInMeters": pl.Float64})


def test_filters_in_order(area):
    lat10, lon10 = _from_utm("EPSG:25831", 405_000.0, 4_615_000.0)  # 10 km centre
    lat1, lon1 = _from_utm("EPSG:25831", 401_500.0, 4_617_500.0)  # 1 km centre
    rows = [
        record(gbifID=1),  # kept
        record(gbifID=2, occurrenceStatus="ABSENT"),
        record(gbifID=3, decimalLatitude=42.5),  # outside
        record(gbifID=4, eventDate="2005-10"),  # month only
        record(gbifID=5, eventDate="1996-10-20", year=1996),
        record(gbifID=6, coordinateUncertaintyInMeters=2000.0),
        record(gbifID=7, coordinateUncertaintyInMeters=1414.0, recordedBy="b", occurrenceID="o7"),
        record(
            gbifID=8,
            coordinateUncertaintyInMeters=None,
            decimalLatitude=lat10[0],
            decimalLongitude=lon10[0],
        ),
        record(
            gbifID=9,
            coordinateUncertaintyInMeters=None,
            decimalLatitude=lat1[0],
            decimalLongitude=lon1[0],
        ),
        record(
            gbifID=10,
            coordinateUncertaintyInMeters=7071.0,
            decimalLatitude=lat10[0],
            decimalLongitude=lon10[0],
        ),
        record(gbifID=11, datasetKey="d2"),  # copy of 1 in another dataset
        record(gbifID=12, recordedBy="c", occurrenceID="o7"),  # occurrenceID of 7 again
        record(gbifID=13, occurrenceID="o13"),  # same person, spot and day as 1: kept
        record(gbifID=14, basisOfRecord="MATERIAL_SAMPLE", recordedBy="d"),  # DNA sample
    ]
    df = occ.annotate(frame(rows), area)
    kept, log = occ.filter_records(df, date(2026, 10, 18))
    assert kept["gbifID"].to_list() == [1, 7, 9, 13]
    assert kept.filter(pl.col("gbifID") == 9)["on_utm1km"].item() is True
    assert kept.filter(pl.col("gbifID") == 9)["uncertainty_missing"].item() is True
    assert [n for _, n in log] == [14, 13, 12, 11, 10, 9, 7, 6, 5, 4]
    assert log[-2][0] == "duplicate occurrenceID removed"
    assert log[-1][0] == "cross-dataset copies removed"


def test_cross_dataset_copy_keeps_the_dataset_with_the_lowest_gbif_id():
    df = frame(
        [
            record(gbifID=5, datasetKey="b"),
            record(gbifID=2, datasetKey="a"),
            record(gbifID=9, datasetKey="b"),
            record(gbifID=3, datasetKey="a", recordedBy="x"),
        ]
    )
    df = df.with_columns(pl.col("eventDate").str.to_date().alias("event_day"))
    out = occ.drop_cross_dataset_copies(df)
    assert sorted(out["gbifID"].to_list()) == [2, 3]  # dataset a wins; "x" is another observer


def test_to_cells_assigns_monday_week(area):
    rows = [record(gbifID=1, eventDate="2005-10-23"), record(gbifID=2, eventDate="2005-10-24")]
    kept, _ = occ.filter_records(occ.annotate(frame(rows), area), date(2026, 1, 1))
    out = occ.to_cells(kept)
    assert out["week_start"].to_list() == [date(2005, 10, 17), date(2005, 10, 24)]  # Sun, Mon
    assert out["cell"].n_unique() == 1


def test_inside_uses_utm_buffer():
    area = boundary.clip_area(AREA_WGS, buffer_m=1000.0)
    # 0.005° (~550 m) east of the east edge: inside the 1 km buffer; 0.02° (~1.7 km): outside.
    lat = np.array([41.7, 41.7])
    lon = np.array([1.945, 1.96])
    assert occ.inside(area, lat, lon).tolist() == [True, False]


def test_gbif_wkt_contains_clip_area_and_is_ccw():
    wkt = boundary.gbif_wkt(AREA_WGS)
    geom = shapely.from_wkt(wkt)
    assert boundary.to_utm(geom).contains(boundary.clip_area(AREA_WGS))
    assert geom.exterior.is_ccw
    with pytest.raises(ValueError):
        boundary.gbif_wkt(AREA_WGS, buffer_m=1200, simplify_m=500)


def _gbif_zip(directory, key="k"):
    cols = [*occ.COLUMNS, "locality"]
    rows = [
        {**record(gbifID=1, year=2005), "locality": "Solsona"},
        {**record(gbifID=2, year=2006, decimalLatitude=None), "locality": ""},
    ]
    text = "\n".join(
        "\t".join("" if r.get(c) is None else str(r.get(c, "")) for c in cols)
        for r in [dict(zip(cols, cols, strict=True)), *rows]
    )
    path = directory / f"{key}.zip"
    with zipfile.ZipFile(path, "w") as z:
        z.writestr(f"{key}.csv", text + "\n")
    return path, directory / f"{key}.csv"


def test_zip_is_cached_as_parquet_and_csv_removed(tmp_path):
    zip_path, csv_path = _gbif_zip(tmp_path)
    first = occ.read_simple_csv(zip_path)
    assert (tmp_path / "k.parquet").exists() and not csv_path.exists()
    assert not list(tmp_path.glob("*.part"))
    assert "locality" in pl.read_parquet(tmp_path / "k.parquet").columns
    second = occ.read_simple_csv(zip_path)
    assert first.equals(second) and first.schema == second.schema
    assert first.columns == occ.COLUMNS and first["gbifID"].dtype == pl.Int64
    assert first["decimalLatitude"].to_list() == [41.7012, None]
    assert first["year"].dtype == pl.Int32


def test_leftover_extracted_csv_is_converted_and_removed(tmp_path):
    zip_path, csv_path = _gbif_zip(tmp_path)
    with zipfile.ZipFile(zip_path) as z:
        z.extract("k.csv", tmp_path)
    assert csv_path.exists()
    df = occ.read_simple_csv(zip_path)
    assert (tmp_path / "k.parquet").exists() and not csv_path.exists()
    assert df["gbifID"].to_list() == [1, 2]


def test_presence_statuses_kept_others_dropped(area):
    rows = [
        record(gbifID=1, occurrenceStatus="PRESENT"),
        record(gbifID=2, occurrenceStatus="DETECTED", recordedBy="b"),
        record(gbifID=3, occurrenceStatus="ABSENT", recordedBy="c"),
        record(gbifID=4, occurrenceStatus="SOMETHING_NEW", recordedBy="d"),
    ]
    df = occ.annotate(frame(rows), area)
    kept, log = occ.filter_records(df, date(2026, 10, 18))
    assert sorted(kept["gbifID"].to_list()) == [1, 2]
    assert log[1] == ("status present/detected", 2)
