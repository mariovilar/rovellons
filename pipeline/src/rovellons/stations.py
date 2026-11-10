"""Daily station rain (Meteocat XEMA, AEMET) in one long table, and day-boundary checks (H10).

- XEMA variable 1300 ("Precipitació acumulada diària"): values flagged "No representatiu" and
  missing values are dropped.
- AEMET ``prec``: decimal comma; ``Ip`` (inapreciable, a trace below 0.1 mm) is read as 0;
  ``Acum`` (a total accumulated over several days) is dropped, since its day is unknown [INF].

Day boundaries differ between sources (checked 2026-11-06, ``day_alignment``): ERA5-Land and
XEMA behave as 00–24 UTC days; AEMET and ROCIO_IBEB as 07–07 UTC days (AEMET's pluviometric
day). The check correlates each series with ERA5-Land day D and with the mix 17/24·D + 7/24·D+1,
which approximates a 07–07 UTC day from 00–24 UTC days.
"""

import glob

import numpy as np
import polars as pl

from rovellons import grid, paths

MIX_D, MIX_NEXT = 17 / 24, 7 / 24  # share of a 07–07 UTC day falling on UTC days D and D+1


def xema_daily() -> pl.DataFrame:
    x = pl.read_parquet(paths.raw("xema") / "daily_1300.parquet")
    # A missing status is not a flag: only "No representatiu" drops a value (ne_missing keeps
    # nulls, which ``!=`` would turn into null and ``filter`` would drop).
    keep = pl.col("valor").is_not_null() & pl.col("estat").ne_missing("No representatiu")
    return x.filter(keep).select(
        pl.lit("xema").alias("network"),
        pl.col("codi_estacio").alias("station"),
        pl.col("data_lectura").alias("date"),
        pl.col("valor").alias("p_mm"),
    )


def parse_aemet_prec(rows: pl.DataFrame) -> pl.DataFrame:
    """``fecha``, ``indicativo``, ``prec`` (strings) → network, station, date, p_mm."""
    prec = pl.when(pl.col("prec") == "Ip").then(pl.lit("0")).otherwise(pl.col("prec"))
    return (
        rows.with_columns(prec.alias("prec"))
        .filter(pl.col("prec").str.contains(r"^\d+(,\d+)?$"))
        .select(
            pl.lit("aemet").alias("network"),
            pl.col("indicativo").alias("station"),
            pl.col("fecha").str.to_date().alias("date"),
            pl.col("prec").str.replace(",", ".").cast(pl.Float64).alias("p_mm"),
        )
    )


def aemet_daily() -> pl.DataFrame:
    files = sorted(glob.glob(str(paths.raw("aemet") / "daily" / "*.parquet")))
    rows = pl.concat([pl.read_parquet(f, columns=["fecha", "indicativo", "prec"]) for f in files])
    return parse_aemet_prec(rows)


def with_shifted_reference(reference: pl.DataFrame) -> pl.DataFrame:
    """Reference daily rain per ``point_id`` plus day D−1, D+1 and the 07–07 UTC mix."""
    ref = reference.sort("point_id", "date").with_columns(
        pl.col("p_ref").shift(1).over("point_id").alias("ref_prev"),
        pl.col("p_ref").shift(-1).over("point_id").alias("ref_next"),
    )
    return ref.with_columns(
        (MIX_D * pl.col("p_ref") + MIX_NEXT * pl.col("ref_next")).alias("ref_0707")
    )


def day_alignment(series: pl.DataFrame, reference: pl.DataFrame, min_days: int = 1000) -> dict:
    """Median correlation of each series with the reference on D−1, D, the 07–07 mix and D+1.

    ``series``: group, id, point_id, date, p_mm. ``reference``: point_id, date, p_ref.
    """
    j = series.join(with_shifted_reference(reference), on=["point_id", "date"]).drop_nulls()
    cols = {"D-1": "ref_prev", "D": "p_ref", "07-07 UTC mix": "ref_0707", "D+1": "ref_next"}
    per = (
        j.group_by("group", "id")
        .agg(pl.len().alias("days"), *[pl.corr("p_mm", c).alias(k) for k, c in cols.items()])
        .filter(pl.col("days") >= min_days)
    )
    out = {}
    for (g,), d in per.group_by("group"):
        out[g] = {
            "series": d.height,
            **{k: round(float(d[k].median()), 3) for k in cols},
            "share_mix_beats_D": round(float((d["07-07 UTC mix"] > d["D"]).mean()), 3),
        }
    return out


def run_day_alignment(max_km: float = 7.0) -> dict:
    """XEMA, AEMET and ROCIO_IBEB against ERA5-Land daily rain, 1997–2022."""
    from rovellons import terrain
    from rovellons.ingest import era5land, rocio

    daily, _ = era5land.load_daily()
    points = daily.select("point_id", "lat", "lon").unique().sort("point_id")
    reference = daily.select("point_id", "date", pl.col("p_mm").alias("p_ref"))

    st = terrain.stations()
    idx, dist = grid.nearest_point(
        st["lat"].to_numpy(),
        st["lon"].to_numpy(),
        points["lat"].to_numpy(),
        points["lon"].to_numpy(),
    )
    st = st.with_columns(
        pl.Series("point_id", points["point_id"].to_numpy()[idx]), pl.Series("km", dist)
    ).filter(pl.col("km") < max_km)
    obs = pl.concat([xema_daily(), aemet_daily()]).filter(
        pl.col("date").is_between(pl.date(1997, 1, 1), pl.date(2022, 12, 30))
    )
    station_series = obs.join(
        st.select("network", "station", "point_id"), on=["network", "station"]
    )
    station_series = station_series.select(
        pl.col("network").alias("group"), pl.col("station").alias("id"), "point_id", "date", "p_mm"
    )

    r = rocio.load()
    valid = np.isfinite(r.precipitation.isel(time=0).values.ravel())
    lat, lon = r.lat.values.ravel()[valid], r.lon.values.ravel()[valid]
    gidx, gdist = grid.nearest_point(points["lat"].to_numpy(), points["lon"].to_numpy(), lat, lon)
    near = gdist < 3.0  # ERA5-Land points with a ROCIO grid point within 3 km
    flat = np.flatnonzero(valid)[gidx[near]]
    values = r.precipitation.values.reshape(r.sizes["time"], -1)[:, flat]
    dates = r.time.values.astype("datetime64[D]")
    ids = points["point_id"].to_numpy()[near]
    rocio_series = pl.DataFrame(
        {
            "group": "rocio",
            "id": np.tile(ids, len(dates)).astype(str),
            "point_id": np.tile(ids, len(dates)),
            "date": np.repeat(dates, len(ids)),
            "p_mm": values.ravel().astype(float),
        }
    )
    return day_alignment(
        pl.concat([station_series, rocio_series], how="vertical_relaxed"), reference
    )
