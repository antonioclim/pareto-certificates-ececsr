# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Antonio Clim

"""Test search proposals, rounding errors and explicit support checks."""
from fractions import Fraction
from itertools import product
import json
from pathlib import Path
import sys

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from pareto_certificates import (
    certificate_search, certify_explicit_support, check_linear_certificate,
)
from pareto_certificates.instances import assignment_oracles, knapsack_oracles


def _proposal(out, claim):
    assert out["certified"] is False and out["claim"] is None
    assert out["proposed"] is True and out["conditional_claim"] == claim
    assert out["scope"] == "conditional_on_global_oracle"
    assert out["reason"] == "candidate_by_separation"
    json.dumps(out, allow_nan=False)


def _rounding_case(oracles, decisions, gap, endpoint):
    objective, separate = oracles
    image = [objective(x) for x in decisions]
    assert np.all(image[1] <= image[0]) and np.any(image[1] < image[0])
    out = certificate_search(objective, separate, image[0])
    _proposal(out, "pareto_efficient")
    assert out["lam"] == [0.5, 0.5] and out["separation_calls"] == 1
    comparison = check_linear_certificate(image, None, 0, out["lam"])
    assert comparison.verdict == "notCertifiedByThisCertificate"
    assert Fraction(comparison.data["gap_exact"]) == gap < 0
    # The dominated candidate can still have weak support at an endpoint.
    family = certify_explicit_support(image, 0)
    assert family["certified"] and family["claim"] == "weak_pareto"
    assert family["lam_exact"] == endpoint and family["gap_exact"] == "0"


def test_rounded_assignment_proposal_is_not_a_certificate():
    c1 = np.full((2, 2), 5.)
    c2 = c1.copy()
    c2[0, 1] = c2[1, 0] = np.nextafter(5., 0.)
    assert np.all((c1 + c2) / 2 == 5.)
    _rounding_case(assignment_oracles(c1, c2), [np.array([0, 1]), np.array([1, 0])],
                   Fraction(-1, 2**50), ["1", "0"])


def test_rounded_knapsack_proposal_is_not_a_certificate():
    m = 2 ** 52
    a, b = np.array([m, m + 1]), np.array([m, m])
    assert np.all(0.5 * a + 0.5 * b == m)
    _rounding_case(knapsack_oracles(a, b, np.array([1, 1]), 1),
                   [np.array([1, 0]), np.array([0, 1]), np.array([0, 0])],
                   Fraction(-1, 2), ["0", "1"])


def test_strict_gap_from_oracle_also_requires_verification():
    y = np.array([[0, 0], [1, 2]])
    strict = certificate_search(lambda j: y[j], lambda lam: 0, y[0],
                                mode="strict", gap_oracle=lambda lam: 1.5)
    _proposal(strict, "pareto_efficient")
    assert strict["strict_gap"] == 1.5
    for result in (
        certificate_search(lambda j: y[j], lambda lam: 1, y[0]),
        certificate_search(lambda j: y[j], lambda lam: 0, y[1]),
        certificate_search(lambda j: y[j], lambda lam: 0, y[0], mode="strict"),
    ):
        assert result["certified"] is False and result["proposed"] is False
        assert result["claim"] is None and result["conditional_claim"] is None


def test_exact_support_at_the_singleton_one_third():
    y = [[0, 2], [2, 1], [4, 0]]
    out = certify_explicit_support(y, np.int64(1))
    assert out["scope"] == "supplied_feasible_image"
    assert out["certified"] is True and out["claim"] == "pareto_efficient"
    assert out["reason"] == "exact_support" and out["gap_exact"] == "0"
    assert out["interval_exact"] == ["1/3", "1/3"]
    assert out["lam_exact"] == ["1/3", "2/3"]
    assert json.loads(json.dumps(out, allow_nan=False)) == out


def test_refusal_retains_one_or_two_rows():
    for rows in ([[0, 0], [21, -59], [-26, 42]], [[0, 0], [-1, -1]], [[0, 0], [-3, -1]]):
        out = certify_explicit_support(rows, 0)
        assert not out["certified"] and out["reason"] == "finite_witness_refusal"
        assert out["interval_exact"] is out["lam_exact"] is out["claim"] is None
        assert out["witness_indices"] == list(range(1, len(rows)))
        lo, hi = map(Fraction, out["bounds_exact"])
        assert lo > hi


def test_mixed_coordinates_singleton_and_duplicate_rows():
    # The integer difference of one would disappear on conversion to float.
    big = 2 ** 60
    half = Fraction(1, 2)
    y = [[big, np.float32(0.5)], [big + 1, 0.0], [big - 1, 2 * half]]
    result = certify_explicit_support(y, 0)
    assert result["lam_exact"] == ["1/3", "2/3"]
    assert certify_explicit_support(y[:1], 0)["gap_exact"] is None
    repeated = certify_explicit_support([y[0], y[0]], 0)
    assert repeated["gap_exact"] == "0" and repeated["claim"] == "pareto_efficient"


def test_reject_invalid_support_data_including_after_a_contradiction():
    for value in (True, np.bool_(False), np.nan, np.inf, "3", None, 1j):
        with np.testing.assert_raises(ValueError):
            certify_explicit_support([[0, 0], [-1, -1], [value, 1]], 0)
    with np.testing.assert_raises(ValueError):
        certify_explicit_support(np.ma.array([[0, 0]], mask=[[False, True]]), 0)
    for idx in (False, np.bool_(False), -1, 1, 0.0):
        with np.testing.assert_raises(ValueError):
            certify_explicit_support([[0, 0]], idx)


def test_exhaustive_support_on_three_by_three_lattice():
    # Every break point is a/(a+b) for a,b in {0,1,2}, a+b>0.
    # All endpoints are multiples of 1/6 on this lattice only.
    grid = list(product(range(3), repeat=2))
    examined = 0
    for mask in range(1, 2**len(grid)):
        rows = [r for j, r in enumerate(grid) if mask & (1 << j)]
        scores = [[a * x + (6 - a) * y for x, y in rows] for a in range(7)]
        for idx, (x, y) in enumerate(rows):
            examined += 1
            hits = [a for a, costs in enumerate(scores) if min(costs) == costs[idx]]
            out = certify_explicit_support(rows, idx)
            assert out["certified"] == bool(hits)
            if not hits:
                rivals = [rows[j] for j in out["witness_indices"]]
                assert 1 <= len(rivals) <= 2
                for a in range(7):
                    assert any(a * (u - x) + (6 - a) * (v - y) < 0 for u, v in rivals)
                continue
            assert list(map(Fraction, out["interval_exact"])) == [
                Fraction(min(hits), 6), Fraction(max(hits), 6)]
            strong = not any(u <= x and v <= y and (u, v) != (x, y) for u, v in rows)
            assert out["claim"] == ("pareto_efficient" if strong else "weak_pareto")
    assert examined == 2304
