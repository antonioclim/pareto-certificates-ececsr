# SPDX-License-Identifier: LicenseRef-Proprietary-Research-Reproducibility-1.0
# Copyright (c) 2026 Antonio Clim. All rights reserved.
# See LICENSE.txt for permitted scholarly reproducibility use.

"""Linear-certificate search by delayed constraint generation.

The search routine has two deliberately separate notions: weak certification and
strict-margin certification. A zero master margin is admissible for weak
certification. It is not a refusal. This distinction is essential for candidates
that are weakly Pareto optimal but have a zero supporting gap.
"""
from __future__ import annotations

from typing import Callable

import numpy as np
from scipy.optimize import linprog


def _solve_master(cuts: list[np.ndarray], p: int, tol: float):
    """Maximise the minimum margin over a finite cut pool."""
    if not cuts:
        return np.full(p, 1.0 / p), float("inf"), True, "empty_pool"
    A = np.asarray(cuts, dtype=float)
    # max t s.t. lambda @ c >= t for every pooled cut, lambda in simplex.
    res = linprog(
        np.r_[np.zeros(p), -1.0],
        A_ub=np.hstack([-A, np.ones((len(cuts), 1))]),
        b_ub=np.zeros(len(cuts)),
        A_eq=[list(np.ones(p)) + [0.0]],
        b_eq=[1.0],
        bounds=[(0.0, 1.0)] * p + [(None, None)],
        method="highs",
    )
    if not res.success:
        return np.full(p, 1.0 / p), float("nan"), False, res.message
    lam = np.asarray(res.x[:p], dtype=float)
    t_star = float(res.x[p])
    # Clean numerical dust without changing the mathematical boundary case.
    lam[np.abs(lam) < tol] = 0.0
    if lam.sum() > 0:
        lam = lam / lam.sum()
    return lam, t_star, True, "optimal"


def certificate_search(
    F_of: Callable,
    separate: Callable,
    f0: np.ndarray,
    p: int = 2,
    max_iter: int = 1000,
    tol: float = 1e-9,
    mode: str = "weak",
    gap_oracle: Callable | None = None,
) -> dict:
    """Search for a linear certificate for f0 over an implicit domain V.

    Parameters
    ----------
    F_of:
        Objective oracle F_of(x) -> objective vector.
    separate:
        Exact separation oracle: for a given lambda, returns a global minimiser
        of lambda @ F(x) over V.
    f0:
        Objective vector of the candidate.
    mode:
        'weak' accepts zero-margin certificates. 'strict' requires a positive
        strict gap, supplied by `gap_oracle` or inferred from the separator only
        when the separator can exclude the candidate.
    gap_oracle:
        Optional callable gap_oracle(lambda) returning min_{x != x0}
        lambda @ (F(x)-f0). This is separate from the separator value, which may
        be zero simply because the separator returns the candidate.

    Returns
    -------
    dict
        Contains certified, reason, iters, lambda, separator_value,
        strict_gap, stability_radius, master_margin and witness.
    """
    if mode not in {"weak", "strict"}:
        raise ValueError("mode must be 'weak' or 'strict'")
    f0 = np.asarray(f0, dtype=float)
    lam = np.full(p, 1.0 / p)
    cuts: list[np.ndarray] = []
    seen: set[tuple[float, ...]] = set()
    last_master_margin = None

    for it in range(1, max_iter + 1):
        xs = separate(lam)
        cut = np.asarray(F_of(xs), dtype=float) - f0
        sep_value = float(lam @ cut)
        if sep_value >= -tol:
            strict_gap = None
            stability_radius = None
            if gap_oracle is not None:
                strict_gap = float(gap_oracle(lam))
                stability_radius = strict_gap / 2.0 if strict_gap > tol else 0.0
            if mode == "strict" and (strict_gap is None or strict_gap <= tol):
                return dict(
                    certified=False,
                    reason="no_strict_gap_certificate",
                    iters=it,
                    lam=lam.tolist(),
                    separator_value=sep_value,
                    strict_gap=strict_gap,
                    stability_radius=stability_radius,
                    master_margin=last_master_margin,
                    witness=[c.tolist() for c in cuts],
                )
            claim = "pareto_efficient" if float(np.min(lam)) > tol else "weak_pareto"
            return dict(
                certified=True,
                reason="verified_by_separation",
                claim=claim,
                iters=it,
                lam=lam.tolist(),
                separator_value=sep_value,
                strict_gap=strict_gap,
                stability_radius=stability_radius,
                master_margin=last_master_margin,
                witness=None,
            )

        key = tuple(np.round(cut, 12))
        if key not in seen:
            cuts.append(cut)
            seen.add(key)

        lam_new, t_star, ok, msg = _solve_master(cuts, p, tol)
        last_master_margin = t_star if ok else None
        if not ok:
            return dict(
                certified=False,
                reason="master_infeasible",
                iters=it,
                lam=lam.tolist(),
                separator_value=sep_value,
                strict_gap=None,
                stability_radius=None,
                master_margin=None,
                witness=[c.tolist() for c in cuts],
                solver_message=msg,
            )
        if t_star < -tol:
            return dict(
                certified=False,
                reason="finite_witness_refusal",
                iters=it,
                lam=lam_new.tolist(),
                separator_value=sep_value,
                strict_gap=None,
                stability_radius=None,
                master_margin=t_star,
                witness=[c.tolist() for c in cuts],
            )
        # Boundary t*=0 is not a refusal for weak certification; it may be the
        # only possible support. Continue with the boundary maximiser.
        lam = lam_new

    return dict(
        certified=False,
        reason="iteration_limit",
        iters=max_iter,
        lam=lam.tolist(),
        separator_value=None,
        strict_gap=None,
        stability_radius=None,
        master_margin=last_master_margin,
        witness=[c.tolist() for c in cuts],
    )
