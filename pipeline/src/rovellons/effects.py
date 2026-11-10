"""Partial effects of the M1 GAM and the effort-covariate sensitivity model (ADR-0015, ADR-0016).

Both models are fitted once on all training cell-weeks with effort (no CV):

- main: the binomial share of fungal observer-days (weighted Bernoulli rows, as in ``models``);
- sensitivity: presence in the cell-week (``pres``), with the same terms plus a linear term in
  ``log(n_bg_obsdays)`` whose coefficient is estimated.

Each rain smooth is summarised by the contrast between its 95th and 5th training percentiles
(logit scale, 95% interval); Tmax and Tmin, which correlate strongly, only by joint contrasts
(warmer; wider diurnal range). The two models are compared contrast by contrast: a direction
found in only one of them is "not robust to the effort treatment" (ADR-0015). The model-implied
phenology is the fitted share by month, not the week × climate term alone (week and temperature
share the seasonal signal).
"""

import json
from datetime import UTC, datetime

import numpy as np
import polars as pl
from pygam import LogisticGAM, l

from rovellons import baselines, metrics, models, paths

QUANTILES = (0.05, 0.95)
GRID_POINTS = 25
Z95 = 1.959964


def fit_main(rows: pl.DataFrame, lam: models.Lams | None = None) -> LogisticGAM:
    """Main model with the tuned penalties (``models.tuned_lams``) unless ``lam`` is given."""
    X, y, w = models.expand(rows)
    return models.gam(lam or models.tuned_lams()).fit(X, y, weights=w)


def effort_matrix(rows: pl.DataFrame) -> np.ndarray:
    """M1 features plus ``log(n_bg_obsdays)`` as the last column."""
    log_effort = np.log(rows["n_bg_obsdays"].to_numpy().astype(float))
    return np.column_stack([models.features(rows), log_effort])


def fit_effort(rows: pl.DataFrame, lam: models.Lams | None = None) -> LogisticGAM:
    """Sensitivity model; the effort coefficient is unpenalised (estimated freely)."""
    terms = models.gam_terms(lam or models.tuned_lams()) + l(len(models.FEATURES), penalties=None)
    return LogisticGAM(terms).fit(effort_matrix(rows), rows["pres"].to_numpy().astype(float))


def contrast(gam: LogisticGAM, terms, x_lo: np.ndarray, x_hi: np.ndarray) -> dict:
    """Effect of moving from ``x_lo`` to ``x_hi`` (rows of X) through ``terms``, logit, ±95%.

    ``terms`` is one term index or several; several give a joint contrast with their covariance.
    """
    terms = (terms,) if isinstance(terms, int) else tuple(terms)
    idx = np.concatenate([gam.terms.get_coef_indices(t) for t in terms])
    d = np.concatenate(
        [
            np.asarray(
                (
                    gam._modelmat(x_hi[None, :], term=t) - gam._modelmat(x_lo[None, :], term=t)
                ).todense()
            ).ravel()
            for t in terms
        ]
    )
    est = float(d @ gam.coef_[idx])
    se = float(np.sqrt(d @ gam.statistics_["cov"][np.ix_(idx, idx)] @ d))
    return {"estimate": est, "lo": est - Z95 * se, "hi": est + Z95 * se}


def direction(c: dict) -> str:
    """``+`` or ``−`` when the 95% interval excludes 0, else ``0``."""
    return "+" if c["lo"] > 0 else "−" if c["hi"] < 0 else "0"


def smooth_summary(
    gam: LogisticGAM, X: np.ndarray, smooth: list[str] = models.SMOOTH
) -> list[dict]:
    """Per smooth: 5th→95th percentile contrast and the curve over that range."""
    out = []
    centre = np.median(X, axis=0)
    for i, name in enumerate(smooth):
        lo_v, hi_v = np.quantile(X[:, i], QUANTILES)
        x_lo, x_hi = centre.copy(), centre.copy()
        x_lo[i], x_hi[i] = lo_v, hi_v
        grid = np.tile(centre, (GRID_POINTS, 1))
        grid[:, i] = np.linspace(lo_v, hi_v, GRID_POINTS)
        pdep, ci = gam.partial_dependence(term=i, X=grid, width=0.95)
        out.append(
            {
                "term": name,
                "x_lo": float(lo_v),
                "x_hi": float(hi_v),
                **contrast(gam, i, x_lo, x_hi),
                "row_lo": x_lo.tolist(),
                "row_hi": x_hi.tolist(),
                "curve": {
                    "x": grid[:, i].tolist(),
                    "effect": pdep.tolist(),
                    "lo": ci[:, 0].tolist(),
                    "hi": ci[:, 1].tolist(),
                },
            }
        )
    return out


def temperature_contrasts(gam: LogisticGAM, X: np.ndarray) -> list[dict]:
    """Joint Tmax/Tmin contrasts that stay inside the data (the two correlate at r ≈ 0.93).

    - warmer: mean of Tmax and Tmin from its 5th to 95th percentile, diurnal range at its median;
    - wider range: diurnal range (Tmax − Tmin) from its 5th to 95th percentile, mean at median.
    """
    tmax, tmin = models.SMOOTH.index("tmax_14d"), models.SMOOTH.index("tmin_14d")
    mean_t, dtr = (X[:, tmax] + X[:, tmin]) / 2, X[:, tmax] - X[:, tmin]
    centre = np.median(X, axis=0)

    def at(m, r):
        x = centre.copy()
        x[tmax], x[tmin] = m + r / 2, m - r / 2
        return x

    m_lo, m_hi = np.quantile(mean_t, QUANTILES)
    r_lo, r_hi = np.quantile(dtr, QUANTILES)
    m_mid, r_mid = np.median(mean_t), np.median(dtr)
    pairs = {
        "warmer (mean T)": (m_lo, m_hi, at(m_lo, r_mid), at(m_hi, r_mid)),
        "wider diurnal range": (r_lo, r_hi, at(m_mid, r_lo), at(m_mid, r_hi)),
    }
    return [
        {
            "term": term,
            "x_lo": float(v_lo),
            "x_hi": float(v_hi),
            **contrast(gam, (tmax, tmin), x_lo, x_hi),
            "row_lo": x_lo.tolist(),
            "row_hi": x_hi.tolist(),
        }
        for term, (v_lo, v_hi, x_lo, x_hi) in pairs.items()
    ]


def phenology(gam: LogisticGAM, rows: pl.DataFrame) -> list[dict]:
    """Fitted vs observed share by month, for the coldest and warmest fifth of cells."""
    p = gam.predict_proba(models.features(rows))
    df = rows.with_columns(pl.Series("p", p))
    lo, hi = df["clim_tmax"].quantile(0.2), df["clim_tmax"].quantile(0.8)
    groups = {
        "coldest fifth": pl.col("clim_tmax") <= lo,
        "warmest fifth": pl.col("clim_tmax") >= hi,
    }
    out = []
    for name, cond in groups.items():
        by_month = (
            df.filter(cond)
            .group_by(pl.col("week_start").dt.month().alias("month"))
            .agg(
                ((pl.col("p") * pl.col("n_bg_obsdays")).sum() / pl.col("n_bg_obsdays").sum()).alias(
                    "fitted"
                ),
                (pl.col("n_pres_obsdays").sum() / pl.col("n_bg_obsdays").sum()).alias("observed"),
                pl.col("pres").sum().alias("presence_cell_weeks"),
                pl.len().alias("effort_cell_weeks"),
            )
            .sort("month")
        )
        out += [{"group": name, **r} for r in by_month.to_dicts()]
    return out


def linear_contrast(
    gam: LogisticGAM,
    X: np.ndarray,
    name: str,
    terms: tuple[str, ...],
    rows_mask=None,
    n_smooth: int = len(models.SMOOTH),
) -> dict:
    """5th→95th contrast of a parametric P + √P pair (``terms`` = (P, √P) in ``LINEAR``).

    ``rows_mask`` limits the percentiles to the rows where the pair is active; ``n_smooth`` is the
    number of single smooths before the tensor.
    """
    n_s = n_smooth
    j = [models.LINEAR.index(t) for t in terms]
    col = n_s + 2 + j[0]  # X column of P; √P follows
    values = X[rows_mask, col] if rows_mask is not None else X[:, col]
    lo_v, hi_v = np.quantile(values, QUANTILES)
    x_lo, x_hi = np.median(X, axis=0), np.median(X, axis=0)
    x_lo[col], x_lo[col + 1] = lo_v, np.sqrt(lo_v)
    x_hi[col], x_hi[col + 1] = hi_v, np.sqrt(hi_v)
    term_idx = tuple(n_s + 1 + k for k in j)  # after the smooths and the tensor
    return {
        "term": name,
        "x_lo": float(lo_v),
        "x_hi": float(hi_v),
        **contrast(gam, term_idx, x_lo, x_hi),
        "row_lo": x_lo.tolist(),
        "row_hi": x_hi.tolist(),
    }


def summary_contrasts(gam: LogisticGAM, X: np.ndarray) -> list[dict]:
    """Contrasts that can be read alone: smooths, rain terms, joint temperature contrasts.

    The single Tmax and Tmin contrasts are left out: holding one at its median while moving the
    other leaves the range of the data.
    """
    readable = [t for t in smooth_summary(gam, X) if t["term"] not in ("tmax_14d", "tmin_14d")]
    late = X[:, len(models.SMOOTH) + 2 + models.LINEAR.index("oct_p")] > 0
    return (
        [{k: v for k, v in t.items() if k != "curve"} for t in readable]
        + [
            linear_contrast(gam, X, "28-day rain (P + √P)", models.RAIN),
            linear_contrast(gam, X, "October rain, Nov–Dec weeks (P + √P)", models.OCTOBER, late),
        ]
        + temperature_contrasts(gam, X)
    )


def run() -> dict:
    rows = baselines.training_rows(models.COLUMNS)
    main, sens = fit_main(rows), fit_effort(rows)
    X, X_sens = models.features(rows), effort_matrix(rows)
    main_c, sens_c = summary_contrasts(main, X), summary_contrasts(sens, X_sens)
    comparison = []
    for a, b in zip(main_c, sens_c, strict=True):
        da, db = direction(a), direction(b)
        comparison.append(
            {"term": a["term"], "main": da, "sensitivity": db, "robust": da == db and da != "0"}
        )
    effort_idx = len(models.SMOOTH) + 1 + len(models.LINEAR)  # after smooths, tensor, linears
    e_idx = sens.terms.get_coef_indices(effort_idx)
    results = {
        "created": datetime.now(UTC).isoformat(timespec="seconds"),
        "lams": list(models.tuned_lams()),
        "training_cell_weeks": rows.height,
        "main": {
            "contrasts": main_c,
            "curves": smooth_summary(main, X),
            "phenology": phenology(main, rows),
        },
        "sensitivity": {
            "contrasts": sens_c,
            "log_effort_coef": float(sens.coef_[e_idx][0]),
            "log_effort_se": float(np.sqrt(sens.statistics_["cov"][e_idx[0], e_idx[0]])),
        },
        "comparison": comparison,
        "prediction_rank_correlation": metrics.spearman(
            main.predict_proba(X), sens.predict_proba(X_sens)
        ),
    }
    (paths.processed() / "m1_effects.json").write_text(json.dumps(results, indent=2))
    return {k: v for k, v in results.items() if k not in ("main",)} | {
        "main_contrasts": main_c,
        "phenology": results["main"]["phenology"],
    }


def export_reference() -> dict:
    """Training rows, pygam fits and contrast rows for the mgcv cross-check (ADR-0010).

    Written as CSV under data/reference/; reference/m1/ reads them. The pipeline never reads
    anything back from R.
    """
    rows = baselines.training_rows(models.COLUMNS)
    main = fit_main(rows)
    X = models.features(rows)
    cols = models.FEATURES
    out = paths.data_root() / "reference"
    out.mkdir(parents=True, exist_ok=True)
    pl.DataFrame(X, schema=cols, orient="row").with_columns(
        rows["n_pres_obsdays"], rows["n_bg_obsdays"], pl.Series("pygam_p", main.predict_proba(X))
    ).write_csv(out / "m1_rows.csv")
    records = [
        {
            "contrast": c["term"],
            "side": side,
            **dict(zip(cols, c[f"row_{side}"], strict=True)),
            "pygam_estimate": c["estimate"],
            "pygam_lo": c["lo"],
            "pygam_hi": c["hi"],
        }
        for c in summary_contrasts(main, X)
        for side in ("lo", "hi")
    ]
    pl.DataFrame(records).write_csv(out / "m1_contrasts.csv")
    return {"rows": rows.height, "contrasts": len(records) // 2, "dir": str(out)}
