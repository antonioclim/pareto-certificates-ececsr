# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Antonio Clim

"""Regression checks for the constructed numerical diagnostics."""
from fractions import Fraction
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "src"), str(ROOT / "experiments")]

from exp_diagnostics import rounding_cases, singleton_family, three_objectives


def test_rejected_proposal_can_have_weak_endpoint_support():
    for row in rounding_cases():
        assert row["equal_weight_gap"] in {"-1/1125899906842624", "-1/2"}
        assert row["dominators"] == [1]
        assert row["equal_weight_verdict"] == "notCertifiedByThisCertificate"
        assert not row["numerical_search"]["certified"]
        support = row["complete_image_support"]
        assert support["claim"] == "weak_pareto" and support["gap_exact"] == "0"
        weights = list(map(Fraction, support["lam_exact"]))
        assert sorted(weights) == [0, 1]
        scores = [sum(w * Fraction(v) for w, v in zip(weights, y)) for y in row["image"]]
        assert scores[0] == scores[1] == min(scores)


def test_singleton_trace_and_constructed_family():
    family = singleton_family()
    assert family["exact_confirmations"] == 255 == sum(family["numerical_counts"].values())
    assert all(c["reason"] != "finite_witness_refusal" for c in family["cases"])
    for c in family["cases"]:
        expected = Fraction(c["m"], c["m"] + c["n"])
        assert Fraction(c["t_exact"]) == expected
        if c["reason"] == "candidate_by_separation":
            assert Fraction(c["last_t"]) == expected
    run = family["one_third"]
    assert run["complete_image_support"]["lam_exact"] == ["1/3", "2/3"]
    assert len(run["trace"]) == run["search"]["separation_calls"]
    for step in run["trace"]:
        u, v = map(Fraction, step["weights"])
        assert Fraction(step["residual_exact"]) == -abs(2*u - v)


def test_negative_three_dimensional_margin_is_not_an_exact_refusal():
    report = three_objectives()
    assert report["analytical_master_margin"] == "-1/3"
    assert report["search"]["scope"] == "inconclusive"
    assert not report["search"]["proposed"] and not report["search"]["certified"]
