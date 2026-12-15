# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Antonio Clim

"""Independent single-cap computation for the finite experiments.

Find the last infeasible price slack. On the fixed list immediately to its
right, minimise the upper envelope of affine cost differences. This module
does not import the all-cap generator or the exchange verifier. It uses the
exact input values specified for each experiment.
"""
from fractions import Fraction as Q


def _feasible(rows, i, cap, e):
    """Intersect the tariff intervals at the stated radius."""
    p, d = rows[i]
    lower, upper = Q(0), None
    for j, (s, t) in enumerate(rows):
        if j == i or s + e > cap:
            continue
        allowance = s + e - max(p - e, 0)
        if t == d:
            if allowance < 0:
                return False
        elif t < d:
            rate = Q(allowance, d - t)
            if upper is None or rate < upper:
                upper = rate
        else:
            lower = max(lower, Q(allowance, d - t))
    return upper is None or lower <= upper


def _minimum_loss(rows, i, cap, slack):
    """Use the affine loss functions remaining just after the selected slack."""
    p, d = rows[i]
    lines = [(d - t, p - s) for j, (s, t) in enumerate(rows)
             if j != i and s + slack < cap]
    lines.append((0, 0))
    envelope = []
    for a, b in sorted(lines, key=lambda x: (x[0], -x[1])):
        if envelope and envelope[-1][0] == a:
            continue
        while envelope:
            slope, offset, left = envelope[-1]
            crossing = Q(offset - b, a - slope)
            if left is None or crossing > left:
                break
            envelope.pop()
        envelope.append((a, b, crossing if envelope else None))
    for slope, _, left in envelope:
        if slope >= 0:
            rate = max(0, left or 0)
            return max(a * rate + b for a, b in lines)
    raise ArithmeticError("the zero line should bound the loss")


def single_cap(rows, i, cap):
    """Return infimum, attainment, rate and a rival tuple by a single-cap sweep."""
    p, d = rows[i]
    if _feasible(rows, i, cap, 0):
        r, attained = Q(0), True
    else:
        slacks = sorted([0] + [cap - s for j, (s, _) in enumerate(rows)
                               if i != j and s <= cap])
        lo, hi = 0, len(slacks)
        while lo + 1 < hi:
            mid = (lo + hi) // 2
            if _feasible(rows, i, cap, slacks[mid]):
                hi = mid
            else:
                lo = mid
        a = slacks[lo]
        half = Q(_minimum_loss(rows, i, cap, a), 2)
        r, attained = max(a, half), half > a

    # Obtain rival indices independently of the upper envelope. An exact tie
    # on the selected bid may admit more than one choice of witnesses.
    lower, upper, rate = Q(0), None, Q(0)
    fast = slow = individual = None
    for j, (s, t) in enumerate(rows):
        if i == j or s + r > cap:
            continue
        rhs = s + 2 * r - p
        if t <= d and (rhs < 0 or attained and rhs == 0):
            individual = j
        if t == d:
            continue
        bound = Q(rhs, d - t)
        if t < d:
            if upper is None or bound < upper:
                upper, fast = bound, j
        else:
            if bound > lower:
                lower, slow = bound, j
            if attained or s + r < cap:
                rate = max(rate, bound)
    if r == 0 and attained:
        witnesses = ()
    elif individual is not None:
        witnesses = (individual,)
    else:
        if fast is None or slow is None or lower < upper:
            raise ArithmeticError("missing lower-bound rivals")
        witnesses = (fast, slow)
    return r, attained, rate, witnesses
