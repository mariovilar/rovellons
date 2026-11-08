"""Weekly dry-wind features per ERA5-Land grid point (H11).

From ``edh_dry_daily.nc`` (``ingest.era5land.fetch_dryness``): for each point and ISO week, over
the 7 days ending on the week's cutoff (the Sunday before it starts, as for every weather
feature of the weekly table):

- ``dwi_7d``: the maximum daily dry-wind index, max hourly VPD (kPa) × mean hourly wind (m/s);
- ``vpd_7d``, ``ws_7d``: the maxima of daily max VPD and of daily mean wind;
- ``ep90_7d``: whether any of the 7 days had both daily max VPD and daily mean wind at or above
  the point's 90th percentiles over September–December days of the training seasons.

Weeks without 7 complete days are dropped. Written to
``data/processed/era5_dryness_week.parquet``.
"""

from datetime import timedelta

import polars as pl
import xarray as xr

from rovellons import paths, splits
from rovellons.ingest import era5land

WINDOW = 7
AUTUMN = (9, 10, 11, 12)
EPISODE_Q = 0.9


def daily_table(ds: xr.Dataset) -> pl.DataFrame:
    df = pl.from_pandas(ds[["vpd_max", "ws_mean"]].to_dataframe().reset_index()).drop_nulls()
    df = df.rename({"valid_time": "date", "latitude": "lat", "longitude": "lon"})
    return df.with_columns(
        pl.Series("point_id", era5land.point_id(df["lat"].to_numpy(), df["lon"].to_numpy())),
        pl.col("date").cast(pl.Date),
    ).select("point_id", "date", "vpd_max", "ws_mean")


def thresholds(daily: pl.DataFrame) -> pl.DataFrame:
    """Per point: 90th percentiles of daily max VPD and mean wind, Sep–Dec of training seasons."""
    season = pl.col("date").dt.year() - (pl.col("date").dt.month() < 8).cast(pl.Int32)
    return (
        daily.filter(pl.col("date").dt.month().is_in(AUTUMN) & (season <= splits.LAST_TRAIN_SEASON))
        .group_by("point_id")
        .agg(
            pl.col("vpd_max").quantile(EPISODE_Q, "linear").alias("vpd_p90"),
            pl.col("ws_mean").quantile(EPISODE_Q, "linear").alias("ws_p90"),
        )
    )


def weekly(daily: pl.DataFrame) -> pl.DataFrame:
    d = (
        daily.join(thresholds(daily), on="point_id")
        .with_columns(
            (pl.col("vpd_max") * pl.col("ws_mean")).alias("dwi"),
            (
                (pl.col("vpd_max") >= pl.col("vpd_p90")) & (pl.col("ws_mean") >= pl.col("ws_p90"))
            ).alias("ep"),
        )
        .sort("point_id", "date")
    )
    w = d.rolling("date", period=f"{WINDOW}d", group_by="point_id").agg(
        pl.col("dwi").max().alias("dwi_7d"),
        pl.col("vpd_max").max().alias("vpd_7d"),
        pl.col("ws_mean").max().alias("ws_7d"),
        pl.col("ep").any().alias("ep90_7d"),
        pl.len().alias("n_days"),
        pl.col("date").min().alias("first_day"),
    )
    return (
        w.filter(
            (pl.col("date").dt.weekday() == 7)
            & (pl.col("n_days") == WINDOW)
            & (pl.col("first_day") == pl.col("date") - timedelta(days=WINDOW - 1))
        )
        .with_columns((pl.col("date") + timedelta(days=1)).alias("week_start"))
        .select("point_id", "week_start", "dwi_7d", "vpd_7d", "ws_7d", "ep90_7d")
    )


def build() -> pl.DataFrame:
    with xr.open_dataset(paths.raw("era5land") / "edh_dry_daily.nc", engine="h5netcdf") as ds:
        daily = daily_table(ds.load())
    keep = pl.read_parquet(paths.processed() / "h3r7_cell_point.parquet")["point_id"].unique()
    out = weekly(daily.filter(pl.col("point_id").is_in(keep.implode())))
    out.write_parquet(paths.processed() / "era5_dryness_week.parquet")
    return out
