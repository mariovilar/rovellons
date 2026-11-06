"""Compare ``interp`` with meteoland on meteoland's example data (ADR-0017, arm B check).

Reads the CSV files written by ``reference/interp/meteoland_check.R`` (file exchange only,
ADR-0010) and reports: occurrence agreement and error of the interpolation without elevation
correction, the POPcrit direction, and leave-one-out skill of both implementations.
"""

import dataclasses

import numpy as np
import polars as pl

from rovellons import grid, interp, paths


def _read(name: str) -> pl.DataFrame:
    path = paths.data_root() / "reference" / "interp" / name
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


def run(initial_rp: float = 104_929.0) -> dict:
    """``initial_rp``: meteoland replaces 140 km by the stations' mean distance (params.csv)."""
    st = _read("stations.csv")
    ids = st["stationID"].unique(maintain_order=True).to_list()
    order = {k: i for i, k in enumerate(ids)}
    meta = st.unique("stationID", keep="first").sort(pl.col("stationID").replace_strict(order))
    P = st.pivot(on="stationID", index="date", values="Precipitation").sort("date")
    P = P.select(ids).to_numpy().astype(float)
    lat, lon = meta["lat"].to_numpy(), meta["lon"].to_numpy()
    z = meta["elevation"].to_numpy().astype(float)
    dist = 1000 * grid.haversine_km(lat[:, None], lon[:, None], lat[None, :], lon[None, :])
    base = interp.Params(initial_rp=initial_rp)

    # 1. Without elevation correction, at the station sites.
    f0 = _read("targets_fmax0.csv").pivot(on="target", index="date", values="Precipitation")
    ref0 = f0.sort("date").select([str(t) for t in range(1, len(ids) + 1)]).to_numpy()
    no_f = dataclasses.replace(base, f_max=0.0)
    smooth = interp.smooth(P, base.st)
    ours0 = np.array(
        [interp.interpolate_day(dist, z, z, P[d], smooth[d], no_f) for d in range(len(P))]
    )
    ok = np.isfinite(ref0)
    pop = []
    for d in range(len(P)):
        have = np.isfinite(P[d])
        w = interp.adaptive_weights(dist[:, have], base.alpha_event, base.n_event, base)
        pop.append((w * (P[d][have] > 0)).sum(1) / w.sum(1))
    pop = np.array(pop)

    # 2. Leave-one-out with defaults, against meteoland's interpolation_cross_validation.
    cv = _read("cv_errors.csv").select(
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
        "stations": len(ids),
        "days": len(P),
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
