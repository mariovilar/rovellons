"""Final evaluation on the frozen test seasons (``docs/modeling/final-evaluation.md``).

It runs once. ``run`` refuses to start without ``confirm=True`` (CLI: ``--final-evaluation``) and
once ``final.json`` exists. Test-season rows are loaded only here, through ``test_rows``.

1. Scores: the baselines, M1 and M2, each fitted once on all training cell-weeks, on the same
   test rows. Uncertainty: a bootstrap over weeks of the relative deviance difference.
2. The confirmatory runs pre-registered in ``docs/modeling/hypothesis-tests.md``: H5 (refitted on
   the test rows), H14 and the H11 binary episode (offset: the frozen M1).
"""

import json
from datetime import UTC, datetime

import numpy as np
import polars as pl

from rovellons import baselines, h5, m2, metrics, models, paths, rain_arms, splits

FINAL = "final.json"
N_BOOT, SEED = 2000, 0
MARGIN = 0.005  # (a): M2 against M1
JUDGED = ("climatology", "rain_rule", "heuristic")  # ADR-0008's mandatory baselines
MONTHS = baselines.PRIMARY_MONTHS
COLUMNS = list(dict.fromkeys([*models.COLUMNS, *h5.COLUMNS]))
BETA_MARGIN = 0.223  # logit, odds ratio 1.25 (H14, H11 binary)
H14_MONTHS, H14_MM, H14_PROFILE = (10, 11, 12), 70, tuple(range(40, 130, 10))
H11_MONTHS = MONTHS
MIN_SIDE, MIN_PRESENCES, MIN_EPISODES = 0.10, 20, 20


class NotAuthorised(RuntimeError):
    pass


def guard(confirm: bool) -> None:
    if not confirm:
        raise NotAuthorised("the final evaluation runs only with --final-evaluation")
    if (paths.processed() / FINAL).exists():
        raise NotAuthorised(f"{FINAL} exists: the final evaluation has already run")


def test_rows(confirm: bool) -> pl.DataFrame:
    """Test-season cell-weeks with effort, joined to their folds."""
    guard(confirm)
    return baselines.split_rows(COLUMNS, "test")


def complete(rows: pl.DataFrame) -> tuple[pl.DataFrame, dict]:
    """``rows`` without those missing an input of any model, and what was dropped."""
    nulls = baselines.missing(rows, [*COLUMNS, "clim_tmax"])
    keep = pl.all_horizontal(pl.col(c).is_not_null() for c in nulls) if nulls else pl.lit(True)
    out = rows.filter(keep)
    return out, {"null_counts": nulls, "rows_dropped": rows.height - out.height}


# ------------------------------------------------------------------ statistics


def week_bootstrap(
    weeks: np.ndarray, terms: dict[str, np.ndarray], n: np.ndarray, n_boot: int, seed: int
) -> dict[str, np.ndarray]:
    """Pooled deviance per observer-day of each model in ``n_boot`` resamples of whole weeks.

    ``terms``: per-row deviance of each model; ``n``: per-row observer-days.
    """
    _, inv = np.unique(weeks, return_inverse=True)
    n_weeks = inv.max() + 1
    rng = np.random.default_rng(seed)
    counts = np.stack(
        [np.bincount(rng.integers(0, n_weeks, n_weeks), minlength=n_weeks) for _ in range(n_boot)]
    )
    obs = counts @ np.bincount(inv, weights=n, minlength=n_weeks)
    return {
        m: counts @ np.bincount(inv, weights=t, minlength=n_weeks) / obs for m, t in terms.items()
    }


def relative(a: np.ndarray, b: np.ndarray) -> np.ndarray:
    return (a - b) / b


def m2_decision(r_hat: float, lo: float, hi: float) -> str:
    """(a): M2 against M1, margin 0.5%."""
    if hi < 0 and r_hat <= -MARGIN:
        return "M2 better"
    if lo > -MARGIN:
        return "M2 not better"
    return "inconclusive"


def baseline_decision(lo: float, hi: float) -> str:
    """(b): a model against one baseline."""
    if hi < 0:
        return "beats"
    if lo > 0:
        return "worse"
    return "tie"


def fit_offset(
    x: np.ndarray, k: np.ndarray, n: np.ndarray, offset: np.ndarray, iters: int = 100
) -> tuple[float, float, bool]:
    """Binomial ML of β in logit p = offset + β·x (``k`` of ``n``): β, Wald s.e., converged."""
    keep = n > 0
    x, k, n, offset = x[keep], k[keep].astype(float), n[keep].astype(float), offset[keep]
    beta = 0.0
    for _ in range(iters):
        p = 1 / (1 + np.exp(-np.clip(offset + beta * x, -30, 30)))
        info = float((n * p * (1 - p) * x**2).sum())
        if info <= 0:
            return beta, float("nan"), False
        step = float((x * (k - n * p)).sum()) / info
        beta += step
        if abs(step) < 1e-10:
            p = 1 / (1 + np.exp(-np.clip(offset + beta * x, -30, 30)))
            return beta, float(1 / np.sqrt((n * p * (1 - p) * x**2).sum())), True
    return beta, float("nan"), False


def wald(beta: float, se: float) -> list[float]:
    return [beta - 1.959964 * se, beta + 1.959964 * se]


def h14_decision(beta: float, lo: float, hi: float) -> str:
    if lo > 0 and beta >= BETA_MARGIN:
        return "supported"
    if hi < BETA_MARGIN:
        return "not-supported"
    return "inconclusive"


def h11_episode_decision(beta: float, lo: float, hi: float) -> str:
    if hi < 0 and beta <= -BETA_MARGIN:
        return "supported"
    if lo > -BETA_MARGIN:
        return "not-supported"
    return "inconclusive"


def contiguous(breakpoints: list[int], step: int = 10) -> bool:
    return all(b - a == step for a, b in zip(breakpoints, breakpoints[1:], strict=False))


def _logit(p: np.ndarray) -> np.ndarray:
    p = np.clip(p, metrics.EPS, 1 - metrics.EPS)
    return np.log(p / (1 - p))


def _counts(df: pl.DataFrame) -> tuple[np.ndarray, np.ndarray]:
    return df["n_pres_obsdays"].to_numpy(), df["n_bg_obsdays"].to_numpy()


# ------------------------------------------------------------------ the two parts


def predictions(train: pl.DataFrame, test: pl.DataFrame) -> pl.DataFrame:
    """``test`` with ``pred_<model>`` (and ``rank_heuristic``) for every model."""
    cols = {}
    for name, f in baselines.BASELINES.items():
        out = f(train, test)
        if isinstance(out, tuple):
            cols[f"pred_{name}"], cols[f"rank_{name}"] = out
        else:
            cols[f"pred_{name}"] = out
    cols["pred_m1"] = models.gam_predictor(models.tuned_lams())(train, test)
    smooth, lam = m2.spec()
    cols["pred_m2"] = models.gam_predictor(lam, smooth)(
        m2.with_xema_rain(train), m2.with_xema_rain(test)
    )
    return test.with_columns(**{k: pl.Series(v) for k, v in cols.items()})


MODELS = [*baselines.BASELINES, "m1", "m2"]


def _metrics(df: pl.DataFrame) -> dict:
    y, n = _counts(df)
    out = {}
    for m in MODELS:
        p = df[f"pred_{m}"].to_numpy()
        rank = df[f"rank_{m}"].to_numpy() if f"rank_{m}" in df.columns else p
        r = metrics.summary(y, n, rank)
        beta, ok = h5.fit_binomial(np.c_[np.ones(len(p)), _logit(p)], y, n)
        out[m] = {
            "deviance": metrics.binomial_deviance(y, n, p),
            "auc": r["auc"],
            "boyce": r["boyce"],
            "calibration_intercept_slope": beta.tolist() if ok else None,
            "calibration": metrics.calibration(y, n, p).to_dicts(),
        }
    return out


def training_spatial_cv() -> dict[str, float]:
    """Each model's pooled Sep–Dec deviance under spatial CV on the training seasons."""
    out_dir = paths.processed()
    m1 = json.loads((out_dir / "m1.json").read_text())["schemes"]["spatial"]["metrics"]
    dev = {r["baseline"]: r["deviance"] for r in m1 if r["window"] == "sep_dec"}
    r2 = json.loads((out_dir / "m2.json").read_text())
    return {
        **{b: dev[b] for b in baselines.BASELINES},
        "m1": dev["gam"],
        "m2": r2["pooled_deviance_sep_dec"]["spatial"][r2["chosen"]],
    }


def scores(df: pl.DataFrame) -> dict:
    window = df.filter(pl.col("week_start").dt.month().is_in(MONTHS))
    y, n = _counts(window)
    terms = {m: metrics.deviance_terms(y, n, window[f"pred_{m}"]) for m in MODELS}
    boot = week_bootstrap(window["week_start"].to_numpy(), terms, n, N_BOOT, SEED)
    point = {m: float(t.sum() / n.sum()) for m, t in terms.items()}

    def compare(a: str, b: str) -> dict:
        lo, hi = (float(q) for q in np.quantile(relative(boot[a], boot[b]), [0.025, 0.975]))
        return {"r": relative(point[a], point[b]), "interval_95": [lo, hi]}

    a = compare("m2", "m1")
    a["decision"] = m2_decision(a["r"], *a["interval_95"])
    b = {}
    for model in ("m1", "m2"):
        pairs = {base: compare(model, base) for base in baselines.BASELINES}
        for base in JUDGED:
            pairs[base]["decision"] = baseline_decision(*pairs[base]["interval_95"])
        b[model] = {
            "pairs": pairs,
            "beats_all_baselines": all(pairs[x]["decision"] == "beats" for x in JUDGED),
        }
    by_season = {}
    for (s,), g in window.with_columns(splits.season()).group_by("season"):
        gy, gn = _counts(g)
        by_season[int(s)] = {
            "cell_weeks": g.height,
            "presence_cell_weeks": int((gy > 0).sum()),
            "deviance": {m: metrics.binomial_deviance(gy, gn, g[f"pred_{m}"]) for m in MODELS},
        }
    return {
        "sep_dec": {
            "cell_weeks": window.height,
            "presence_cell_weeks": int((y > 0).sum()),
            "metrics": _metrics(window),
            "a_m2_vs_m1": a,
            "b_vs_baselines": b,
            "by_season": by_season,
            "optimism": {
                m: {"test": point[m], "training_spatial_cv": cv}
                for m, cv in training_spatial_cv().items()
            },
        },
        "all_weeks": {
            "cell_weeks": df.height,
            "presence_cell_weeks": int((df["n_pres_obsdays"] > 0).sum()),
            "metrics": _metrics(df),
        },
    }


def h14(df: pl.DataFrame) -> dict:
    rows = df.filter(pl.col("week_start").dt.month().is_in(H14_MONTHS))
    k, n = _counts(rows)
    off = _logit(rows["pred_m1"].to_numpy())
    p_sep = rows["p_sep"].to_numpy()
    above = float((p_sep >= H14_MM).mean())
    pres = int((k > 0).sum())
    out = {"rows": rows.height, "presence_cell_weeks": pres, "share_at_or_above_70mm": above}
    if not (MIN_SIDE <= above <= 1 - MIN_SIDE) or pres < MIN_PRESENCES:
        return out | {"decision": "inconclusive (not testable)"}
    beta, se, ok = fit_offset((p_sep >= H14_MM).astype(float), k, n, off)
    lo, hi = wald(beta, se)
    profile = []
    for b in H14_PROFILE:
        x = (p_sep >= b).astype(float)
        if MIN_SIDE <= x.mean() <= 1 - MIN_SIDE:
            bb, sb, okb = fit_offset(x, k, n, off)
            p = 1 / (1 + np.exp(-(off + bb * x)))
            dev = float(metrics.deviance_terms(k, n, p).sum())
            profile.append({"b_mm": b, "beta": bb, "se": sb, "converged": okb, "deviance": dev})
    best = min(profile, key=lambda r: r["deviance"]) if profile else None
    near = [r["b_mm"] for r in profile if best and r["deviance"] <= best["deviance"] + 3.84]
    return out | {
        "beta": beta,
        "wald_95": [lo, hi],
        "converged": ok,
        "decision": h14_decision(beta, lo, hi) if ok else "inconclusive (not converged)",
        "profile": profile,
        "b_hat_mm": best["b_mm"] if best else None,
        "within_3_84": near,
        "within_3_84_contiguous_and_at_most_40mm": bool(
            near and contiguous(near) and near[-1] - near[0] <= 40
        ),
    }


def h11_episode(df: pl.DataFrame) -> dict:
    cp = pl.read_parquet(paths.processed() / "h3r7_cell_point.parquet").select("cell", "point_id")
    dry = pl.read_parquet(paths.processed() / "era5_dryness_week.parquet")
    rows = (
        df.filter(pl.col("week_start").dt.month().is_in(H11_MONTHS))
        .join(cp, on="cell")
        .join(dry.select("point_id", "week_start", "ep90_7d"), on=["point_id", "week_start"])
    )
    k, n = _counts(rows)
    x = rows["ep90_7d"].cast(pl.Float64).to_numpy()
    episodes, pres = int(x.sum()), int((k > 0).sum())
    out = {"rows": rows.height, "episode_rows": episodes, "presence_cell_weeks": pres}
    if episodes < MIN_EPISODES or pres < MIN_PRESENCES:
        return out | {"decision": "inconclusive (not testable)"}
    beta, se, ok = fit_offset(x, k, n, _logit(rows["pred_m1"].to_numpy()))
    lo, hi = wald(beta, se)
    return out | {
        "beta": beta,
        "wald_95": [lo, hi],
        "converged": ok,
        "decision": h11_episode_decision(beta, lo, hi) if ok else "inconclusive (not converged)",
    }


def _versions() -> dict:
    out_dir = paths.processed()
    table = json.loads((out_dir / "h3r7_week.manifest.json").read_text())
    xema = json.loads((paths.raw("xema") / "manifest.json").read_text())
    rain = out_dir / rain_arms.XEMA_FILE
    return {
        "gbif": {q: v["doi"] for q, v in table["gbif"].items()},
        "weather": table["weather"],
        "table_created": table["created"],
        "xema_retrieved": xema["retrieved"],
        "rain_xema_modified": datetime.fromtimestamp(rain.stat().st_mtime, UTC).isoformat(),
        "m1_created": json.loads((out_dir / "m1.json").read_text())["created"],
        "m2_created": json.loads((out_dir / "m2.json").read_text())["created"],
    }


def run(confirm: bool = False) -> dict:
    guard(confirm)
    versions = _versions()
    train = baselines.training_rows(COLUMNS)
    raw = test_rows(confirm)
    test, dropped = complete(raw)
    df = predictions(train, test)
    results = {
        "created": datetime.now(UTC).isoformat(timespec="seconds"),
        "spec": "docs/modeling/final-evaluation.md",
        "versions": versions,
        "test_rows": df.height,
        "dropped_for_missing_inputs": dropped,
        "scores": scores(df),
        "H14": h14(df),
        "H11_binary_episode": h11_episode(df),
        "H5": h5.run(raw.select(h5.COLUMNS), out="final_h5.json"),  # needs no weather
    }
    (paths.processed() / FINAL).write_text(json.dumps(results, indent=2, default=str))
    return results
