# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Antonio Clim

"""Regression checks for decision identity, exact gaps and optional exact paths.

Run independently with python -B tests/test_api_exactness.py for a JSON record.
"""
from collections import Counter
from enum import Enum
from fractions import Fraction as Q
from itertools import product, combinations_with_replacement
from pathlib import Path
import json
import platform
import sys
import numpy as np
import scipy

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from pareto_certificates import (
    certificate_search, parametric_certificate, check_linear_certificate,
    certify_explicit_support, check_chebyshev_certificate, chebyshev_certificate,
)
from pareto_certificates import instances as inst
from pareto_certificates.core import (
    chebyshev_certificate_exact, check_chebyshev_certificate_exact,
    dominates, pareto_status, chebyshev_value,
)

REPORT = {}


def _require(test, context):
    if not test:
        raise ArithmeticError(context)


def _reject(call):
    try:
        call()
    except ValueError:
        return
    raise AssertionError("invalid input accepted")


def _dot(row, pair):
    return sum(Q(a) * Q(b) for a, b in zip(row, pair))


def _search(rows, *, order=None, oracle=None, tol=0.):
    def separate(weights):
        return min(range(len(rows)) if order is None else order,
                   key=lambda j: _dot(rows[j], weights))

    if oracle is None:
        oracle = lambda w: inst.strict_gap_from_values(rows, rows[0], w)
    out = certificate_search(rows.__getitem__, separate, rows[0], p=len(rows[0]),
                             gap_oracle=oracle, mode="strict", tol=tol)
    _require(out["certified"] is False and out["claim"] is None, "proposal status")
    json.dumps(out, allow_nan=False)
    return out


def _ratio(x, y):
    return parametric_certificate(lambda _: 1, lambda _: 1, [x], y)


def test_ratio_labels_and_exact_membership():
    class Decision(str, Enum):
        A = "A"

    accepted = rejected = 0
    for scalar, present, wrong in (
            (np.str_("a\0"), "a\0", "a"),
            (np.str_("a\0\0"), "a\0\0", "a\0"),
            (np.bytes_(b"a\0\0"), b"a\0\0", b"a"),
            (Decision.A, "A", "Decision.A"),
            (np.int64(2**53 + 1), 2**53 + 1, float(2**53)),
            (np.bool_(True), True, 1),
            (np.str_("1"), "1", 1),
            (np.str_("a\0b"), "a\0b", "ab")):
        for form in (lambda x: x, lambda x: np.array([x], dtype=object)):
            a, b, c = map(form, (scalar, present, wrong))
            for x, y in ((a, b), (b, a)):
                _require(_ratio(x, y)["certified"], "present candidate rejected")
                accepted += 1
            for x, y in ((a, c), (c, a)):
                _reject(lambda: _ratio(x, y))
                rejected += 1
    _reject(lambda: _ratio(["A"], [["A"]]))
    for d in (0, -1):
        _reject(lambda: parametric_certificate(lambda _: 1, lambda i: (1, d)[i], [0, 1], 0))
    REPORT["ratio_membership"] = dict(present=accepted, absent=rejected, rank_and_denominator_rejections=3)


def test_gap_absence_duplicate_and_contradiction():
    singleton = _search([[1, 1]])
    repeated = _search([[1, 1], [1, 1]])
    for out, kind in ((singleton, "absent"), (repeated, "exact")):
        _require(out["gap_kind"] == kind and out["scope"] == "current_weights_only"
                 and not out["proposed"], out)
    _require(singleton["strict_gap"] is None and repeated["strict_gap_exact"] == "0", "gap")
    rows = [[3, 1], [0, 2], [2, 1]]
    for value in (None, .5, Q(1, 2)):
        out = _search(rows, order=(1, 2, 0), oracle=lambda _: value)
        _require(out["reason"] == "inconsistent_gap_oracle" and not out["proposed"], out)
    truthful = _search(rows, order=(1, 2, 0))
    _require(truthful["strict_gap_exact"] == "0" and not truthful["proposed"], truthful)
    estimated = _search([[0, 0], [1, 2]], oracle=lambda _: 1.5)
    _require(estimated["gap_kind"] == "estimate" and estimated["stability_radius"] is None
             and "stability_radius_exact" not in estimated, estimated)
    REPORT["gap_oracle_consistency"] = dict(singleton=singleton, duplicate=repeated,
                           inconsistent=3, floating_gap=estimated)


def test_boolean_and_temporal_coercions():
    rows = [[0, 0], [1, 1]]
    for weights in ([True, 0.], [1., False], [np.bool_(True), 0.], [np.array(True), 0.]):
        out = check_linear_certificate(rows, None, 0, weights)
        _require(out.verdict == "invalidInput", weights)
    temporal = 0
    for time in (np.datetime64(0, "ns"), np.timedelta64(0, "ns")):
        for value in (time, np.array(time), np.array([time]), [np.array([time])]):
            _reject(lambda: _ratio(value, [0]))
            _reject(lambda: _ratio([0], value))
            _reject(lambda: certify_explicit_support([[0, value]], 0))
            temporal += 3
        _reject(lambda: certify_explicit_support(np.array([[time, time]]), 0))
        _reject(lambda: certify_explicit_support(rows, time))
        _require(check_linear_certificate(rows, None, time, [.5, .5]).verdict == "invalidInput", time)
        _reject(lambda: certificate_search(lambda _: rows[0], lambda _: 0, rows[0], p=time))
        temporal += 4
    _require(check_linear_certificate(rows, None, 0, [1., 0.]).verdict ==
             "certifiedParetoEfficient", "valid numerical input")
    REPORT["boolean_and_temporal_inputs"] = dict(boolean_rejections=4, temporal_rejections=temporal)


def test_gap_accuracy_and_rounding():
    counts = Counter()
    for u in range(1, 65):
        for label, rows in (("equal_weights", [[0., 0.], [1., u * 2.**-54]]),
                            ("endpoint_weights", [[-u * 2.**-54, 0.], [1., -2.]])):
            out = _search(rows)
            weights = out["lam"]
            _require(weights == ([.5, .5] if label == "equal_weights" else [1., 0.]), "unexpected weights")
            exact = _dot(rows[1], weights) - _dot(rows[0], weights)
            fixed = check_linear_certificate(rows, None, 0, weights)
            _require(out["proposed"] and Q(out["strict_gap_exact"]) == exact and
                     Q(out["stability_radius"]) <= Q(out["stability_radius_exact"]) == exact / 2,
                     (label, u, out))
            _require(Q(fixed.data["gap_exact"]) == exact and Q(fixed.stability_radius) <= exact / 2,
                     "fixed versus proposed gap")
            counts[label] += 1
    third = _search([[0]*3, [1]*3])
    _require(Q(third["strict_gap_exact"]) != 1 and Q(third["stability_radius_exact"]) == Q(1, 2),
             "exact sum of three binary64 weights")
    REPORT["gap_rounding"] = dict(proposals=dict(counts), excessive_radii=0,
                             spurious_inconsistencies=0, three_weights=third)


def test_display_range_and_cut_overflow():
    rows = [[0., 0.], [2.**-1074, 0.]]
    tiny = _search(rows)
    _require(tiny["proposed"] and Q(tiny["strict_gap_exact"]) == Q(1, 2**1075)
             and tiny["strict_gap"] is None and tiny["stability_radius"] is None
             and Q(tiny["stability_radius_exact"]) == Q(1, 2**1076), tiny)
    _require(not _search(rows, tol=1e-9)["proposed"], "positive threshold")
    cut = _search([[1e308, 0.], [-1e308, 0.]])
    _require(cut["reason"] == "cut_out_of_range" and cut["scope"] == "inconclusive"
             and Q(cut["cut_exact"][0]) == -2 * Q(1e308), cut)
    edge = _search([[1.7e308], [-1.7e308]])
    _require(edge["separator_value"] is None and Q(edge["separator_value_exact"]) < 0, edge)
    for i, good in ((0, True), (1, False)):
        answer = check_linear_certificate([[-1.7e308], [1.7e308]], None, i, [1.])
        _require(answer.verdict.startswith("certified") == good and answer.gap is None
                 and answer.data["display_status"]["gap"] == "overflow"
                 and Q(answer.data["gap_exact"]) == (1 if good else -1)*2*Q(1.7e308), answer)
    for a, b, flag in ((1e200, 1e-200, "overflow"), (1e-200, 1e200, "underflow")):
        ratio = parametric_certificate(lambda _: a, lambda _: b, [0], 0)
        _require(ratio["certified"] and ratio["display_status"]["r0"] == flag
                 and ratio["r0"] is None and Q(ratio["r0_exact"]) == Q(a)/Q(b), ratio)
    REPORT["underflow_and_overflow"] = dict(underflow=tiny, overflow=cut, linear_extremes=2, ratio_extremes=2)


def test_exact_chebyshev_rescues_rounded_weights():
    rows = [[4, 0], [0, 2**-54]]
    binary = chebyshev_certificate(rows, 0)
    _require(binary[2] == 0., "retain diagnostic for rounded construction")
    r, w, rho, delta, spread, bound = chebyshev_certificate_exact(rows, 0)
    answer = check_chebyshev_certificate_exact(rows, 0, r, w, rho)
    _require(w == (Q(1, 6), Q(5, 6)) and 0 < rho < bound == delta/spread
             and Q(answer.data["gap_exact"]) == delta/2, "exact Chebyshev rescue")
    for args in ((r, w, 0), (r, [1, False], rho), ([-1, 0], w, rho)):
        _require(check_chebyshev_certificate_exact(rows, 0, *args).verdict == "invalidInput", args)
    _reject(lambda: chebyshev_certificate_exact(rows, 0, eta=0))
    REPORT["exact_chebyshev"] = dict(weights=list(map(str, w)), rho=str(rho), gap=answer.data["gap_exact"])


def test_exact_chebyshev_exhaustive_small_images():
    grid = tuple(product(range(3), repeat=2))
    counts = Counter()
    for n in range(1, 5):
        for rows in combinations_with_replacement(grid, n):
            for i, target in enumerate(rows):
                dominated = any(u <= target[0] and v <= target[1] and (u, v) != target
                                for u, v in rows)
                r, w, rho, _, _, _ = chebyshev_certificate_exact(rows, i, Q(1, 3))
                _require((rho > 0) != dominated, rows)
                if dominated:
                    counts["dominated"] += 1
                    continue
                out = check_chebyshev_certificate_exact(rows, i, r, w, rho)
                _require(out.verdict == "certifiedParetoEfficient", rows)
                gap = out.data["gap_exact"]
                _require((gap is None and len(set(rows)) == 1) or
                         (gap is not None and Q(gap) > 0), "distinct image optimum")
                counts["efficient"] += 1
    REPORT["chebyshev_grid"] = dict(counts)


def test_tolerance_is_no_substitute_for_feasibility():
    rows = [[1, 1], [0, 0]]
    out = check_linear_certificate([[1e-15, 0], [0, 0]], None, 0, [.5, .5], tol=1.)
    _require(out.verdict == "notCertifiedByThisCertificate", out)
    inactive = check_linear_certificate(rows, [[-1e-15], [0]], 0, [.5, .5],
                                        mu=[1e16], active=[0], tol=1.)
    weights = check_linear_certificate(rows, None, 0, [.51, .5], tol=1.)
    _require(inactive.verdict == weights.verdict == "invalidInput", "invalid relaxation")
    REPORT["tolerance_checks"] = [out.verdict, inactive.verdict, weights.verdict]


def test_helpers_validate_domains():
    for mass in ([1.5], [-1], [True], [np.nan]):
        _reject(lambda: inst.dp_knapsack([5], mass, 1))
        _reject(lambda: inst.knapsack_oracles([5], [5], mass, 1))
        _reject(lambda: inst.enumerate_knapsack([5], [5], mass, 1))
    for cap in (1.25, -1, True):
        _reject(lambda: inst.dp_knapsack([5], [1], cap))
    _reject(lambda: inst.knapsack_oracles([5], [1, 2], [1], 1))
    f, solve = inst.knapsack_oracles([5., 8.], [1, 3], [1, 2], 2)
    for bits in ([0, 0, 1], [.5, 0], [1, 1], [-1, 1], [0, True]):
        _reject(lambda: f(bits))
    for weights in ([1], [-1, 1], [True, 1], [0, 0]):
        _reject(lambda: solve(weights))
    _require(f([0, 1]).tolist() == [-8., -3.], "valid decision")
    c = [[0, 1], [0, 2]]
    for matrix in ([[1]], [[0, 1]], [[0, 1], [1, np.inf]]):
        _reject(lambda: inst.assignment_oracles(c, matrix))
    cost, sep = inst.assignment_oracles(c, c)
    for perm in ([0, 0], [0, 2], [-1, 0], [0, 1, 2], [False, 1], [0., 1.]):
        _reject(lambda: cost(perm))
    _require(cost(sep([1, 1])).tolist() == [1., 1.], "valid assignment")
    REPORT["oracle_input_checks"] = dict(invalid_inputs=34, valid_inputs=2)


def test_integer_knapsack_separation():
    examples = []
    for n, seed in ((5, 594), (10, 240), (14, 38), (12, 2)):
        a, b, masses, capacity = data = inst.bi_knapsack(n, seed)
        f, numerical = inst.knapsack_oracles(*data)
        _, integer = inst.knapsack_oracles(*data, exact=True)
        items = list(zip(map(int, a), map(int, b), map(int, masses)))
        vectors = [bits for bits in product((0, 1), repeat=n)
                   if sum(bit * item[2] for bit, item in zip(bits, items)) <= capacity]

        def image(bits):
            return tuple(-sum(int(bit) * item[k] for bit, item in zip(bits, items))
                         for k in range(2))

        rows = [image(bits) for bits in vectors]
        for pair in ((.6, .4), (Q(3, 5), Q(2, 5))):
            proposal = integer(pair)
            best = min(_dot(row, pair) for row in rows)
            _require(_dot(image(proposal), pair) == best and tuple(f(proposal)) == image(proposal),
                     "integer optimum")
            if pair[0] == Q(3, 5):
                continue
            old = numerical(pair)
            loss = _dot(image(old), pair) - best
            _require((loss > 0) == (n != 12), "unexpected historical gap")
            examples.append(dict(n=n, seed=seed, count=len(vectors), binary64_loss=str(loss),
                                 exact_loss="0", exact_objectives=image(proposal)))
    for exact in (False, True):
        objective, solve = inst.knapsack_oracles([1, 2], [1, 2], [0, 2], 0, exact=exact)
        _require(objective(solve([1, 1])).tolist() == [-1., -1.], "zero capacity")
    _reject(lambda: inst.knapsack_oracles([1.5], [1], [1], 1, exact=True))
    _reject(lambda: inst.knapsack_oracles([2**53, 1], [0, 0], [1, 1], 2, exact=True))
    REPORT["integer_knapsack"] = examples


def test_support_dominator_and_empty_witness():
    counts = Counter()
    grid = tuple(product(range(3), repeat=2))
    for mask in range(1, 1 << len(grid)):
        rows = [row for k, row in enumerate(grid) if mask & (1 << k)]
        for idx, (x, y) in enumerate(rows):
            out = certify_explicit_support(rows, idx, include_dominator=True)
            rivals = [j for j, (u, v) in enumerate(rows)
                      if u <= x and v <= y and (u < x or v < y)]
            _require(out["dominating_rival_index"] == (rivals[0] if rivals else None), out)
            if out["interval_exact"] in (["0", "0"], ["1", "1"]):
                _require(rivals and not out["witness_indices"], "weak endpoint without dominator")
                counts["endpoint_" + out["interval_exact"][0]] += 1
            counts["cases"] += 1
    _require(counts["cases"] == 2304 and counts["endpoint_0"] == counts["endpoint_1"] > 0, counts)
    REPORT["support_and_dominance"] = dict(counts)


def test_multiplier_comparisons():
    counts = Counter()
    for row in product((-1, 0, 1), repeat=3):
        for g, mu in product((-1, 0, 1), (0, 1, 2)):
            for a in range(5):
                for b in range(5 - a):
                    w = [a / 4, b / 4, (4 - a - b) / 4]
                    gap = _dot(row, w) + g * mu
                    expected = ("notCertifiedByThisCertificate" if gap < 0 else
                                "certifiedParetoEfficient" if gap > 0 or min(w) > 0
                                else "certifiedWeakPareto")
                    out = check_linear_certificate([[0]*3, row], [[0], [g]], 0, w, mu=[mu])
                    _require(out.verdict == expected and Q(out.data["gap_exact"]) == gap, out)
                    if gap >= 0:
                        _require(0 <= Q(out.stability_radius) <= gap / 2, "radius")
                        if g <= 0:
                            _require(max(row) >= 0, "domination")
                            if expected == "certifiedParetoEfficient":
                                _require(max(row) > 0 or min(row) >= 0, "strong domination")
                    counts[expected] += 1
    _require(sum(counts.values()) == 3645, counts)
    REPORT["multiplier_cases"] = dict(counts)


def test_diagnostics_and_display_comparisons():
    points = tuple(product(range(-2, 3), repeat=2))
    for x, y, t in product(points, points, (0, .5, 1)):
        ordinary = all(a <= b+t for a, b in zip(x, y)) and any(a < b-t for a, b in zip(x, y))
        strict = all(a < b-t for a, b in zip(x, y))
        _require(dominates(x, y, False, t) == ordinary and dominates(x, y, True, t) == strict, (x, y))
        _require(pareto_status([x], y, t)[:2] == (not strict, not ordinary), (x, y))
    for w, rho in product(product([.25, .5, 1, 2], repeat=2), [.125, .25, .5]):
        values = chebyshev_value(points, [-3, -3], w, rho)
        for i, (x, y) in enumerate(points):
            expected = max(Q(w[0])*(x+3), Q(w[1])*(y+3)) + Q(rho)*(x+y+6)
            out = check_chebyshev_certificate(points, i, [-3, -3], w, rho)
            _require(Q(out.data["value_exact"]) == expected == values[i], "display standard")
    rows = [[1., 0.], [1., 2.**-54]]
    shown = chebyshev_value(rows, [-1., -1.], [1., 1.], 1.)
    out = check_chebyshev_certificate(rows, 1, [-1., -1.], [1., 1.], 1.)
    _require(shown[0] == shown[1] and Q(out.data["gap_exact"]) == -Q(1, 2**54)
             and out.verdict == "notCertifiedByThisCertificate", "rounded tie")
    REPORT["diagnostics"] = dict(dominance=3750, display=1200, tie=shown.tolist(),
                                 exact_gap=out.data["gap_exact"])


if __name__ == "__main__":
    tests = [f for k, f in globals().items() if k.startswith("test_") and callable(f)]
    for fn in tests:
        fn()
    print(json.dumps(dict(python=platform.python_version(), numpy=np.__version__,
                          scipy=scipy.__version__, tests=len(tests), results=REPORT),
                     sort_keys=True, indent=2, allow_nan=False))
