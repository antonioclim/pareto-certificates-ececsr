# SPDX-License-Identifier: LicenseRef-Proprietary-Research-Reproducibility-1.0
# Copyright (c) 2026 Antonio Clim. All rights reserved.
# See LICENSE.txt for permitted scholarly reproducibility use.

"""Synthetic benchmark instances and exact separation oracles."""
from __future__ import annotations

from itertools import product as iproduct

import numpy as np
from scipy.optimize import linear_sum_assignment


def bi_knapsack(n: int, seed: int):
    """Bi-objective 0-1 knapsack data with profits and one weight capacity."""
    r = np.random.default_rng(seed)
    v1 = r.integers(10, 100, n).astype(float)
    v2 = r.integers(10, 100, n).astype(float)
    w = r.integers(5, 50, n).astype(int)
    cap = int(0.5 * w.sum())
    return v1, v2, w, cap


def dp_knapsack(profit: np.ndarray, w: np.ndarray, cap: int) -> np.ndarray:
    """Exact 0-1 knapsack maximiser of a linear profit.

    This routine is used as the separation oracle for lambda @ F when F is the
    negative of two profit objectives.
    """
    n = len(w)
    dp = np.zeros(cap + 1)
    choice = np.zeros((n, cap + 1), dtype=bool)
    for i in range(n):
        wi = int(w[i])
        pi = float(profit[i])
        if wi <= cap:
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


def knapsack_oracles(v1, v2, w, cap):
    """Objective and exact separation oracle for bi-objective knapsack."""
    F_of = lambda x: np.array([-(v1 @ x), -(v2 @ x)], dtype=float)
    separate = lambda lam: dp_knapsack(lam[0] * v1 + lam[1] * v2, w, cap)
    return F_of, separate


def enumerate_knapsack(v1, v2, w, cap):
    """Enumerate feasible alternatives and objective vectors for small n."""
    n = len(w)
    X = np.array(list(iproduct([0, 1], repeat=n)), dtype=int)
    feas = X[(X @ w) <= cap]
    Y = np.column_stack([-(feas @ v1), -(feas @ v2)]).astype(float)
    return feas, Y


def strict_gap_from_values(Y: np.ndarray, f0: np.ndarray, lam: np.ndarray, tol: float = 1e-10):
    """Strict scalarisation gap excluding rows equal to the candidate vector.

    If another row has exactly the same objective vector as the candidate, the
    strict objective-image gap is zero, as it should be.
    """
    Y = np.asarray(Y, dtype=float)
    f0 = np.asarray(f0, dtype=float)
    lam = np.asarray(lam, dtype=float)
    vals = (Y - f0) @ lam
    mask = np.any(np.abs(Y - f0) > tol, axis=1)
    if not np.any(mask):
        return None
    return float(np.min(vals[mask]))


def bi_assignment(size: int, seed: int):
    """Random bi-objective assignment cost matrices."""
    r = np.random.default_rng(seed)
    return r.uniform(1, 50, (size, size)), r.uniform(1, 50, (size, size))


def assignment_oracles(C1, C2):
    """Objective and exact separation oracle for bi-objective assignment."""
    size = C1.shape[0]

    def F_of(perm):
        idx = (np.arange(size), perm)
        return np.array([C1[idx].sum(), C2[idx].sum()], dtype=float)

    def separate(lam):
        _, col = linear_sum_assignment(lam[0] * C1 + lam[1] * C2)
        return col

    return F_of, separate
