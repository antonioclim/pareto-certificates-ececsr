# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Antonio Clim

"""Synthetic benchmarks, numerical separation and an integer knapsack oracle."""
from __future__ import annotations

from fractions import Fraction
from itertools import product as iproduct
from math import lcm

import numpy as np
from scipy.optimize import linear_sum_assignment

from .core import _array, _check_unmasked, _integer, _matrix, _tolerance, _vector
from .support import _rational


def _positive_size(n):
    if not _integer(n) or n < 1:
        raise ValueError("the instance size must be a positive integer")
    return int(n)


def _capacity(w, cap):
    masses = _array(w, 1, "masses")
    if (not len(masses) or np.any(masses < 0) or np.any(masses != np.floor(masses))
            or np.any(masses > 2**53)):
        raise ValueError("masses must be non-negative integers in the safe binary64 range")
    if not _integer(cap) or cap < 0:
        raise ValueError("capacity must be a non-negative integer")
    total = sum(map(int, masses))
    if total > np.iinfo(np.int64).max:
        raise ValueError("sum of masses exceeds the signed 64-bit range")
    return masses.astype(np.int64), min(total, int(cap))


def _knapsack(v1, v2, w, cap):
    w, cap = _capacity(w, cap)
    a = _vector(v1, len(w), "first profit vector").copy()
    b = _vector(v2, len(w), "second profit vector").copy()
    return a, b, w, cap


def _coefficients(lam):
    weights = _vector(lam, 2, "weights")
    if np.any(weights < 0) or not np.any(weights > 0):
        raise ValueError("expected non-negative weights with positive sum")
    return weights



def bi_knapsack(n: int, seed: int):
    """Bi-objective 0-1 knapsack data with profits and one weight capacity."""
    n = _positive_size(n)
    r = np.random.default_rng(seed)
    v1 = r.integers(10, 100, n).astype(float)
    v2 = r.integers(10, 100, n).astype(float)
    w = r.integers(5, 50, n).astype(int)
    cap = int(w.sum()) // 2
    return v1, v2, w, cap


def dp_knapsack(profit: np.ndarray, w: np.ndarray, cap: int) -> np.ndarray:
    """Dynamic-programming maximiser of a linear profit in binary64.

    This routine is used as the separation oracle for lambda @ F when F is the
    negative of two profit objectives. Exact ties in the stored values retain
    the earlier solution, excluding the current item.
    """
    w, cap = _capacity(w, cap)
    n = len(w)
    profit = _vector(profit, n, "profit")
    dp = np.zeros(cap + 1)
    choice = np.zeros((n, cap + 1), dtype=bool)
    for i in range(n):
        wi = int(w[i])
        pi = float(profit[i])
        if wi <= cap:
            with np.errstate(over='raise', invalid='raise'):
                cand = dp[: cap + 1 - wi] + pi
            better = cand > dp[wi:]
            newdp = dp.copy()
            newdp[wi:][better] = cand[better]
            choice[i, wi:][better] = True
            dp = newdp
    x = np.zeros(n, dtype=int)
    c = cap
    for i in range(n - 1, -1, -1):
        if c >= 0 and choice[i, c]:
            x[i] = 1
            c -= int(w[i])
    return x


def _exact_dp(v1, v2, w, cap, lam):
    """Integer recurrence with one stored choice per item and capacity."""
    _check_unmasked(lam, "weights", numeric=True)
    pair = np.asarray(lam, dtype=object)
    if pair.shape != (2,):
        raise ValueError("expected two coefficients")
    a, b = map(_rational, pair)
    if min(a, b) < 0 or a + b == 0:
        raise ValueError("expected non-negative weights with positive sum")
    scale = lcm(a.denominator, b.denominator)
    u, v = int(scale * a), int(scale * b)
    dp = [0] * (cap + 1)
    choices = []
    for x, y, mass in zip(v1, v2, w):
        profit = int(x) * u + int(y) * v
        bit = bytearray(cap + 1)
        weight = int(mass)
        for k in range(cap, weight - 1, -1):
            trial = profit + dp[k - weight]
            if trial > dp[k]:
                dp[k] = trial
                bit[k] = 1
        choices.append(bit)
    decision = np.zeros(len(w), dtype=int)
    k = cap
    for i in reversed(range(len(w))):
        if choices[i][k]:
            decision[i] = 1
            k -= int(w[i])
    return decision


def knapsack_oracles(v1, v2, w, cap, *, exact=False):
    """Objective and separation for bi-objective knapsack.

    The default numerical path reproduces the historical experiments,
    including their rounding diagnostics. Set exact=True for integer
    profits whose absolute sums fit in the safe binary64 integer range.
    This path accepts rational or binary weights, scales their exact
    values to integers and keeps the recurrence in Python integers.
    """
    v1, v2, w, cap = _knapsack(v1, v2, w, cap)
    if type(exact) is not bool:
        raise ValueError("exact must be Boolean")
    if exact:
        for profits in (v1, v2):
            if (np.any(profits != np.floor(profits))
                    or sum(abs(int(value)) for value in profits) > 2**53):
                raise ValueError("exact mode requires safe integral objective totals")

    def F_of(x):
        bits = _vector(x, len(w), "knapsack decision")
        if np.any((bits != 0) & (bits != 1)):
            raise ValueError("expected a binary decision")
        if int(w @ bits.astype(np.int64)) > cap:
            raise ValueError("decision exceeds capacity")
        with np.errstate(over="raise", invalid="raise"):
            values = np.array([-(v1 @ bits), -(v2 @ bits)])
        if not np.all(np.isfinite(values)):
            raise ArithmeticError("objective sum outside binary64 range")
        return values

    def separate(lam):
        if exact:
            return _exact_dp(v1, v2, w, cap, lam)
        a, b = _coefficients(lam)
        with np.errstate(over="raise", invalid="raise"):
            return dp_knapsack(a * v1 + b * v2, w, cap)

    return F_of, separate


def enumerate_knapsack(v1, v2, w, cap):
    """Enumerate feasible alternatives and objective vectors for small n."""
    v1, v2, w, cap = _knapsack(v1, v2, w, cap)
    n = len(w)
    X = np.array(list(iproduct([0, 1], repeat=n)), dtype=int)
    feas = X[(X @ w) <= cap]
    with np.errstate(over="raise", invalid="raise"):
        Y = np.column_stack([-(feas @ v1), -(feas @ v2)]).astype(float)
    if not np.all(np.isfinite(Y)):
        raise ArithmeticError("objective sum outside binary64 range")
    return feas, Y


def strict_gap_from_values(Y: np.ndarray, f0: np.ndarray, lam: np.ndarray, tol: float = 1e-10):
    """Compute the weighted gap for decisions, excluding one copy of f0.

    For a singleton domain the gap is absent. Duplicate rows represent
    different decisions, so a second copy yields a non-positive gap.
    The legacy tol argument never merges distinct rows. Signs are computed
    using the exact ratios of the supplied binary64 values. The return value
    is a Fraction for any non-empty comparison set, including ties.
    """
    Y = _matrix(Y)
    f0 = _vector(f0, Y.shape[1], "candidate")
    lam = _vector(lam, Y.shape[1], "weights")
    _tolerance(tol)
    hits = np.flatnonzero(np.all(Y == f0, axis=1))
    if not len(hits):
        raise ValueError("candidate absent from verification domain")
    if len(Y) == 1:
        return None
    weights = tuple(map(Fraction, lam.tolist()))
    base = tuple(map(Fraction, f0.tolist()))
    gap = min(sum(w * (Fraction(v) - x) for w, v, x in zip(weights, row, base))
              for i, row in enumerate(Y.tolist()) if i != hits[0])
    return gap


def bi_assignment(size: int, seed: int):
    """Random bi-objective assignment cost matrices."""
    size = _positive_size(size)
    r = np.random.default_rng(seed)
    return r.uniform(1, 50, (size, size)), r.uniform(1, 50, (size, size))


def assignment_oracles(C1, C2):
    """Objective and floating-point separation oracle for bi-objective assignment."""
    C1, C2 = _matrix(C1).copy(), _matrix(C2).copy()
    size = C1.shape[0]
    if C1.shape != (size, size) or C2.shape != C1.shape:
        raise ValueError("assignment requires two square matrices of matching shape")

    def F_of(perm):
        _check_unmasked(perm, "permutation", numeric=True)
        items = np.asarray(perm, dtype=object)
        if (items.shape != (size,) or not all(map(_integer, items))
                or sorted(map(int, items)) != list(range(size))):
            raise ValueError("expected a zero-based column permutation")
        idx = (np.arange(size), items.astype(int))
        with np.errstate(over="raise", invalid="raise"):
            return np.array([C1[idx].sum(), C2[idx].sum()], dtype=float)

    def separate(lam):
        a, b = _coefficients(lam)
        with np.errstate(over="raise", invalid="raise"):
            _, col = linear_sum_assignment(a * C1 + b * C2)
        return col

    return F_of, separate
