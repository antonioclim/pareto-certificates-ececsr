# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Antonio Clim

"""Regression tests for the finite checkers and conditional searches."""
from fractions import Fraction
from pathlib import Path
import sys
from unittest.mock import patch

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from pareto_certificates.core import (
    check_linear_certificate as linear,
    chebyshev_certificate as construct,
    check_chebyshev_certificate as check,
    nondominated_indices,
)
from pareto_certificates.search import certificate_search as search
from pareto_certificates.fractional import parametric_certificate as ratio


def _rejects(fn):
    try:
        fn()
    except ValueError:
        return
    raise AssertionError("an invalid argument was accepted")


def _search(y, **kwargs):
    y = np.asarray(y, dtype=float)
    return search(lambda i: y[i], lambda w: np.argmin(y @ w), y[0], **kwargs)


def test_inactive_multipliers_never_rescue_a_dominated_candidate():
    f = [[1, 1], [0, 0]]
    w = [.5, .5]
    for g, multiplier in ((-1, 2), (-1e-11, 2e11)):
        for active in ([0], None):
            out = linear(f, [[g], [0]], 0, w, [multiplier], active)
            assert out.verdict == "invalidInput"
        assert linear(f, [[g], [0]], 0, w).gap == -1


def test_feasibility_and_active_set_structure():
    f, g, w = [[0], [1]], [[0], [-1]], [1]
    assert linear(f, [[1e-14], [0]], 0, w).verdict == "invalidInput"
    for indices in ([-1], [0, 0], [True], [0.0], [1]):
        assert linear(f, g, 0, w, active=indices).verdict == "invalidInput"
    assert linear(f, None, 0, w, [1]).verdict == "invalidInput"
    assert linear(f, g, 0, w, [-1e-15]).verdict == "invalidInput"
    assert linear(f, g, 0, w, [0.5]).gap == .5


def test_active_multiplier_on_a_three_row_domain():
    f, g, w = [[10, 5], [11, 6], [8, 4]], [[0], [-1], [2]], [.5, .5]
    assert linear(f, g, 0, w).gap == -1.5
    corrected = linear(f, g, 0, w, [.75])
    assert corrected.verdict == "certifiedParetoEfficient"
    assert corrected.gap == 0 and corrected.stability_radius == 0
    assert linear(f[:2], None, 0, w).gap == 1


def test_no_gap_tolerance_and_no_rounded_ties():
    for loss in (1e-11, np.nextafter(0., 1.)):
        out = linear([[loss, 1.], [0., 1.]], None, 0, [.5, .5])
        assert out.verdict == "notCertifiedByThisCertificate"
        assert Fraction(out.data["gap_exact"]) < 0
    out = linear([[1e16, 1.], [1e16, 0.]], None, 0, [.5, .5])
    assert out.gap == -.5
    assert linear([[1, 0]], None, 0, [1, -1e-14]).verdict == "invalidInput"


def test_weak_zero_weight_and_strict_alternative():
    weak = linear([[1, 1], [1, 0]], None, 0, [1, 0])
    strict = linear([[1, 1], [2, 0]], None, 0, [1, 0])
    assert weak.verdict == "certifiedWeakPareto" and weak.gap == 0
    assert strict.verdict == "certifiedParetoEfficient" and strict.gap == 1


def test_singleton_image_and_distinct_decisions():
    for y in ([[2, 3]], [[2, 3], [2, 3]]):
        r, w, rho, delta, bound, limit = construct(y, 0)
        assert delta == limit == np.inf and bound == 0 and rho > 0
        out = check(y, 0, r, w, rho)
        assert out.verdict == "certifiedParetoEfficient" and out.gap is None
    y = [[1, 1], [0, 0], [0, 0]]
    assert linear(y, None, 2, [.5, .5]).gap == 0
    assert check(y, 2, *construct(y, 2)[:3]).gap > 0
    assert nondominated_indices(y) == [1, 2]


def test_chebyshev_rejects_tiny_losses_and_wrong_dimensions():
    y = [[1e-14, 1], [0, 1]]
    out = check(y, 0, [-1, -1], [1, 1], .1)
    assert out.verdict == "notCertifiedByThisCertificate" and out.gap < 0
    assert check(y, 1, [-1], [1, 1], 1).verdict == "invalidInput"
    assert check(y, 1, [-1, -1], [1], 1).verdict == "invalidInput"
    assert check(y, 1, [-1, -1], [1, 1], 0).verdict == "invalidInput"


def test_malformed_shapes_and_nonfinite_data():
    for bad in (np.nan, np.inf, -np.inf):
        assert linear([[bad]], None, 0, [1]).verdict == "invalidInput"
        assert linear([[1]], [[bad]], 0, [1]).verdict == "invalidInput"
        assert linear([[1]], None, 0, [bad]).verdict == "invalidInput"
        assert linear([[1]], [[0]], 0, [1], [bad]).verdict == "invalidInput"
        assert check([[1]], 0, [0], [1], bad).verdict == "invalidInput"
        _rejects(lambda: construct([[bad]], 0))
        _rejects(lambda: _search([[bad, 0]]))
        _rejects(lambda: ratio(lambda i: i, lambda i: [1, bad][i], [0, 1], 0))
        _rejects(lambda: ratio(lambda i: bad, lambda i: 1, [0], 0))
    for f in ([], [[]], [[1], [0, 1]], [[1j]], [[2**53 + 1]], [[0.], [2**53 + 1]]):
        assert linear(f, None, 0, [1]).verdict == "invalidInput"


def test_exact_ratio_sign_and_domain_membership():
    out = ratio(lambda i: [1, 1 - 1e-14][i], lambda i: 3, [0, 1], 0)
    assert not out["certified"] and Fraction(out["min_parametric_value_exact"]) < 0
    assert ratio(lambda i: -38, lambda i: 12, [0], 0)["r0_exact"] == "-19/6"
    _rejects(lambda: ratio(lambda i: 1, lambda i: 0, [0], 0))
    _rejects(lambda: ratio(lambda i: i, lambda i: 1, [1], 0))


def test_strict_failure_is_local_to_the_proposed_weights():
    y = np.array([[0., 0.], [1., -1.]])
    out = _search(y, mode="strict", gap_oracle=lambda w: y[1] @ w)
    assert not out["certified"] and out["scope"] == "current_weights_only"
    assert linear(y, None, 0, [.75, .25]).gap == .5


def test_unproved_solver_failure_and_iteration_limit():
    y = [[0, 0], [-1, 0]]
    with patch("pareto_certificates.search._solve_master", side_effect=RuntimeError("test")):
        out = _search(y)
        assert out["reason"] == "master_solver_failure" and out["scope"] == "inconclusive"
    with patch("pareto_certificates.search._solve_master", return_value=(None, -1., True, "")):
        out = _search(y)
        assert out["reason"] == "unconfirmed_negative_master_margin"
    out = _search(y, max_iter=1)
    assert out["reason"] == "iteration_limit" and out["scope"] == "inconclusive"


def test_separator_consistency_and_tiny_violations():
    out = _search([[0, 0], [-1e-11, -1e-11]])
    assert not out["certified"] and not out["proposed"]
    y = [[0, 0], [1, 1]]
    out = search(lambda i: y[i], lambda w: 1, y[0])
    assert not out["certified"] and out["reason"] == "inconsistent_separator"
    out = _search(y, gap_oracle=lambda w: -1.)
    assert not out["certified"] and out["reason"] == "inconsistent_gap_oracle"


def test_distinguish_successful_calls_from_cuts_and_exact_refusal():
    yes = _search([[0, 0], [-1, 0]])
    assert not yes["certified"] and yes["proposed"]
    assert yes["separation_calls"] == yes["cuts_added"] + 1 == 2
    no = _search([[0, 0], [21, -59], [-26, 42]])
    assert no["reason"] == "finite_witness_refusal"
    assert no["separation_calls"] == no["cuts_added"] == len(no["witness_exact"]) == 2
    assert set(map(tuple, no["witness_exact"])) == {("21", "-59"), ("-26", "42")}


def test_exact_gaps_against_direct_rational_arithmetic():
    """Compare the scaled-integer code with independent unscaled fractions."""
    rng = np.random.default_rng(42)
    for _ in range(1200):
        n = int(rng.integers(2, 10))
        p, m = int(rng.integers(1, 6)), int(rng.integers(1, 6))
        y = rng.random((n, p))
        g = rng.random((n, m)) - .5
        g[0] = 0.
        w, mu = rng.dirichlet(np.ones(p)), rng.random(m)
        a, b = list(map(Fraction, w)), list(map(Fraction, mu))
        r, rho = y.min(axis=0) - 1., float(rng.random())
        linear_values, augmented_values = [], []
        for f, h in zip(y, g):
            obj = sum(v * Fraction(x) for v, x in zip(a, f)) / sum(a)
            penalty = sum(v * Fraction(x) for v, x in zip(b, h))
            linear_values.append(obj + penalty)
            z = [Fraction(x) - Fraction(ref) for x, ref in zip(f, r)]
            base = max(v * x for v, x in zip(a, z))
            augmented_values.append(base + Fraction(rho) * sum(z))
        for scores, out in ((linear_values, linear(y, g, 0, w, mu)),
                            (augmented_values, check(y, 0, r, w, rho))):
            gap = min(scores[1:]) - scores[0]
            assert gap == Fraction(out.data["gap_exact"])
            assert out.verdict.startswith("certified") == (gap >= 0)
