# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Antonio Clim

"""Numerical search for candidate weights by delayed constraint generation.

A zero master margin is admissible for non-strict support. A negative margin
requires exact corroboration. A positive result is always a proposal pending
verification on the declared domain.
"""
from __future__ import annotations

from typing import Callable
from fractions import Fraction

from .core import _display, _integer, _radius, _tolerance, _vector
from .support import _rational, support_interval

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
    # This rounding can miss singleton support. Recheck every proposal.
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
    """Search the linear family without multipliers, under oracle assumptions.

    This function always returns certified=False and claim=None. On a
    proposal, conditional_claim states what would follow from independently
    established feasibility, accurate objective values and global separation
    over the declared domain including x0. Checking the arithmetic on one
    returned solution alone cannot establish globality. For a supplied
    complete feasible two-objective image, use certify_explicit_support.

    A finite_witness_refusal rules out support with zero multipliers using
    the recorded differences. Check the rival decisions and their objective
    values before applying this conclusion to a model.

    The gap oracle excludes exactly one decision. Return the gap at the
    supplied weights as a Fraction or integer for exact arithmetic, or
    None when there is no rival. A floating-point estimate can suggest
    a candidate but carries no radius guarantee. For exact inputs, the
    conditional radius uses weights normalised by their exact sum.
    Failure at the first supporting weights
    is local, even when a different weight could establish a positive gap.
    A negative floating-point LP margin alone never proves infeasibility.
    """
    if mode not in {"weak", "strict"}:
        raise ValueError("mode must be 'weak' or 'strict'")
    for n in (p, max_iter):
        if not _integer(n) or n < 1:
            raise ValueError("positive integer dimension and iteration limit required")
    p, max_iter = int(p), int(max_iter)
    tol = _tolerance(tol)
    if tol >= 1. / p:
        raise ValueError("tolerance too large for the simplex")
    f0 = _vector(f0, p, "candidate").copy()
    baseline = tuple(map(Fraction, f0.tolist()))
    lam = np.full(p, 1.0 / p)
    cuts: list[np.ndarray] = []
    exact_cuts = []
    last_margin = None

    def outcome(reason, scope="inconclusive", **details):
        proposed = reason == "candidate_by_separation"
        observed = _display(sep, "separator_value", details)
        if observed is None:
            details["separator_value_exact"] = str(sep)
        out = dict(certified=False, proposed=proposed, claim=None,
                   conditional_claim=None, reason=reason, scope=scope, iters=it,
                   separation_calls=it, cuts_added=len(cuts), lam=lam.tolist(),
                   separator_value=observed, strict_gap=None, stability_radius=None,
                   master_margin=last_margin,
                   witness=None if proposed else [c.tolist() for c in cuts])
        out.update(details)
        return out

    for it in range(1, max_iter + 1):
        xs = separate(lam.copy())
        fx = _vector(F_of(xs), p, "separator objectives")
        delta = tuple(Fraction(v) - b for v, b in zip(fx.tolist(), baseline))
        weights = tuple(map(Fraction, lam.tolist()))

        def dot(row):
            return sum(w * v for w, v in zip(weights, row))

        sep = dot(delta)
        # A known feasible point or a stored rival cannot beat the separator.
        if sep > 0 or any(dot(c) < sep for c in exact_cuts):
            return outcome("inconsistent_separator")
        if sep == 0:
            gap = None
            exact = False
            details = {}
            if gap_oracle is not None:
                raw = gap_oracle(lam.copy())
                if raw is None:
                    if any(delta) or exact_cuts:
                        return outcome("inconsistent_gap_oracle")
                    details["gap_kind"] = "absent"
                else:
                    exact = isinstance(raw, Fraction) or _integer(raw)
                    gap = _rational(raw)
                    # A different image at equal score is already a rival.
                    if (gap < 0 or (gap > 0 and any(delta))
                            or any(dot(c) < gap for c in exact_cuts)):
                        return outcome("inconsistent_gap_oracle")
                    details["gap_kind"] = "exact" if exact else "estimate"
                    details["strict_gap"] = _display(gap, "strict_gap", details)
                    if exact:
                        normalised = gap / sum(weights)
                        details["strict_gap_exact"] = str(gap)
                        details["stability_radius_exact"] = str(normalised / 2)
                        details["stability_radius"] = _radius(normalised, details)
            if mode == "strict" and (gap is None or gap <= tol):
                return outcome("no_strict_gap_certificate", "current_weights_only",
                               **details)
            strong = min(weights) > 0 or (exact and gap > 0)
            return outcome("candidate_by_separation", "conditional_on_global_oracle",
                           conditional_claim="pareto_efficient" if strong else "weak_pareto",
                           **details)

        if delta in exact_cuts:
            return outcome("repeated_violated_cut")
        try:
            with np.errstate(over="raise", invalid="raise"):
                cut = fx - f0
        except FloatingPointError:
            return outcome("cut_out_of_range", separator_value_exact=str(sep),
                           cut_exact=[str(v) for v in delta])
        exact_cuts.append(delta)
        cuts.append(cut)
        try:
            proposal, t, ok, msg = _solve_master(cuts, p, tol)
        except (RuntimeError, ValueError, ArithmeticError) as exc:
            last_margin = None
            return outcome("master_solver_failure", solver_message=str(exc))
        if not ok or not np.isfinite(t):
            last_margin = None
            return outcome("master_solver_failure", solver_message=str(msg))
        last_margin = float(t)
        if t < -tol:
            # At p=2 the witness is an exact empty intersection of intervals
            # from the original objective differences, prior to LP rounding.
            if p == 2 and support_interval([(0, 0), *exact_cuts], 0) is None:
                return outcome("finite_witness_refusal", "linear_family",
                               witness_exact=[[str(x) for x in c] for c in exact_cuts])
            return outcome("unconfirmed_negative_master_margin")
        if (np.shape(proposal) != (p,) or not np.isfinite(proposal).all()
                or np.any(proposal < 0) or abs(sum(proposal) - 1.) > 1e-10):
            return outcome("invalid_master_weights")
        if it == max_iter:
            return outcome("iteration_limit")
        lam = proposal
