"""Data diagnostics before modelling: date precision, location precision, observer coverage.

The output is a Markdown report in data/processed/; numbers that go into docs/ are copied from
it by hand with the `[DATA]` label and the download DOI.
"""

from datetime import date

import polars as pl

from rovellons import occurrences, paths, taxa
from rovellons.ingest import boundary, gbif


def decade() -> pl.Expr:
    y = pl.col("year")
    return (
        pl.when(y.is_null())
        .then(pl.lit("unknown"))
        .otherwise((y // 10 * 10).cast(pl.String) + "s")
        .alias("decade")
    )


def day_level_share(df: pl.DataFrame, by: list[str]) -> pl.DataFrame:
    """Records and the share with a day-level date, per group."""
    return (
        df.group_by(by)
        .agg(
            pl.len().alias("records"),
            (pl.col("date_precision") == "day").sum().alias("day_level"),
        )
        .with_columns((100 * pl.col("day_level") / pl.col("records")).round(1).alias("day_level_%"))
        .sort(by)
    )


def precision_mix(df: pl.DataFrame) -> pl.DataFrame:
    return df.group_by("date_precision").len().sort("date_precision")


def uncertainty_summary(df: pl.DataFrame) -> pl.DataFrame:
    """Per dataset: records without uncertainty and how many sit on UTM grid centres."""
    missing = pl.col("uncertainty_missing")
    return (
        df.group_by("dataset")
        .agg(
            pl.len().alias("records"),
            missing.sum().alias("unc_missing"),
            (missing & pl.col("on_utm1km")).sum().alias("missing_on_1km"),
            (missing & pl.col("on_utm10km")).sum().alias("missing_on_10km"),
            (~missing & pl.col("on_utm10km")).sum().alias("stated_on_10km"),
        )
        .sort("records", descending=True)
    )


def observer_summary(df: pl.DataFrame) -> pl.DataFrame:
    """Per dataset: share of records without recordedBy."""
    return (
        df.group_by("dataset")
        .agg(
            pl.len().alias("records"),
            pl.col("observer").str.starts_with("unknown@").sum().alias("no_recordedBy"),
        )
        .with_columns(
            (100 * pl.col("no_recordedBy") / pl.col("records")).round(1).alias("no_recordedBy_%")
        )
        .sort("records", descending=True)
    )


def _md(df: pl.DataFrame) -> str:
    cols = df.columns
    lines = ["| " + " | ".join(cols) + " |", "|" + "---|" * len(cols)]
    lines += [
        "| " + " | ".join("" if v is None else str(v) for v in row) + " |" for row in df.iter_rows()
    ]
    return "\n".join(lines)


def _with_titles(df: pl.DataFrame) -> pl.DataFrame:
    titles = gbif.dataset_titles(df["datasetKey"].unique().to_list())
    return df.with_columns(
        pl.col("datasetKey").replace_strict(titles, default=None).alias("dataset")
    )


def run(last_day: date | None = None) -> str:
    last_day = last_day or date.today()
    area = boundary.clip_area(boundary.load())
    sections = [f"# Diagnostics ({date.today()})\n"]
    kept = {}
    for query in gbif.QUERIES:
        archive, meta = gbif.latest(query)
        df = _with_titles(occurrences.annotate(occurrences.read_simple_csv(archive), area))
        in_cat = df.filter(
            pl.col("in_area") & pl.col("occurrenceStatus").is_in(occurrences.PRESENCE_STATUSES)
        )
        kept[query], log = occurrences.filter_records(df, last_day)
        sections.append(f"## {query}: GBIF download {meta.get('key')}, doi:{meta.get('doi')}\n")
        sections.append(f"Created {meta.get('created')}; {meta.get('totalRecords')} records.\n")
        sections.append(
            "### Filters\n\n" + _md(pl.DataFrame(log, schema=["step", "records"], orient="row"))
        )
        if query == "deliciosi":
            in_cat = in_cat.with_columns(decade())
            sections.append(
                "### Date precision (inside Catalonia + 1 km)\n\n" + _md(precision_mix(in_cat))
            )
            sections.append(
                "### Day-level dates by decade\n\n" + _md(day_level_share(in_cat, ["decade"]))
            )
            sections.append(
                "### Day-level dates by dataset\n\n" + _md(day_level_share(in_cat, ["dataset"]))
            )
            sections.append(
                "### Day-level dates by dataset and decade\n\n"
                + _md(day_level_share(in_cat, ["dataset", "decade"]))
            )
        sections.append(
            "### Coordinate uncertainty (inside Catalonia + 1 km)\n\n"
            + _md(uncertainty_summary(in_cat))
        )
    background = kept["fungi"].filter(~pl.col("class").is_in(list(taxa.LICHENIZED_CLASSES)))
    sections.append(
        "## Missing recordedBy, kept presences\n\n" + _md(observer_summary(kept["deliciosi"]))
    )
    sections.append(
        "## Missing recordedBy, kept background (no lichenized classes)\n\n"
        + _md(observer_summary(background))
    )
    residual = background.filter(
        pl.col("dataset").str.to_lowercase().str.contains("lichen|liquen|líquen")
    )
    sections.append(
        "## Background records left from lichen datasets after the class filter\n\n"
        + _md(residual.group_by("dataset", "class").len().sort("len", descending=True))
    )
    report = "\n\n".join(sections) + "\n"
    (paths.processed() / "diagnostics.md").write_text(report)
    return report
