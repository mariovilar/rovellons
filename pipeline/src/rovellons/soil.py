"""Summer soil-stress days per ERA5-Land grid point and season (H12).

From ``edh_soil_daily.nc`` (``ingest.era5land.fetch_soil``, daily means of layer 1, 0–7 cm):

- A **stress day** is a June–August day whose soil moisture lies below the point's 10th
  percentile of June–August days of the training seasons, while the daily mean soil temperature
  exceeds 20 °C (owner's choice, 2026-11-09: a relative form of the thresholds of Castaño et al.
  2017).
- Per point and season S: ``stress_days`` over 1 June – 31 August of calendar year S, the summer
  just before the autumn of season S (August S – July S+1). Summers with missing days are
  dropped. ``swvl1_mean`` and ``stl1_mean_c`` are kept for description.

Written to ``data/processed/era5_soil_stress.parquet``.
"""

import polars as pl
import xarray as xr

from rovellons import paths, splits
from rovellons.ingest import era5land

SOIL_T_C = 20.0
MOISTURE_Q = 0.1
SUMMER_DAYS = 92  # 30 + 31 + 31


def daily_table(ds: xr.Dataset) -> pl.DataFrame:
    df = pl.from_pandas(ds[["stl1", "swvl1"]].to_dataframe().reset_index()).drop_nulls()
    df = df.rename({"valid_time": "date", "latitude": "lat", "longitude": "lon"})
    return df.with_columns(
        pl.Series("point_id", era5land.point_id(df["lat"].to_numpy(), df["lon"].to_numpy())),
        pl.col("date").cast(pl.Date),
        (pl.col("stl1") - 273.15).alias("stl1_c"),
    ).select("point_id", "date", "stl1_c", "swvl1")


def summer(daily: pl.DataFrame) -> pl.DataFrame:
    return daily.filter(pl.col("date").dt.month().is_in(era5land.SOIL_MONTHS))


def thresholds(daily: pl.DataFrame) -> pl.DataFrame:
    """Per point: the 10th percentile of June–August soil moisture over training seasons."""
    return (
        summer(daily)
        .filter(pl.col("date").dt.year() <= splits.LAST_TRAIN_SEASON)
        .group_by("point_id")
        .agg(pl.col("swvl1").quantile(MOISTURE_Q, "linear").alias("swvl1_p10"))
    )


def season_stress(daily: pl.DataFrame) -> pl.DataFrame:
    d = summer(daily).join(thresholds(daily), on="point_id")
    stress = (pl.col("swvl1") < pl.col("swvl1_p10")) & (pl.col("stl1_c") > SOIL_T_C)
    return (
        d.group_by("point_id", pl.col("date").dt.year().cast(pl.Int32).alias("season"))
        .agg(
            stress.sum().cast(pl.Int16).alias("stress_days"),
            pl.len().alias("n_days"),
            pl.col("swvl1").mean().alias("swvl1_mean"),
            pl.col("stl1_c").mean().alias("stl1_mean_c"),
        )
        .filter(pl.col("n_days") == SUMMER_DAYS)
        .drop("n_days")
        .sort("point_id", "season")
    )


def build() -> pl.DataFrame:
    with xr.open_dataset(paths.raw("era5land") / "edh_soil_daily.nc", engine="h5netcdf") as ds:
        daily = daily_table(ds.load())
    keep = pl.read_parquet(paths.processed() / "h3r7_cell_point.parquet")["point_id"].unique()
    out = season_stress(daily.filter(pl.col("point_id").is_in(keep.implode())))
    out.write_parquet(paths.processed() / "era5_soil_stress.parquet")
    return out
