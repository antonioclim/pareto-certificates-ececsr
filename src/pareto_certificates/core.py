# SPDX-License-Identifier: LicenseRef-Proprietary-Research-Reproducibility-1.0
# Copyright (c) 2026 Antonio Clim. All rights reserved.
# See LICENSE.txt for permitted scholarly reproducibility use.

"""Core certificate verification utilities.

This module implements the certifying objects used in the revised manuscript:
linear certificates over an explicit verification domain, strict-gap stability,
augmented Chebyshev certificates for finite objective images and elementary
Pareto-status diagnostics. The code verifies certificates; it is not a frontier
algorithm and it is not a multi-objective optimiser.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Sequence

import numpy as np

Array = np.ndarray


@dataclass(frozen=True)
class CertificateResult:
    """Result returned by a checker.

    `gap` is the strict certificate gap gamma when the candidate row can be
    excluded from the verification domain. A zero gap is still a valid weak
    certificate, but gives no stability radius.
    """
    verdict: str
    value_at_candidate: float | None = None
    gap: float | None = None
    stability_radius: float | None = None
    message: str = ""
    data: dict = field(default_factory=dict)


def dominates(fx: Array, fy: Array, weak: bool = False, tol: float = 1e-10) -> bool:
    """Pareto dominance of objective vector `fx` over `fy` under minimisation.

    If `weak=True`, the test is strict improvement in every component, i.e.
    violation of weak Pareto optimality. Otherwise it is ordinary dominance:
    no component worse and at least one component strictly better.
    """
    fx = np.asarray(fx, dtype=float)
    fy = np.asarray(fy, dtype=float)
    if weak:
        return bool(np.all(fx < fy - tol))
    return bool(np.all(fx <= fy + tol) and np.any(fx < fy - tol))


def pareto_status(values: Array, f0: Array, tol: float = 1e-10):
    """Return weak-Pareto and efficiency status of `f0` against rows of `values`."""
    values = np.asarray(values, dtype=float)
    f0 = np.asarray(f0, dtype=float)
    weak_viol = [i for i, fx in enumerate(values) if dominates(fx, f0, weak=True, tol=tol)]
    eff_viol = [i for i, fx in enumerate(values) if dominates(fx, f0, weak=False, tol=tol)]
    return len(weak_viol) == 0, len(eff_viol) == 0, weak_viol, eff_viol


def active_constraints(g0: Array, tol: float = 1e-10) -> list[int]:
    """Indices of constraints active at the candidate, |g_j(x0)| <= tol."""
    return [j for j, v in enumerate(np.asarray(g0, dtype=float)) if abs(v) <= tol]


def check_linear_certificate(
    F_vals: Array,
    G_vals: Array | None,
    idx0: int,
    lam: Sequence[float],
    mu: Sequence[float] | None = None,
    active: Sequence[int] | None = None,
    tol: float = 1e-10,
) -> CertificateResult:
    """Verify a linear certificate over an extensional verification domain.

    Parameters
    ----------
    F_vals:
        Objective values on the verification domain V, one row per alternative.
    G_vals:
        Constraint values on V or None for the unconstrained-over-V form.
    idx0:
        Row index of the candidate. The candidate is excluded when computing
        the strict certificate gap gamma.
    lam:
        Non-negative objective weights summing to one.
    mu:
        Multipliers for the supplied/derived active set.
    active:
        Active-set indices. If omitted and G_vals is supplied, the active set is
        computed from G_vals[idx0].

    Returns
    -------
    CertificateResult
        `certifiedWeakPareto` for a verified certificate with at least one zero
        weight, `certifiedParetoEfficient` when all weights are strictly positive
        above tolerance. A negative gap returns `notCertifiedByThisCertificate`.
    """
    F_vals = np.asarray(F_vals, dtype=float)
    if F_vals.ndim != 2:
        return CertificateResult("invalidInput", message="F_vals must be a two-dimensional array")
    if idx0 < 0 or idx0 >= len(F_vals):
        return CertificateResult("invalidInput", message="idx0 outside verification domain")

    lam = np.asarray(lam, dtype=float)
    if lam.ndim != 1 or len(lam) != F_vals.shape[1]:
        return CertificateResult("invalidInput", message="lambda length must match objective dimension")
    if np.any(lam < -tol) or abs(lam.sum() - 1.0) > 1e-8:
        return CertificateResult("invalidInput", message="lambda must be non-negative and sum to one")

    L = F_vals @ lam
    active_list: list[int] = []
    if G_vals is not None:
        G_vals = np.asarray(G_vals, dtype=float)
        if G_vals.ndim != 2 or G_vals.shape[0] != F_vals.shape[0]:
            return CertificateResult("invalidInput", message="G_vals must match the verification domain")
        active_list = active_constraints(G_vals[idx0], tol=tol) if active is None else list(active)
        mu_arr = np.zeros(len(active_list), dtype=float) if mu is None else np.asarray(mu, dtype=float)
        if len(mu_arr) != len(active_list):
            return CertificateResult("invalidInput", message="mu length must match active set")
        if np.any(mu_arr < -tol):
            return CertificateResult("invalidInput", message="mu must be non-negative")
        if active_list:
            L = L + G_vals[:, active_list] @ mu_arr

    L0 = float(L[idx0])
    others = np.delete(np.arange(len(L)), idx0)
    if len(others) == 0:
        return CertificateResult("certifiedParetoEfficient", L0, None, None, "singleton domain")

    gap = float(np.min(L[others] - L0))
    if gap >= -tol:
        strict_weights = bool(np.all(lam > tol))
        verdict = "certifiedParetoEfficient" if strict_weights else "certifiedWeakPareto"
        radius = gap / 2.0 if gap > tol else 0.0
        return CertificateResult(
            verdict,
            value_at_candidate=L0,
            gap=gap,
            stability_radius=radius,
            message="linear certificate verified",
            data={"active": active_list, "min_weight": float(lam.min())},
        )

    return CertificateResult(
        "notCertifiedByThisCertificate",
        value_at_candidate=L0,
        gap=gap,
        stability_radius=None,
        message="some alternative has lower scalarised value",
        data={"active": active_list, "min_weight": float(lam.min())},
    )


def nondominated_indices(Y: Array, tol: float = 1e-10) -> list[int]:
    """Indices of nondominated rows of a finite objective image under minimisation."""
    Y = np.asarray(Y, dtype=float)
    keep: list[int] = []
    for i, y in enumerate(Y):
        dominated = any(dominates(z, y, weak=False, tol=tol) for j, z in enumerate(Y) if j != i)
        if not dominated:
            keep.append(i)
    return keep


def chebyshev_certificate(Y: Array, idx0: int, eta: float = 1.0, tol: float = 1e-12):
    """Construct the finite-image augmented Chebyshev certificate of Theorem 2.

    The construction is intended for a nondominated row of the full finite image
    Y. It returns a strict utopian reference point `r`, strictly positive weights
    `w`, an augmentation parameter `rho`, the Chebyshev base gap `delta`, the
    conservative sum-difference bound `Delta0` and the formal upper bound on
    rho. The condition used in the manuscript is rho < delta / Delta0, with the
    usual convention that if Delta0 = 0 any positive rho below a fixed numerical
    ceiling is admissible.
    """
    Y = np.asarray(Y, dtype=float)
    if Y.ndim != 2:
        raise ValueError("Y must be a two-dimensional finite image")
    if idx0 < 0 or idx0 >= len(Y):
        raise IndexError("idx0 outside finite image")
    y0 = Y[idx0]

    # Strict utopian point.
    r = Y.min(axis=0) - float(eta)
    if not np.all(y0 > r + tol):
        raise ValueError("reference construction failed: candidate not above utopian point")

    inv_gap = 1.0 / (y0 - r)
    w = inv_gap / inv_gap.sum()

    base = np.max(w * (Y - r), axis=1)
    base0 = float(base[idx0])
    gaps = np.delete(base, idx0) - base0
    delta = float(np.min(gaps)) if len(gaps) else np.inf
    if not np.isfinite(delta) or delta <= tol:
        # The candidate is not nondominated or the image is degenerate at tolerance.
        rho = 0.0
        Delta0 = float("nan")
        rho_bound = 0.0
        return r, w, rho, delta, Delta0, rho_bound

    sums = (Y - r).sum(axis=1)
    sum0 = float(sums[idx0])
    Delta0 = float(np.max(np.abs(sums - sum0)))
    if Delta0 <= tol:
        rho_bound = float("inf")
        rho = 1.0
    else:
        rho_bound = delta / Delta0
        rho = 0.5 * rho_bound
    return r, w, rho, delta, Delta0, rho_bound


def chebyshev_value(Y: Array, r: Array, w: Array, rho: float) -> Array:
    """Augmented Chebyshev values on rows of Y."""
    Y = np.asarray(Y, dtype=float)
    r = np.asarray(r, dtype=float)
    w = np.asarray(w, dtype=float)
    return np.max(w * (Y - r), axis=1) + rho * (Y - r).sum(axis=1)


def check_chebyshev_certificate(
    Y: Array,
    idx0: int,
    r: Array,
    w: Array,
    rho: float,
    tol: float = 1e-12,
) -> CertificateResult:
    """Verify an augmented Chebyshev certificate on the full finite image Y."""
    Y = np.asarray(Y, dtype=float)
    r = np.asarray(r, dtype=float)
    w = np.asarray(w, dtype=float)
    if Y.ndim != 2:
        return CertificateResult("invalidInput", message="Y must be two-dimensional")
    if idx0 < 0 or idx0 >= len(Y):
        return CertificateResult("invalidInput", message="idx0 outside image")
    if not (np.all(w > 0) and rho > 0 and np.all(r < Y.min(axis=0))):
        return CertificateResult("invalidInput", message="require strict utopian r, w > 0, rho > 0")

    T = chebyshev_value(Y, r, w, rho)
    T0 = float(T[idx0])
    others = np.delete(np.arange(len(T)), idx0)
    gap = float(np.min(T[others] - T0)) if len(others) else None
    if gap is None or gap >= -tol:
        return CertificateResult(
            "certifiedParetoEfficient",
            value_at_candidate=T0,
            gap=gap,
            stability_radius=None,
            message="augmented Chebyshev certificate verified",
        )
    return CertificateResult(
        "notCertifiedByThisCertificate",
        value_at_candidate=T0,
        gap=gap,
        stability_radius=None,
        message="some image point has lower augmented Chebyshev value",
    )
