# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Antonio Clim

"""Test exact optimality checks on small assignment and knapsack instances."""
from fractions import Fraction as Q
import math
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import verify_witnesses as proof


def test_assignment_dual_on_the_rounded_counterexample():
    off = math.nextafter(5.0, 0.0)
    costs = [[[5., 5.], [5., 5.]], [[5., off], [off, 5.]]]
    try:
        proof.assignment(costs, [0, 1], (1, 1))
    except ValueError as exc:
        assert "negative assignment exchange cycle" in str(exc)
    else:
        raise AssertionError("incorrectly confirmed diagonal")
    dual = {}
    proof.assignment(costs, [1, 0], (1, 1), dual=dual)
    assert dual["value"] == Q(10) - Q(1, 2**50)
    assert sum(dual["rows"]) + sum(dual["columns"]) == dual["value"]
    assert all(dual["rows"][i] + dual["columns"][j]
               <= (Q(costs[0][i][j]) + Q(costs[1][i][j])) / 2
               for i in range(2) for j in range(2))


def test_knapsack_proof_overrides_a_binary64_selection_tie():
    m = 2**52
    data = [[m, m + 1], [m, m], [1, 1], 1]
    y = proof.knapsack(data, [1, 0])
    try:
        proof.optimal_knapsack(data, y, (1, 1))
    except ValueError as exc:
        assert "suboptimal knapsack" in str(exc)
    else:
        raise AssertionError("incorrectly confirmed first item")
    proof.optimal_knapsack(data, proof.knapsack(data, [0, 1]), (1, 1))


def test_assignment_dual_closes_a_nontrivial_three_cycle():
    costs = [[5., 3., 9.], [9., 5., 4.], [7., 9., 5.]]
    # Each transposition is worse than the diagonal. A three-cycle wins.
    for i, j in ((0, 1), (1, 2), (0, 2)):
        assert costs[i][j] + costs[j][i] > costs[i][i] + costs[j][j]
    try:
        proof.assignment([costs, costs], [0, 1, 2], (1, 1))
    except ValueError as exc:
        assert "negative assignment exchange cycle" in str(exc)
    else:
        raise AssertionError("missed a negative three-cycle")
    dual = {}
    proof.assignment([costs, costs], [1, 2, 0], (1, 1), dual=dual)
    assert dual["value"] == 14 and dual["checked_inequalities"] == 9
