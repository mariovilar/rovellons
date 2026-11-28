"""GBIF occurrence records: parsing, date precision, location checks and filters.

The same functions clean the Deliciosi presences and the target-group background, so the two
counts stay comparable.
"""

import calendar
import re
import zipfile
from datetime import date
from pathlib import Path

import numpy as np
import polars as pl
import shapely
from pyproj import Transformer

from rovellons import grid

# GBIF writes occurrenceStatus = DETECTED (not PRESENT) in downloads since 2026-11-18 although the
# request predicate still says PRESENT; both mean presence (finding [DATA], 2026-11-28).
PRESENCE_STATUSES = ("PRESENT", "DETECTED")

# Columns read from a GBIF SIMPLE_CSV download (tab-separated, no quoting).
COLUMNS = [
    "gbifID",
    "datasetKey",
    "occurrenceID",
    "class",
    "species",
    "taxonKey",
    "decimalLatitude",
    "decimalLongitude",
    "coordinateUncertaintyInMeters",
    "eventDate",
    "year",
    "basisOfRecord",
    "recordedBy",
    "occurrenceStatus",
]

# Owner's defaults of 2026-10-24 (docs/data/weekly-table.md).
FIRST_YEAR = 1997
MAX_UNCERTAINTY_M = 1414.0  # about one res-7 edge (ADR-0012)
UTM_TOLERANCE_M = 25.0

PRECISIONS = ("day", "week", "month", "year", "coarser", "unparsed", "missing")


def _csv_options() -> dict:
    return {"separator": "\t", "quote_char": None, "infer_schema": False}


def _cache_zip(path: Path) -> Path:
    """Convert a GBIF zip to ``<key>.parquet`` once (all columns as strings); drop the CSV."""
    parquet = path.with_suffix(".parquet")
    if parquet.exists():
        return parquet
    csv = path.with_suffix(".csv")
    if not csv.exists():
        with zipfile.ZipFile(path) as z:
            (member,) = [n for n in z.namelist() if n.endswith(".csv")]
            z.extract(member, path.parent)
            (path.parent / member).rename(csv)
    part = parquet.with_name(parquet.name + ".part")
    pl.scan_csv(csv, **_csv_options()).sink_parquet(part, compression="zstd")
    part.rename(parquet)
    csv.unlink()
    return parquet


def read_simple_csv(path: Path) -> pl.DataFrame:
    """Read the occurrence table of a SIMPLE_CSV download (a zip, cached as Parquet, or a .csv)."""
    if path.suffix == ".zip":
        df = pl.read_parquet(_cache_zip(path), columns=COLUMNS)
    else:
        df = pl.read_csv(path, columns=COLUMNS, **_csv_options())
    return df.with_columns(
        pl.col("gbifID").cast(pl.Int64),
        pl.col("taxonKey").cast(pl.Int64, strict=False),
        pl.col("decimalLatitude").cast(pl.Float64, strict=False),
        pl.col("decimalLongitude").cast(pl.Float64, strict=False),
        pl.col("coordinateUncertaintyInMeters").cast(pl.Float64, strict=False),
        pl.col("year").cast(pl.Int32, strict=False),
    )


# ---------------------------------------------------------------- dates

_FULL = re.compile(r"^(\d{4})-(\d{2})-(\d{2})")
_MONTH = re.compile(r"^(\d{4})-(\d{2})$")
_YEAR = re.compile(r"^(\d{4})$")


def _bounds(token: str) -> tuple[date, date] | None:
    """First and last day covered by one ISO 8601 date token."""
    if m := _FULL.match(token):
        d = date(int(m[1]), int(m[2]), int(m[3]))
        return d, d
    if m := _MONTH.match(token):
        y, mo = int(m[1]), int(m[2])
        return date(y, mo, 1), date(y, mo, calendar.monthrange(y, mo)[1])
    if m := _YEAR.match(token):
        y = int(m[1])
        return date(y, 1, 1), date(y, 12, 31)
    return None


def classify_event_date(value: str | None) -> tuple[str, date | None]:
    """Precision of a GBIF ``eventDate`` and the day it names, if it names exactly one.

    Day level means a single calendar day: a full date (a time part is ignored) or an interval
    whose two ends are the same day. Coarser values are classed by the span they cover.
    """
    if value is None or not value.strip():
        return "missing", None
    parts = value.strip().split("/")
    if len(parts) > 2:
        return "unparsed", None
    try:
        ends = [_bounds(p) for p in parts]
    except ValueError:  # e.g. month 13
        return "unparsed", None
    if any(e is None for e in ends):
        return "unparsed", None
    start, end = ends[0][0], ends[-1][1]
    span = (end - start).days + 1
    if span < 1:
        return "unparsed", None
    if span == 1:
        return "day", start
    if span <= 7:
        return "week", None
    if span <= 31:
        return "month", None
    if span <= 366:
        return "year", None
    return "coarser", None


def with_date_precision(df: pl.DataFrame) -> pl.DataFrame:
    parsed = [classify_event_date(v) for v in df["eventDate"].to_list()]
    return df.with_columns(
        pl.Series("date_precision", [p for p, _ in parsed], dtype=pl.Enum(PRECISIONS)),
        pl.Series("event_day", [d for _, d in parsed], dtype=pl.Date),
    )


# ---------------------------------------------------------------- locations

# ETRS89 and ED50 UTM 31N: older Catalan grid records were published in ED50.
_UTM_CRS = ("EPSG:25831", "EPSG:23031")
_UTM = {crs: Transformer.from_crs("EPSG:4326", crs, always_xy=True) for crs in _UTM_CRS}


def _on_grid_centre(v: np.ndarray, size: float, tol: float) -> np.ndarray:
    return np.abs(np.mod(v, size) - size / 2) <= tol


def utm_centroid_flags(
    lat: np.ndarray, lon: np.ndarray, tol: float = UTM_TOLERANCE_M
) -> tuple[np.ndarray, np.ndarray]:
    """Whether each point sits on the centre of a 1 km or a 10 km UTM 31N square.

    Tested in ETRS89 and ED50. With a tolerance of 25 m, a random point passes the 1 km test by
    chance with probability about 2 × (50/1000)² = 0.5% [INF].
    """
    on_1km = np.zeros(len(lat), dtype=bool)
    on_10km = np.zeros(len(lat), dtype=bool)
    for transformer in _UTM.values():
        x, y = transformer.transform(lon, lat)
        on_1km |= _on_grid_centre(x, 1_000, tol) & _on_grid_centre(y, 1_000, tol)
        on_10km |= _on_grid_centre(x, 10_000, tol) & _on_grid_centre(y, 10_000, tol)
    return on_1km, on_10km


def inside(area_utm, lat: np.ndarray, lon: np.ndarray) -> np.ndarray:
    """Point-in-polygon test against a prepared geometry in ETRS89 / UTM 31N."""
    x, y = _UTM["EPSG:25831"].transform(lon, lat)
    return shapely.contains_xy(area_utm, x, y)


# ---------------------------------------------------------------- observers


def observer_key() -> pl.Expr:
    """Normalised ``recordedBy``; one anonymous observer per dataset when it is missing.

    A multi-name string ("A | B") is one observer: the whole string is kept.
    """
    name = (
        pl.col("recordedBy")
        .str.normalize("NFKD")
        .str.replace_all(r"\p{M}", "")
        .str.to_lowercase()
        .str.replace_all(r"\s+", " ")
        .str.strip_chars()
    )
    return (
        pl.when(name.is_null() | (name == ""))
        .then(pl.lit("unknown@") + pl.col("datasetKey"))
        .otherwise(name)
        .alias("observer")
    )


# ---------------------------------------------------------------- pipeline


def annotate(df: pl.DataFrame, area_utm) -> pl.DataFrame:
    """Add every flag used by the filters and diagnostics; drop nothing."""
    df = with_date_precision(df)
    has_xy = df["decimalLatitude"].is_not_null() & df["decimalLongitude"].is_not_null()
    lat = df["decimalLatitude"].fill_null(0.0).to_numpy()
    lon = df["decimalLongitude"].fill_null(0.0).to_numpy()
    on_1km, on_10km = utm_centroid_flags(lat, lon)
    in_area = inside(area_utm, lat, lon)
    has = has_xy.to_numpy()
    return df.with_columns(
        pl.Series("in_area", in_area & has),
        pl.Series("on_utm1km", on_1km & has),
        pl.Series("on_utm10km", on_10km & has),
        pl.col("coordinateUncertaintyInMeters").is_null().alias("uncertainty_missing"),
        observer_key(),
    )


def filter_records(df: pl.DataFrame, last_day: date) -> tuple[pl.DataFrame, list[tuple]]:
    """Apply the presence / background filters in order; return kept rows and a filter log."""
    steps = [
        ("status present/detected", pl.col("occurrenceStatus").is_in(PRESENCE_STATUSES)),
        # DNA samples (EUKARYOME, Tara Oceans, INSDC, …) are not field effort (owner, 2026-10-28).
        ("not MATERIAL_SAMPLE", pl.col("basisOfRecord") != "MATERIAL_SAMPLE"),
        ("inside Catalonia + 1 km", pl.col("in_area")),
        ("day-level date", pl.col("date_precision") == "day"),
        (
            f"{FIRST_YEAR} <= date <= {last_day}",
            pl.col("event_day").is_between(date(FIRST_YEAR, 1, 1), last_day),
        ),
        (
            f"uncertainty <= {MAX_UNCERTAINTY_M:.0f} m or missing",
            pl.col("uncertainty_missing")
            | (pl.col("coordinateUncertaintyInMeters") <= MAX_UNCERTAINTY_M),
        ),
        (
            "missing uncertainty not on a 10 km UTM centre",
            ~(pl.col("uncertainty_missing") & pl.col("on_utm10km")),
        ),
    ]
    log = [("downloaded", df.height)]
    for label, cond in steps:
        df = df.filter(cond)
        log.append((label, df.height))
    df = drop_duplicate_occurrence_ids(df)
    log.append(("duplicate occurrenceID removed", df.height))
    df = drop_cross_dataset_copies(df)
    log.append(("cross-dataset copies removed", df.height))
    return df, log


# Same observation: taxon, coordinates, day and recorder (owner's decision, 2026-10-24).
COPY_KEY = ["taxonKey", "decimalLatitude", "decimalLongitude", "event_day", "recordedBy"]


def drop_duplicate_occurrence_ids(df: pl.DataFrame) -> pl.DataFrame:
    """Keep the first record of each non-null occurrenceID."""
    oid = pl.col("occurrenceID").cast(pl.String)
    return df.filter(oid.is_null() | (oid == "") | oid.is_first_distinct())


def drop_cross_dataset_copies(df: pl.DataFrame) -> pl.DataFrame:
    """Drop copies of one observation published by several datasets.

    Within a group sharing ``COPY_KEY``, only the records of one dataset are kept (the one holding
    the lowest gbifID, for determinism). Several records of one dataset stay: multiple
    observations by one person on one day are real, and observer-days already control them.
    """
    first_dataset = pl.col("datasetKey").sort_by("gbifID").first().over(COPY_KEY)
    return df.filter(pl.col("datasetKey") == first_dataset)


def to_cells(df: pl.DataFrame) -> pl.DataFrame:
    """Add the H3 cell and the ISO week (Monday) of each kept record."""
    return df.with_columns(
        pl.Series(
            "cell",
            grid.cells_for_points(
                df["decimalLatitude"].to_numpy(), df["decimalLongitude"].to_numpy()
            ),
            dtype=pl.UInt64,
        ),
        pl.col("event_day").dt.truncate("1w").alias("week_start"),
    )
