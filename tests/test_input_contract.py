# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Antonio Clim

"""Exact support, mask propagation and candidate membership regressions."""
from fractions import Fraction
from pathlib import Path
import sys

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from pareto_certificates import (
    certificate_search, certify_explicit_support, check_chebyshev_certificate,
    check_linear_certificate, parametric_certificate,
)


def test_fraction_components_use_unbounded_arithmetic():
    n = 2 ** 62 + 1
    x, y = [Fraction(np.int64(v), np.int64(1)) for v in (n, -n)]
    with np.errstate(over="raise"):
        bad = certify_explicit_support([[x, x], [y, y]], 0)
        good = certify_explicit_support([[x, x], [y, y]], 1)
    assert not bad["certified"] and bad["witness_indices"] == [1]
    assert good["claim"] == "pareto_efficient"
    assert good["gap_exact"] == str(2 * n)


def test_fraction_components_preserve_singleton_weights():
    # Subtracting these coordinates needs more than a signed 64-bit integer.
    n = 2 ** 62 + 1
    x = Fraction(np.int64(n), np.int64(3))
    y = Fraction(np.int64(-n), np.int64(3))
    image = [[x, y], [0, 0], [y, x]]
    for i in range(3):
        assert certify_explicit_support(image, i) == certify_explicit_support(
            [[Fraction(n, 3), Fraction(-n, 3)], [0, 0], [Fraction(-n, 3), Fraction(n, 3)]], i)


def test_nested_masks_are_rejected_before_array_conversion():
    row = np.ma.array([0, 0], mask=[True, False])
    image = [row, np.array([1, 1])]
    assert not np.ma.is_masked(image)
    with np.testing.assert_raises(ValueError):
        certify_explicit_support(image, 0)
    out = check_linear_certificate(image, None, 0, [.5, .5])
    assert out.verdict == "invalidInput"
    out = check_chebyshev_certificate(tuple(image), 0, [-1., -1.], [.5, .5], .1)
    assert out.verdict == "invalidInput"
    objects = np.array([[0, 0], [1, 1]], dtype=object)
    objects[1, 1] = np.ma.masked
    with np.testing.assert_raises(ValueError):
        certify_explicit_support(objects, 0)
    clean = [np.ma.array([0, 0], mask=False), np.array([1, 1])]
    assert certify_explicit_support(clean, 0)["certified"]
    assert check_linear_certificate(clean, None, 0, [.5, .5]).gap == 1


def test_nested_arrays_cannot_hide_unsafe_integers_or_masks():
    # A zero-dimensional array can be coerced to float inside a mixed row.
    # Rounding its first coordinate would hide strict dominance.
    y = [[np.array(2 ** 53 + 1), 0.], [2 ** 53, 0.]]
    out = check_linear_certificate(y, None, 0, [.5, .5])
    assert out.verdict == "invalidInput" and "safe binary64" in out.message
    out = check_chebyshev_certificate(y, 0, [0., -1.], [1., 1.], .1)
    assert out.verdict == "invalidInput" and "safe binary64" in out.message
    masked = np.ma.array([0], mask=True)
    for g, w, mu, active in (
        ([masked, [0]], [1], [1], [0]),
        ([[0], [0]], [np.ma.array(1., mask=True)], [1], [0]),
        ([[0], [0]], [1], [np.ma.array(1., mask=True)], [0]),
        ([[0], [0]], [1], [1], masked),
        ([[0], [0]], [1], [1], [np.ma.masked]),
    ):
        out = check_linear_certificate([[0], [1]], g, 0, w, mu, active)
        assert out.verdict == "invalidInput" and "masked" in out.message
    with np.testing.assert_raises(ValueError):
        certificate_search(lambda i: [1, 2], lambda w: 0, [np.ma.masked, 0])


def test_candidate_membership_cannot_round_a_decision_identifier():
    n = 2 ** 53
    for rival, target in (
        (float(n), n + 1),
        (np.int64(n + 1), np.float64(n)),
        (np.array([n + 1], dtype=np.uint64), np.array([float(n)])),
        ([0., n + 1], [0, float(n)]),
        (["0", 1], [0, 1]),
        (True, 1),
        (np.array([[1]]), np.array([1])),
    ):
        with np.testing.assert_raises(ValueError):
            parametric_certificate(lambda _: 1, lambda _: 1, [rival], target)
    for rival, target in (
        (np.int64(n + 1), n + 1),
        ([0., n + 1], (0, n + 1)),
        (np.array([1, .5]), [1, Fraction(1, 2)]),
        (np.str_("D"), "D"),
        (np.bool_(True), True),
    ):
        result = parametric_certificate(lambda _: 3, lambda _: 2, [rival], target)
        assert result["certified"] and result["r0_exact"] == "3/2"


def test_masked_decisions_cannot_establish_ratio_membership():
    clean, missing = [[1]], [np.ma.array([1], mask=True)]
    for candidates, target in (([clean], missing), ([missing], clean), ([clean, missing], clean)):
        with np.testing.assert_raises(ValueError):
            parametric_certificate(lambda _: 1, lambda _: 1, candidates, target)
