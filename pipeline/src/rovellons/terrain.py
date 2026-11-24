"""Elevation of each H3 res-7 cell from the ICGC 90 m mosaic (ADR-0017).

Every valid 90 m sample is assigned to the H3 cell containing its centre. A cell gets the mean
and the count of its samples, plus the sample nearest to its centroid. Cells of the 1 km buffer
that reach the sea keep the mean of their land samples. Written to
``data/processed/h3r7_elevation.parquet``.

Distance to the coast (H5): the coast is the set of land samples ≤ ``COAST_MAX_M`` high next to a
no-data sample. ICGC's WCS returns the sea as no-data and the land borders lie higher, so this
approximates the shoreline [INF]; ``coast_km`` is the distance from the cell centroid.

Slope and orientation (H8): slope and the north component of the downslope direction, cos(aspect),
from centred differences on the 90 m grid. ``slope_mean_deg`` is the cell mean of slope;
``north_balance`` the cell mean of cos(aspect), with samples flatter than ``SLOPE_MIN_DEG`` counting
as 0. It runs from −1 (all south-facing slopes) to +1 (all north-facing) [INF].
"""

import numpy as np
import polars as pl
from pyproj import Transformer
from scipy import ndimage
from scipy.spatial import cKDTree

from rovellons import grid, paths
from rovellons.ingest import dem

COAST_MAX_M = 5.0
SLOPE_MIN_DEG = 5.0  # below this, aspect is not meaningful [INF]

_TO_WGS = Transformer.from_crs(dem.CRS, "EPSG:4326", always_xy=True)
_TO_UTM = Transformer.from_crs("EPSG:4326", dem.CRS, always_xy=True)


def _sample_cells(valid: np.ndarray, x: np.ndarray, y: np.ndarray):
    """Row, column and H3 cell of each ``valid`` sample."""
    rows, cols = np.nonzero(valid)
    lon, lat = _TO_WGS.transform(x[cols], y[rows])
    cells = grid.cells_for_points(np.asarray(lat), np.asarray(lon))
    return rows, cols, pl.Series("cell", cells, dtype=pl.UInt64)


def cell_elevation(elevation: np.ndarray, x: np.ndarray, y: np.ndarray) -> pl.DataFrame:
    """Mean and count of valid samples per H3 cell; ``elevation`` is (y, x) on a regular grid."""
    rows, cols, cells = _sample_cells(np.isfinite(elevation), x, y)
    return (
        pl.DataFrame({"cell": cells, "z": elevation[rows, cols]})
        .group_by("cell")
        .agg(pl.col("z").mean().alias("elev_mean_m"), pl.len().alias("elev_samples"))
    )


def slope_north(elevation: np.ndarray, step: float) -> tuple[np.ndarray, np.ndarray]:
    """Slope (degrees) and cos(aspect) per sample; rows run north to south.

    Centred differences, so edge samples and samples next to no-data are NaN. cos(aspect) is the
    north component of the downslope direction; it is 0 where the slope is below ``SLOPE_MIN_DEG``.
    """
    z = elevation.astype(float)
    dzdx = np.full_like(z, np.nan)
    dzdn = np.full_like(z, np.nan)
    dzdx[1:-1, 1:-1] = (z[1:-1, 2:] - z[1:-1, :-2]) / (2 * step)
    dzdn[1:-1, 1:-1] = (z[:-2, 1:-1] - z[2:, 1:-1]) / (2 * step)  # northwards
    grad = np.hypot(dzdx, dzdn)
    slope = np.degrees(np.arctan(grad))
    with np.errstate(invalid="ignore", divide="ignore"):
        north = np.where(slope >= SLOPE_MIN_DEG, -dzdn / grad, 0.0)
    north[np.isnan(slope)] = np.nan
    return slope, north


def cell_terrain(elevation: np.ndarray, x: np.ndarray, y: np.ndarray) -> pl.DataFrame:
    """Per H3 cell: ``slope_mean_deg`` and ``north_balance`` (mean cos(aspect), flat = 0)."""
    slope, north = slope_north(elevation, x[1] - x[0])
    rows, cols, cells = _sample_cells(np.isfinite(slope), x, y)
    return (
        pl.DataFrame({"cell": cells, "s": slope[rows, cols], "n": north[rows, cols]})
        .group_by("cell")
        .agg(pl.col("s").mean().alias("slope_mean_deg"), pl.col("n").mean().alias("north_balance"))
    )


def centroid_elevation(
    cells: np.ndarray, elevation: np.ndarray, x: np.ndarray, y: np.ndarray
) -> np.ndarray:
    """Sample nearest to each cell centroid (NaN outside the mosaic or at sea)."""
    lat, lon = grid.centroids(cells)
    cx, cy = _TO_UTM.transform(lon, lat)
    step = x[1] - x[0]
    i = np.rint((np.asarray(cx) - x[0]) / step).astype(int)
    j = np.rint((y[0] - np.asarray(cy)) / step).astype(int)  # y runs north to south
    ok = (i >= 0) & (i < len(x)) & (j >= 0) & (j < len(y))
    out = np.full(len(cells), np.nan, dtype="float32")
    out[ok] = elevation[j[ok], i[ok]]
    return out


def coast_points(elevation: np.ndarray, x: np.ndarray, y: np.ndarray) -> np.ndarray:
    """(n, 2) UTM coordinates of land samples ≤ ``COAST_MAX_M`` next to a no-data sample."""
    land = np.isfinite(elevation)
    edge = ndimage.binary_dilation(~land) & land
    with np.errstate(invalid="ignore"):
        rows, cols = np.nonzero(edge & (elevation <= COAST_MAX_M))
    return np.c_[x[cols], y[rows]]


def coast_distance_km(cells: np.ndarray, coast: np.ndarray) -> np.ndarray:
    """Distance (km) from each cell centroid to the nearest coast point."""
    lat, lon = grid.centroids(cells)
    cx, cy = _TO_UTM.transform(lon, lat)
    dist, _ = cKDTree(coast).query(np.c_[cx, cy])
    return dist / 1000.0


def build() -> dict:
    out_dir = paths.processed()
    cells = pl.read_parquet(out_dir / "h3r7_cell_point.parquet")["cell"]
    with dem.load() as ds:
        z, x, y = ds.elevation.values, ds.x.values, ds.y.values
    table = (
        pl.DataFrame({"cell": cells})
        .join(cell_elevation(z, x, y), on="cell", how="left")
        .join(cell_terrain(z, x, y), on="cell", how="left")
        .with_columns(
            pl.Series("elev_centroid_m", centroid_elevation(cells.to_numpy(), z, x, y)).fill_nan(
                None
            ),
            pl.Series("coast_km", coast_distance_km(cells.to_numpy(), coast_points(z, x, y))),
        )
    )
    table.write_parquet(out_dir / "h3r7_elevation.parquet")
    return {
        "cells": table.height,
        "without_samples": int(table["elev_samples"].null_count()),
        "elev_mean_m": [float(table["elev_mean_m"].min()), float(table["elev_mean_m"].max())],
        "median_samples": float(table["elev_samples"].median()),
        "coast_km": [float(table["coast_km"].min()), float(table["coast_km"].max())],
        "without_slope": int(table["north_balance"].null_count()),
        "north_balance": [
            float(table["north_balance"].min()),
            float(table["north_balance"].max()),
        ],
    }


def dms(value: str) -> float:
    """AEMET inventory coordinate such as ``'413512N'`` or ``'0012345W'`` → decimal degrees."""
    hemi, digits = value[-1], value[:-1]
    deg, minutes, seconds = int(digits[:-4]), int(digits[-4:-2]), int(digits[-2:])
    sign = -1.0 if hemi in "SW" else 1.0
    return sign * (deg + minutes / 60 + seconds / 3600)


def xema_stations() -> pl.DataFrame:
    """XEMA stations only (no AEMET inventory needed): network, id, lat, lon, altitude (m).

    The rebuild and update paths use this one: a fresh rebuild root has no
    ``raw/aemet/stations.json`` (ADR-0022)."""
    return pl.read_parquet(paths.raw("xema") / "stations.parquet").select(
        pl.lit("xema").alias("network"),
        pl.col("codi_estacio").alias("station"),
        pl.col("latitud").cast(pl.Float64).alias("lat"),
        pl.col("longitud").cast(pl.Float64).alias("lon"),
        pl.col("altitud").cast(pl.Float64).alias("altitude_m"),
    )


def stations() -> pl.DataFrame:
    """XEMA and Catalan AEMET stations: network, id, lat, lon and recorded altitude (m)."""
    import json

    from rovellons.ingest import aemet

    xema = xema_stations()
    inventory = json.loads((paths.raw("aemet") / "stations.json").read_text(encoding="utf-8"))
    rows = [s for s in inventory if s["provincia"] in aemet.PROVINCES]
    aemet_df = pl.DataFrame(
        {
            "network": ["aemet"] * len(rows),
            "station": [s["indicativo"] for s in rows],
            "lat": [dms(s["latitud"]) for s in rows],
            "lon": [dms(s["longitud"]) for s in rows],
            "altitude_m": [float(s["altitud"]) for s in rows],
        }
    )
    return pl.concat([xema, aemet_df])


def station_check() -> dict:
    """Recorded station altitude vs the DEM sample under the station."""
    st = stations()
    with dem.load() as ds:
        z, x, y = ds.elevation.values, ds.x.values, ds.y.values
    sx, sy = _TO_UTM.transform(st["lon"].to_numpy(), st["lat"].to_numpy())
    step = x[1] - x[0]
    i = np.rint((np.asarray(sx) - x[0]) / step).astype(int)
    j = np.rint((y[0] - np.asarray(sy)) / step).astype(int)
    ok = (i >= 0) & (i < len(x)) & (j >= 0) & (j < len(y))
    dem_z = np.full(st.height, np.nan)
    dem_z[ok] = z[j[ok], i[ok]]
    out = st.with_columns(pl.Series("dem_m", dem_z).fill_nan(None)).with_columns(
        (pl.col("altitude_m") - pl.col("dem_m")).alias("diff_m")
    )
    out.write_parquet(paths.processed() / "station_elevation.parquet")
    summary = {}
    for net in ("xema", "aemet"):
        d = out.filter(pl.col("network") == net)
        diff = d["diff_m"].drop_nulls()
        summary[net] = {
            "stations": d.height,
            "on_dem": diff.len(),
            "median_abs_diff_m": float(diff.abs().median()),
            "p95_abs_diff_m": float(diff.abs().quantile(0.95)),
            "over_100_m": int((diff.abs() > 100).sum()),
        }
    return summary
