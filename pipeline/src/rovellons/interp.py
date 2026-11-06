"""Daily precipitation interpolation, Daymet method (ADR-0017, arm B).

Written from [@thornton1997jhydrol] (pp. 219–223) and [@decaceres2023meteolandbook] (§3.2, §3.5).
Where meteoland 2.2.8's code (read 2026-11-06, owner's decision; nothing copied) differs from
its documentation, the difference is an option of ``Params``, and ``Params.meteoland()`` sets
all of them as the package does. Distances and elevations in metres.

- Weights: truncated Gaussian kernel W(r) = exp(−α(r/Rp)²) − exp(−α) for r ≤ Rp, else 0.
- Radius: per target point and day, iterated from ``initial_rp``: Dp = Σ(Wᵢ/Ŵ)/(πRp²) and
  Rp = √(N*/(Dp·π)), with N* = 2N before the last iteration and N at the last.
- Occurrence: POPp = Σ W_o,i·POᵢ / Σ W_o,i; the point is wet when POPp ≥ ``pop_crit`` (Thornton,
  and meteoland's code; the book prints the reverse).
- Amount: per point and day, a regression of (p₁ − p₂)/(p₁ + p₂) on (z₁ − z₂) over station pairs
  weighted W_r,i·W_r,j, where p is smoothed precipitation. Then
  Pp = Σ Wᵢ·POᵢ·Pᵢ·(1 + f)/(1 − f) / Σ Wᵢ·POᵢ with f = β₀ + β₁(zp − zᵢ), |f| ≤ ``f_max``.

Options, documented method (default) → meteoland 2.2.8's code:

- ``amount_weights``: "event", W_o in the amount mean (book §3.5) → "amount", W_r.
- ``smoothing``: "taper", two-sided linearly tapered ``st``-day window with dry days weighted 0
  (Thornton §3.4) → "uniform", ±``st`` days with equal weights on wet days.
- ``regression_pairs``: "wet", pairs of wet stations only → "all", every pair (a dry station
  gives ±1, two dry stations 0).
- ``regression``: "wls", weighted least squares → "meteoland": means from Σ(W·x)/n with n the
  number of all pairs, variance and covariance from weights normalised to sum n.
- ``pairs``: "unique", i > j in station order (both).

meteoland computes planar distances in the coordinates' units but sets the initial radius in
metres, so station data in degrees make every weight almost equal: run it in a projected CRS.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np


@dataclass(frozen=True)
class Params:
    """meteoland 2.2.8 defaults (``defaultInterpolationParams``) [@decaceres2023meteolandbook]."""

    initial_rp: float = 140_000.0
    iterations: int = 3
    alpha_event: float = 5.0
    n_event: float = 5.0
    alpha_amount: float = 5.0
    n_amount: float = 20.0
    st: int = 5
    pop_crit: float = 0.50
    f_max: float = 0.6
    pairs: str = "unique"  # "unique" (i > j in station order) or "ordered" (both orders)
    amount_weights: str = "event"  # "event" (W_o) or "amount" (W_r)
    smoothing: str = "taper"  # "taper" (Thornton) or "uniform" (meteoland)
    regression_pairs: str = "wet"  # "wet" or "all"
    regression: str = "wls"  # "wls" or "meteoland"

    @classmethod
    def meteoland(cls, **kw) -> Params:
        """Every option as meteoland 2.2.8's code does it."""
        return cls(
            amount_weights="amount",
            smoothing="uniform",
            regression_pairs="all",
            regression="meteoland",
            pairs="unique",
            **kw,
        )


def kernel(r: np.ndarray, rp: np.ndarray, alpha: float) -> np.ndarray:
    """Truncated Gaussian weights; ``rp`` broadcasts against ``r``."""
    w = np.exp(-alpha * (r / rp) ** 2) - np.exp(-alpha)
    return np.where(r <= rp, w, 0.0)


def mean_weight(alpha: float) -> float:
    """Ŵ, the mean weight over the untruncated kernel."""
    return (1 - np.exp(-alpha)) / alpha - np.exp(-alpha)


def adaptive_weights(dist: np.ndarray, alpha: float, n: float, p: Params) -> np.ndarray:
    """Weights (points × stations) after the iterative radius adjustment, per point."""
    rp = np.full((dist.shape[0], 1), p.initial_rp)
    w_hat = mean_weight(alpha)
    for it in range(p.iterations):
        w = kernel(dist, rp, alpha)
        density = (w / w_hat).sum(axis=1, keepdims=True) / (np.pi * rp**2)
        n_star = 2 * n if it < p.iterations - 1 else n
        with np.errstate(divide="ignore"):
            rp = np.where(density > 0, np.sqrt(n_star / (density * np.pi)), rp)
    return kernel(dist, rp, alpha)


def smooth(precip: np.ndarray, st: int, mode: str = "taper") -> np.ndarray:
    """Moving average of wet days (days × stations); dry (0) and missing (NaN) days weigh 0.

    "taper": two-sided, linearly tapered window of ``st`` days (Thornton §3.4); "uniform":
    ±``st`` days with equal weights (meteoland). Days with no wet day in reach get 0.
    """
    half = st // 2 if mode == "taper" else st
    if mode == "taper":
        taper = np.array([half + 1 - abs(k) for k in range(-half, half + 1)], dtype=float)
    else:
        taper = np.ones(2 * half + 1)
    wet = np.nan_to_num(precip) > 0
    values = np.where(wet, precip, 0.0)
    num = np.zeros_like(values, dtype=float)
    den = np.zeros_like(values, dtype=float)
    n_days = values.shape[0]
    for k, t in zip(range(-half, half + 1), taper, strict=True):
        lo, hi = max(0, -k), min(n_days, n_days - k)
        num[lo:hi] += t * values[lo + k : hi + k]
        den[lo:hi] += t * wet[lo + k : hi + k]
    with np.errstate(invalid="ignore", divide="ignore"):
        return np.where(den > 0, num / den, 0.0)


def pair_regression(
    w_r: np.ndarray,
    p_smooth: np.ndarray,
    z: np.ndarray,
    params: Params | None = None,
    n_stations: int | None = None,
) -> tuple[np.ndarray, np.ndarray]:
    """β₀, β₁ per point. ``w_r``, ``p_smooth``, ``z``: points × k, each point's stations in
    station order, padded with weight 0. ``n_stations``: stations available that day (meteoland's
    regression divides by their number of pairs). Points with no usable pair get β = 0.
    """
    params = params or Params()
    use = w_r > 0
    if params.regression_pairs == "wet":
        use &= p_smooth > 0
    both = use[:, :, None] & use[:, None, :]
    k = w_r.shape[1]
    if params.pairs == "unique":
        order = np.tril(np.ones((k, k), dtype=bool), -1)
    else:
        order = ~np.eye(k, dtype=bool)
    both &= order[None]
    total = p_smooth[:, :, None] + p_smooth[:, None, :]
    with np.errstate(invalid="ignore", divide="ignore"):
        dy = np.where(total > 0, (p_smooth[:, :, None] - p_smooth[:, None, :]) / total, 0.0)
    dz = z[:, :, None] - z[:, None, :]
    w = np.where(both, w_r[:, :, None] * w_r[:, None, :], 0.0)
    sw = w.sum(axis=(1, 2))
    with np.errstate(invalid="ignore", divide="ignore"):
        if params.regression == "meteoland":
            m = n_stations if n_stations is not None else k
            n = m * (m - 1) / 2 if params.pairs == "unique" else m * (m - 1)
            mx = (w * dz).sum(axis=(1, 2)) / n
            my = (w * dy).sum(axis=(1, 2)) / n
            w_norm = w * (n / sw)[:, None, None]
            var = (w_norm * dz**2).sum(axis=(1, 2)) - n * mx**2
            cov = (w_norm * dz * dy).sum(axis=(1, 2)) - n * mx * my
            b1 = np.where(var != 0, cov / var, 0.0)
        else:
            mx = (w * dz).sum(axis=(1, 2)) / sw
            my = (w * dy).sum(axis=(1, 2)) / sw
            cx, cy = dz - mx[:, None, None], dy - my[:, None, None]
            sxx = (w * cx**2).sum(axis=(1, 2))
            sxy = (w * cx * cy).sum(axis=(1, 2))
            b1 = np.where(sxx > 0, sxy / sxx, 0.0)
    b0 = np.where(sw > 0, my - b1 * mx, 0.0)
    return np.nan_to_num(b0), np.nan_to_num(b1)


def top_k(w: np.ndarray, *arrays: np.ndarray) -> list[np.ndarray]:
    """Each point's stations with non-zero weight, in station order, padded to the largest count
    (weight 0). ``w``: points × stations; ``arrays``: per-station vectors. Returns w and the
    arrays as points × k.
    """
    k = max(int((w > 0).sum(axis=1).max()), 1)
    idx = np.sort(np.argsort(-w, axis=1)[:, :k], axis=1)
    out = [np.take_along_axis(w, idx, axis=1)]
    out += [a[idx] for a in arrays]
    return out


def interpolate_day(
    dist: np.ndarray,
    z_points: np.ndarray,
    z_stations: np.ndarray,
    precip: np.ndarray,
    p_smooth: np.ndarray,
    params: Params | None = None,
) -> np.ndarray:
    """Daily precipitation (mm) at each point from one day's stations (NaN = missing).

    ``dist``: points × stations (m); ``precip`` and ``p_smooth``: stations.
    """
    params = params or Params()
    ok = np.isfinite(precip)
    d, zs, pr, ps = dist[:, ok], z_stations[ok], precip[ok], p_smooth[ok]
    out = np.zeros(dist.shape[0])
    if ok.sum() == 0:
        return np.full(dist.shape[0], np.nan)
    w_o = adaptive_weights(d, params.alpha_event, params.n_event, params)
    po = (pr > 0).astype(float)
    with np.errstate(invalid="ignore", divide="ignore"):
        pop = (w_o * po).sum(axis=1) / w_o.sum(axis=1)
    wet = np.nan_to_num(pop) >= params.pop_crit
    if not wet.any() or po.sum() == 0:
        return out
    w_r = adaptive_weights(d[wet], params.alpha_amount, params.n_amount, params)
    b0, b1 = pair_regression(*top_k(w_r, ps, zs), params, n_stations=int(ok.sum()))
    f = b0[:, None] + b1[:, None] * (z_points[wet][:, None] - zs[None, :])
    f = np.clip(f, -params.f_max, params.f_max)
    w_mean = (w_r if params.amount_weights == "amount" else w_o[wet]) * po[None, :]
    with np.errstate(invalid="ignore", divide="ignore"):
        amount = (w_mean * pr[None, :] * (1 + f) / (1 - f)).sum(axis=1) / w_mean.sum(axis=1)
    out[wet] = np.nan_to_num(amount)
    return out
