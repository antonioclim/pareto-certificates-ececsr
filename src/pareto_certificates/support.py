# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Antonio Clim

"""Exact closed-simplex linear support test for two minimised objectives."""
from fractions import Fraction

import numpy as np

from .core import _check_unmasked, _index, _integer


def _rational(value):
    """Preserve integers and the exact binary value of floating-point inputs."""
    if isinstance(value, (bool, np.bool_)):
        raise ValueError("Boolean coordinates are not admissible")
    if _integer(value):
        return Fraction(int(value))
    if isinstance(value, Fraction):
        # Fraction may keep NumPy integer components. Their arithmetic
        # can overflow before a difference reaches the interval test.
        if not (_integer(value.numerator) and _integer(value.denominator)
                and value.denominator > 0):
            raise ValueError("invalid fraction components")
        return Fraction(int(value.numerator), int(value.denominator))
    if isinstance(value, (float, np.floating)) and np.isfinite(value):
        return Fraction(*value.as_integer_ratio())
    raise ValueError("coordinates must be finite integers, fractions or floating-point numbers")


def _rows(image, idx0):
    _check_unmasked(image, "image")
    # Converting mixed sequences via float first could lose an integer or
    # alter a singleton supporting ratio.
    rows = np.asarray(image, dtype=object)
    if rows.ndim != 2 or rows.shape[1] != 2:
        raise ValueError("expected an n-by-2 image")
    _index(idx0, len(rows))
    return [(_rational(u), _rational(v)) for u, v in rows]


def _bounds(rows, idx0):
    """Retain the row indices needed to recheck an empty intersection."""
    x, y = rows[idx0]
    lower, upper = Fraction(0), Fraction(1)
    left = right = None
    for j, (u, v) in enumerate(rows):
        a, b = u - x, v - y
        # The rival imposes b + (a - b)t >= 0.
        if a == b:
            if b < 0:
                return Fraction(1), Fraction(0), [j]
            continue
        t = -b / (a - b)
        if a > b and t > lower:
            lower, left = t, j
        if a < b and t < upper:
            upper, right = t, j
    witness = [] if lower <= upper else [j for j in (left, right) if j is not None]
    return lower, upper, witness


def support_bounds(image, idx0):
    """Return exact lower and upper bounds on t in weights (t, 1-t).

    An empty intersection has lower > upper. An impossible constant
    inequality returns the empty interval (1, 0). A singleton is feasible.
    A weight vector with a zero component alone establishes weak efficiency.
    """
    return _bounds(_rows(image, idx0), idx0)[:2]


def support_interval(image, idx0):
    """Return the closed feasible interval, or None for no linear support."""
    lower, upper = support_bounds(image, idx0)
    return (lower, upper) if lower <= upper else None


def certify_explicit_support(Y, i0, *, include_dominator=False):
    """Decide support without multipliers over the supplied feasible rows.

    Y must contain the complete feasible image, in minimisation form, with
    the selected row at the zero-based index i0. Completeness, feasibility
    and source accuracy remain the caller's responsibility. The supported
    coordinate types are integers, fractions.Fraction and finite binary
    floats. Invalid input raises ValueError.

    A positive result certifies a global scalar minimum on the supplied
    rows. The midpoint prefers positive weights whenever possible. Strictly
    positive weights or a unique minimiser establish Pareto efficiency.
    With a zero weight and a tie the claim is only weak efficiency.
    gap_exact excludes row i0 alone, retaining duplicate rows. A singleton
    has no rival and returns None for this gap. On refusal, witness_indices
    identify at most two rows whose inequalities contradict the simplex.
    Refusal of this family alone does not establish dominance. With
    include_dominator=True, a separate dominating_rival_index identifies
    the first dominating row, or None if no such row exists.
    """
    rows = _rows(Y, i0)
    i = int(i0)
    lo, hi, witness = _bounds(rows, i)
    out = dict(scope="supplied_feasible_image", rows=len(rows), candidate_index=i,
               bounds_exact=[str(lo), str(hi)], witness_indices=witness)
    if type(include_dominator) is not bool:
        raise ValueError("include_dominator must be Boolean")
    if include_dominator:
        x, y = rows[i]
        rival = next((j for j, (u, v) in enumerate(rows)
                      if u <= x and v <= y and (u < x or v < y)), None)
        if lo <= hi and ((lo == hi and lo in (0, 1)) != (rival is not None)):
            raise ArithmeticError("dominance disagrees with the support endpoints")
        out["dominating_rival_index"] = rival
    if lo > hi:
        return dict(**out, certified=False, reason="finite_witness_refusal",
                    claim=None, interval_exact=None, lam_exact=None, gap_exact=None)

    t = (lo + hi) / 2

    # Independently re-evaluate scalar values on every row at rational
    # weights. No rounding to a floating-point representation is needed.
    def score(row):
        return t * row[0] + (1 - t) * row[1]

    best = min((score(row) for j, row in enumerate(rows) if j != i), default=None)
    gap = None if best is None else best - score(rows[i])
    if gap is not None and gap < 0:
        raise ArithmeticError("support interval and exact scalar comparison disagree")
    strong = 0 < t < 1 or gap is None or gap > 0
    return dict(**out, certified=True, reason="exact_support",
                claim="pareto_efficient" if strong else "weak_pareto",
                interval_exact=[str(lo), str(hi)], lam_exact=[str(t), str(1 - t)],
                gap_exact=None if gap is None else str(gap))
