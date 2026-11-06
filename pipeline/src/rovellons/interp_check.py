"""Compare ``interp`` with meteoland on meteoland's example data (ADR-0017, arm B check).

Reads the CSV files written by ``reference/interp/meteoland_check.R`` (file exchange only,
ADR-0010) and reports: occurrence agreement and error of the interpolation without elevation
correction, the POPcrit direction, and leave-one-out skill of both implementations.
"""

import dataclasses

import numpy as np
import polars as pl
from pyproj import Transformer

from rovellons import grid, interp, paths


def _read(name: str, mode: str) -> pl.DataFrame:
    path = paths.data_root() / "reference" / "interp" / mode / name
    return pl.read_csv(path, try_parse_dates=True, null_values="NA", infer_schema_length=None)


def _metrics(pred: np.ndarray, obs: np.ndarray) -> dict:
    ok = np.isfinite(pred) & np.isfinite(obs)
    p, o = pred[ok], obs[ok]
    return {
        "n": int(ok.sum()),
        "mae_mm": float(np.abs(p - o).mean()),
        "bias_mm": float((p - o).mean()),
        "corr": float(np.corrcoef(p, o)[0, 1]),
        "wet_agreement_1mm": float(((p >= 1) == (o >= 1)).mean()),
    }


def run(mode: str = "utm") -> dict:
    """``mode``: the CRS meteoland ran in (``utm`` or ``wgs84``, see the R script)."""
    params = _read("params.csv", mode)
    initial_rp = float(params.filter(pl.col("name") == "initial_Rp")["value"].item())
    st = _read("stations.csv", mode)
    ids = st["stationID"].unique(maintain_order=True).to_list()
    order = {k: i for i, k in enumerate(ids)}
    meta = st.unique("stationID", keep="first").sort(pl.col("stationID").replace_strict(order))
    P = st.pivot(on="stationID", index="date", values="Precipitation").sort("date")
    P = P.select(ids).to_numpy().astype(float)
    lat, lon = meta["lat"].to_numpy(), meta["lon"].to_numpy()
    z = meta["elevation"].to_numpy().astype(float)
    dist = 1000 * grid.haversine_km(lat[:, None], lon[:, None], lat[None, :], lon[None, :])
    # meteoland's own distances: planar, in the coordinates' units (metres in UTM, degrees in
    # WGS 84, the trap), for an exact replication.
    if mode == "utm":
        x, y = Transformer.from_crs("EPSG:4326", "EPSG:25831", always_xy=True).transform(lon, lat)
    else:
        x, y = lon, lat
    planar = np.hypot(x[:, None] - x[None, :], y[:, None] - y[None, :])
    base = interp.Params(initial_rp=initial_rp)

    # 1. Without elevation correction, at the station sites.
    f0 = _read("targets_fmax0.csv", mode).pivot(on="target", index="date", values="Precipitation")
    ref0 = f0.sort("date").select([str(t) for t in range(1, len(ids) + 1)]).to_numpy()
    no_f = dataclasses.replace(base, f_max=0.0)
    smooth = interp.smooth(P, base.st)
    ours0 = np.array(
        [interp.interpolate_day(dist, z, z, P[d], smooth[d], no_f) for d in range(len(P))]
    )
    ok = np.isfinite(ref0)
    replica = interp.Params.meteoland(initial_rp=initial_rp, f_max=0.0)
    smooth_u = interp.smooth(P, replica.st, mode="uniform")
    rep0 = np.array(
        [interp.interpolate_day(planar, z, z, P[d], smooth_u[d], replica) for d in range(len(P))]
    )
    full = _read("targets.csv", mode).filter(pl.col("kind") == "same")
    ref_full = full.pivot(on="target", index="date", values="Precipitation").sort("date")
    ref_full = ref_full.select([str(t) for t in range(1, len(ids) + 1)]).to_numpy()
    rep_prm = interp.Params.meteoland(initial_rp=initial_rp)
    rep_full = np.array(
        [interp.interpolate_day(planar, z, z, P[d], smooth_u[d], rep_prm) for d in range(len(P))]
    )
    pop = []
    for d in range(len(P)):
        have = np.isfinite(P[d])
        w = interp.adaptive_weights(dist[:, have], base.alpha_event, base.n_event, base)
        pop.append((w * (P[d][have] > 0)).sum(1) / w.sum(1))
    pop = np.array(pop)

    # 2. Leave-one-out with defaults, against meteoland's interpolation_cross_validation.
    cv = _read("cv_errors.csv", mode).select(
        "stationID", pl.col("dates").cast(pl.Date).alias("date"), "Precipitation_predicted"
    )
    ml = cv.pivot(on="stationID", index="date", values="Precipitation_predicted").sort("date")
    ml = ml.select(ids).to_numpy().astype(float)
    loo = {}
    for name, prm in {
        "unique pairs": base,
        "ordered pairs": dataclasses.replace(base, pairs="ordered"),
    }.items():
        out = np.full_like(P, np.nan)
        for s in range(len(ids)):
            keep = np.arange(len(ids)) != s
            for d in range(len(P)):
                out[d, s] = interp.interpolate_day(
                    dist[[s]][:, keep], z[[s]], z[keep], P[d, keep], smooth[d, keep], prm
                )[0]
        loo[name] = _metrics(out, P) | {"corr_with_meteoland": _metrics(out, ml)["corr"]}
    return {
        "mode": mode,
        "initial_rp_m": initial_rp,
        "stations": len(ids),
        "days": len(P),
        "replica_of_meteoland": {
            "no_elevation_correction": _metrics(rep0, ref0),
            "with_elevation_correction": _metrics(rep_full, ref_full),
        },
        "no_elevation_correction": {
            "occurrence_agreement": float(((ref0 > 0) == (ours0 > 0))[ok].mean()),
            "corr": float(np.corrcoef(ref0[ok], ours0[ok])[0, 1]),
            "agreement_if_wet_when_pop_ge_crit": float(
                ((pop >= base.pop_crit) == (ref0 > 0))[ok].mean()
            ),
            "agreement_if_wet_when_pop_lt_crit": float(
                ((pop < base.pop_crit) == (ref0 > 0))[ok].mean()
            ),
        },
        "loo": {"meteoland": _metrics(ml, P), **{f"ours, {k}": v for k, v in loo.items()}},
    }
