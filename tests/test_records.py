# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Antonio Clim

"""Regression checks for exact bicriteria support and candidate reconstruction."""
from fractions import Fraction
import hashlib
import json
from pathlib import Path
import sys

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "src"), str(ROOT / "experiments")]

from _common import domain, recorded_search
from pareto_certificates.instances import (
    bi_knapsack, dp_knapsack, knapsack_oracles, strict_gap_from_values,
)
from pareto_certificates.support import support_bounds, support_interval


def _invalid(call):
    try:
        call()
    except ValueError:
        return
    raise AssertionError("invalid input accepted")


def test_support_singleton_omitted_by_weight_grid():
    image = [[0, 2], [2, 1], [4, 0]]
    assert support_interval(image, 1) == (Fraction(1, 3), Fraction(1, 3))
    assert support_interval([[0, 0], [1, 0]], 1) == (0, 0)
    assert support_interval([[0, 0], [0, 1]], 1) == (1, 1)
    assert support_interval([[0, 0], [1, 1]], 1) is None
    assert support_interval([[0, 0], [0, 0]], 1) == (0, 1)


def test_support_preserves_large_integers_and_fractions():
    z = 2 ** 60
    assert support_interval([[z, 1], [z+1, 0]], 0) == (Fraction(1, 2), 1)
    assert support_interval([[0, Fraction(1, 5)], [1, 0]], 0) == (Fraction(1, 6), 1)
    assert support_interval(np.array([[0, 0.5], [1, 0]]), 0) == (Fraction(1, 3), 1)


def test_two_cut_refusal():
    lower, upper = support_bounds([[0, 0], [21, -59], [-26, 42]], 0)
    assert lower == Fraction(59, 80) and upper == Fraction(21, 34)
    assert lower > upper


def test_support_rejects_bad_inputs():
    for image in ([], [[0, 1, 2]], [[0, 0], [np.nan, 0]], [[0, 0], [np.inf, 0]]):
        _invalid(lambda: support_bounds(image, 0))
    for k in (-1, 1, False, 0.5):
        _invalid(lambda: support_bounds([[0, 0]], k))


def test_duplicate_decision_gap():
    weights = [0.5, 0.5]
    assert strict_gap_from_values([[0, 0], [0, 0], [1, 1]], [0, 0], weights) == 0
    assert strict_gap_from_values([[0, 0], [-1e-11, 0]], [0, 0], weights) < 0
    assert strict_gap_from_values([[0, 0]], [0, 0], weights) is None
    _invalid(lambda: strict_gap_from_values([[0, 0]], [1, 1], weights))
    _invalid(lambda: strict_gap_from_values([[0, 0], [np.nan, 1]], [0, 0], weights))


def test_domain_hash_includes_data_and_verification_set():
    v1, v2, w, cap = data = bi_knapsack(10, 1)
    spec = domain("knapsack", 1, *data)
    expected_data = [v1.tolist(), v2.tolist(), w.tolist(), cap]
    description = {k: v for k, v in spec.items() if k != "sha256"}
    raw = json.dumps(dict(domain=description, data=expected_data), sort_keys=True, separators=(",", ":"))
    assert hashlib.sha256(raw.encode("ascii")).hexdigest() == spec["sha256"]
    assert spec["sha256"] != domain("fractional", 1, *data)["sha256"]
    assert spec["sha256"] != domain("knapsack", 1, v1 + 1, v2, w, cap)["sha256"]


def test_trace_contains_replayable_decisions():
    v1, v2, w, cap = data = bi_knapsack(50, 1)
    F, sep = knapsack_oracles(*data)
    x0 = dp_knapsack(0.6 * v1 + 0.4 * v2, w, cap)
    row = recorded_search(domain("knapsack", 1, *data), x0, F, sep)
    assert row["proposed"] and not row["certified"] and row["claim"] is None
    assert row["separation_calls"] == len(row["trace"])
    assert row["cuts_added"] + 1 == row["separation_calls"]
    assert row["x0"] == x0.tolist() and row["f0"] == F(x0).tolist()
    for step in row["trace"]:
        x = np.asarray(step["x"])
        assert np.all((x == 0) | (x == 1)) and w @ x <= cap
        assert step["f"] == F(x).tolist()
        assert step["difference"] == (F(x) - F(x0)).tolist()
    json.dumps(row, allow_nan=False)
