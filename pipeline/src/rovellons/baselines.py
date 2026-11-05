"""Baselines of ADR-0015, cross-validated on the training seasons only.

Every share is shrunk towards a parent share with the weight of ``PRIOR_TRIALS`` observer-days,
so a group with no Deliciosi record never gets a share of exactly 0 `[INF: implementation
choice, not fixed by ADR-0015]`.
"""

import json
from datetime import UTC, datetime

import numpy as np
import polars as pl

from rovellons import metrics, paths, splits

PRIOR_TRIALS = 1.0
RAIN_WINDOWS = (7, 14, 21, 28, 35)
RAIN_THRESHOLDS = tuple(range(0, 205, 5))  # mm
PRIMARY_MONTHS = (9, 10, 11, 12)  # weeks starting September–December (ADR-0015)
COLUMNS = ["cell", "week_start", "iso_week", "pres", "n_pres_obsdays", "n_bg_obsdays"] + [
    f"p_{n}d" for n in RAIN_WINDOWS
]


def _shrunk(y: pl.Expr, n: pl.Expr, prior: pl.Expr | float) -> pl.Expr:
    return (y + PRIOR_TRIALS * prior) / (n + PRIOR_TRIALS)


def _overall(train: pl.DataFrame) -> float:
    return train["n_pres_obsdays"].sum() / train["n_bg_obsdays"].sum()


def _group_share(train: pl.DataFrame, keys: list[str], prior) -> pl.DataFrame:
    return train.group_by(keys).agg(
        _shrunk(pl.col("n_pres_obsdays").sum(), pl.col("n_bg_obsdays").sum(), prior).alias("p")
    )


def constant(train: pl.DataFrame, test: pl.DataFrame) -> np.ndarray:
    """Overall training share: the floor every model must clear."""
    return np.full(test.height, _overall(train))


def climatology(train: pl.DataFrame, test: pl.DataFrame) -> np.ndarray:
    """Training share by ISO week of year, shrunk to the overall share."""
    p0 = _overall(train)
    weeks = _group_share(train, ["iso_week"], p0)
    return test.join(weeks, on="iso_week", how="left")["p"].fill_null(p0).to_numpy()


def climatology_by_cluster(train: pl.DataFrame, test: pl.DataFrame) -> np.ndarray:
    """Share by environmental cluster × ISO week, shrunk to the pooled week share.

    Not for environmental CV, where the held-out fold is a whole cluster.
    """
    p0 = _overall(train)
    weeks = _group_share(train, ["iso_week"], p0).rename({"p": "p_week"})
    by = (
        train.join(weeks, on="iso_week")
        .group_by("env_fold", "iso_week")
        .agg(
            _shrunk(
                pl.col("n_pres_obsdays").sum(),
                pl.col("n_bg_obsdays").sum(),
                pl.col("p_week").first(),
            ).alias("p")
        )
    )
    out = test.join(weeks, on="iso_week", how="left").join(
        by, on=["env_fold", "iso_week"], how="left"
    )
    return out["p"].fill_null(out["p_week"]).fill_null(p0).to_numpy()


def fit_rain_rule(train: pl.DataFrame) -> dict:
    """Window N and threshold X of "≥ X mm in the last N days" with the lowest training deviance."""
    p0 = _overall(train)
    y, n = train["n_pres_obsdays"].to_numpy(), train["n_bg_obsdays"].to_numpy()
    best = None
    for window in RAIN_WINDOWS:
        rain = train[f"p_{window}d"].to_numpy()
        for x in RAIN_THRESHOLDS:
            wet = rain >= x
            shares = {
                side: (y[mask].sum() + PRIOR_TRIALS * p0) / (n[mask].sum() + PRIOR_TRIALS)
                for side, mask in (("wet", wet), ("dry", ~wet))
            }
            dev = metrics.binomial_deviance(y, n, np.where(wet, shares["wet"], shares["dry"]))
            if best is None or dev < best["deviance"]:
                best = {"window": window, "threshold_mm": x, **shares, "deviance": dev}
    return best


def rain_rule(train: pl.DataFrame, test: pl.DataFrame) -> np.ndarray:
    rule = fit_rain_rule(train)
    wet = test[f"p_{rule['window']}d"].to_numpy() >= rule["threshold_mm"]
    return np.where(wet, rule["wet"], rule["dry"])


BASELINES = {
    "constant": constant,
    "climatology": climatology,
    "climatology_by_cluster": climatology_by_cluster,
    "rain_rule": rain_rule,
}
SCHEMES = {
    "spatial": ("spatial_fold", list(BASELINES)),
    "environmental": ("env_fold", [b for b in BASELINES if b != "climatology_by_cluster"]),
}


def out_of_fold(rows: pl.DataFrame, fold_col: str, names: list[str]) -> pl.DataFrame:
    """Out-of-fold predictions of each baseline: one column ``pred_<name>`` per baseline."""
    parts = []
    for f in sorted(rows[fold_col].unique()):
        train, test = rows.filter(pl.col(fold_col) != f), rows.filter(pl.col(fold_col) == f)
        preds = {f"pred_{name}": BASELINES[name](train, test) for name in names}
        parts.append(test.with_columns(**{k: pl.Series(v) for k, v in preds.items()}))
    return pl.concat(parts)


def _mean_sd(values: list[float]) -> tuple[float, float]:
    v = np.array([x for x in values if np.isfinite(x)])
    return (float(v.mean()), float(v.std(ddof=1))) if len(v) > 1 else (float("nan"),) * 2


def evaluate(oof: pl.DataFrame, fold_col: str, names: list[str]) -> list[dict]:
    """Metrics per window (primary Sep–Dec, all weeks) and baseline.

    Deviance is pooled over the out-of-fold predictions. AUC and Boyce are computed within each
    fold and summarised by mean and s.d.: pooled across folds they would rank one fold's model
    against another's (a constant then scores far from 0.5).
    """
    windows = {
        "sep_dec": pl.col("week_start").dt.month().is_in(PRIMARY_MONTHS),
        "all_weeks": pl.lit(True),
    }
    rows = []
    for window, cond in windows.items():
        sub = oof.filter(cond)
        y, n = sub["n_pres_obsdays"].to_numpy(), sub["n_bg_obsdays"].to_numpy()
        for name in names:
            per_fold = []
            for f in sorted(sub[fold_col].unique()):
                g = sub.filter(pl.col(fold_col) == f)
                m = metrics.summary(
                    g["n_pres_obsdays"].to_numpy(),
                    g["n_bg_obsdays"].to_numpy(),
                    g[f"pred_{name}"].to_numpy(),
                )
                per_fold.append({"fold": int(f), **m})
            auc_mean, auc_sd = _mean_sd([m["auc"] for m in per_fold])
            boyce_mean, boyce_sd = _mean_sd([m["boyce"] for m in per_fold])
            rows.append(
                {
                    "window": window,
                    "baseline": name,
                    "deviance": metrics.binomial_deviance(y, n, sub[f"pred_{name}"].to_numpy()),
                    "auc_mean": auc_mean,
                    "auc_sd": auc_sd,
                    "boyce_mean": boyce_mean,
                    "boyce_sd": boyce_sd,
                    "presence_cell_weeks": int((y > 0).sum()),
                    "folds": per_fold,
                }
            )
    return rows


def training_rows() -> pl.DataFrame:
    """Training cell-weeks with effort, joined to their folds. Test seasons never load here."""
    out_dir = paths.processed()
    folds = pl.read_parquet(out_dir / "h3r7_folds.parquet")
    rows = (
        splits.effort_rows(pl.scan_parquet(out_dir / "h3r7_week.parquet"))
        .filter(pl.col("split") == "train")
        .select(COLUMNS)
        .collect()
    )
    return rows.join(folds.select("cell", "spatial_fold", "env_fold"), on="cell")


def _report(results: dict) -> str:
    lines = [
        "# Baselines (training seasons, cross-validated)",
        "",
        f"Generated {results['created']} by `rovellons evaluate baselines` (ADR-0015). "
        f"Training seasons ≤ {splits.LAST_TRAIN_SEASON}; test seasons not loaded.",
        "",
    ]
    for scheme, res in results["schemes"].items():
        lines += [f"## {scheme.capitalize()} CV", ""]
        lines += [
            "Deviance pooled over out-of-fold predictions; AUC and Boyce as mean ± s.d. over "
            "folds.",
            "",
            "| Window | Baseline | Deviance / obs-day | AUC | Boyce | Presence cell-weeks |",
            "|---|---|---|---|---|---|",
        ]
        for r in res["metrics"]:
            lines.append(
                f"| {r['window']} | {r['baseline']} | {r['deviance']:.4f} "
                f"| {r['auc_mean']:.3f} ± {r['auc_sd']:.3f} "
                f"| {r['boyce_mean']:.2f} ± {r['boyce_sd']:.2f} | {r['presence_cell_weeks']} |"
            )
        rules = ", ".join(
            f"f{f}: ≥{r['threshold_mm']} mm/{r['window']} d" for f, r in res["rain_rules"].items()
        )
        lines += ["", f"Rain rule per held-out fold: {rules}.", ""]
    return "\n".join(lines) + "\n"


def run() -> dict:
    rows = training_rows()
    results = {"created": datetime.now(UTC).isoformat(timespec="seconds"), "schemes": {}}
    for scheme, (fold_col, names) in SCHEMES.items():
        oof = out_of_fold(rows, fold_col, names)
        rules = {
            int(f): fit_rain_rule(rows.filter(pl.col(fold_col) != f))
            for f in sorted(rows[fold_col].unique())
        }
        results["schemes"][scheme] = {
            "metrics": evaluate(oof, fold_col, names),
            "rain_rules": rules,
            "calibration_sep_dec": {
                name: metrics.calibration(
                    *(
                        oof.filter(pl.col("week_start").dt.month().is_in(PRIMARY_MONTHS))[
                            c
                        ].to_numpy()
                        for c in ("n_pres_obsdays", "n_bg_obsdays", f"pred_{name}")
                    )
                ).to_dicts()
                for name in names
            },
        }
    out_dir = paths.processed()
    (out_dir / "baselines.json").write_text(json.dumps(results, indent=2))
    (out_dir / "baselines.md").write_text(_report(results))
    return {
        scheme: [
            {k: v for k, v in r.items() if k != "folds"}
            for r in res["metrics"]
            if r["window"] == "sep_dec"
        ]
        for scheme, res in results["schemes"].items()
    }
