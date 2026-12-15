# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Antonio Clim

"""Regression tests for the synthetic ten-lot award."""
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from procurement import run


def test_procurement_domain_and_multiplier():
    example = run()
    assert example["K0"] == ["A", "B", "D", "E"]
    assert example["direct_and_linear_on_K0"]["E"]["dominators"] == ["A"]
    scores = example["A_domain_comparison"]
    assert scores["K0_mu_0"]["minimisers"] == ["A"]
    assert scores["K0_mu_0"]["gap"] == "1"
    assert scores["V_mu_0"]["minimisers"] == ["C"]
    assert scores["V_mu_0"]["gap"] == "-3/2"
    assert scores["V_mu_3/4"]["minimisers"] == ["A", "C"]
    assert scores["V_mu_3/4"]["verdict"] == "certifiedParetoEfficient"
    assert scores["V_mu_3/4"]["scores"] == {
        "A": "15/2", "B": "31/4", "C": "15/2", "D": "33/4", "E": "31/4"}


def test_procurement_weight_comparison():
    example = run()
    b = example["direct_and_linear_on_K0"]["B"]
    assert b["rivals_compared"] == 3 and b["efficient"]
    assert b["price_weight_interval"] == {"lower": "0", "upper": "2/5", "supported": True}
    trace = example["B_on_K0"]
    assert trace["given_weight_solves"] == 1
    assert trace["given_weight"] == {"weights": ["1/4", "3/4"], "winner": "B"}
    assert trace["search_calls"] == 2
    assert trace["search_trace"] == [{"weights": ["1/2", "1/2"], "winner": "A"},
                                     {"weights": ["0", "1"], "winner": "B"}]


def test_procurement_unsupported_bid():
    example = run()
    d = example["direct_and_linear_on_K0"]["D"]
    assert d["efficient"]
    assert d["price_weight_interval"] == {"lower": "3/5", "upper": "1/5", "supported": False}
    proof = example["D_on_K0"]
    assert proof["search_calls"] == 2
    assert proof["search_reason"] == "finite_witness_refusal"
    assert proof["r"] == [9, 0] and proof["w"] == ["4/9", "5/9"]
    assert proof["delta"] == "5/9" and proof["Delta0"] == 3
    assert proof["rho"] == "5/54" and proof["gap"] == "5/18"
    assert proof["verdict"] == "certifiedParetoEfficient"


def test_procurement_full_catalogue_interval_and_strict_interior():
    a = run()["A_domain_comparison"]
    assert a["V_without_multipliers"]["supported"] is False
    bounds = a["V_mu_interval"]
    assert (bounds["lower_inclusive"], bounds["upper_inclusive"]) == ("3/4", "1")
    assert bounds["rival_minus_A_affine_in_mu"] == {
        "B": {"intercept": "1", "slope": -1},
        "C": {"intercept": "-3/2", "slope": 2},
        "D": {"intercept": "3/2", "slope": -1},
        "E": {"intercept": "1", "slope": -1},
    }
    assert a["V_mu_7/8"]["gap"] == "1/8"
    assert a["V_mu_7/8"]["minimisers"] == ["A"]
    assert a["V_mu_1"]["gap"] == "0"
    assert a["V_mu_1"]["minimisers"] == ["A", "B", "E"]


def test_procurement_B_strict_gap_needs_separate_verification():
    b = run()["B_on_K0"]
    assert b["proposed"] is True and b["certified"] is False
    assert b["search_claim"] is None and b["conditional_claim"] == "weak_pareto"
    assert b["verified_on_K0"] == {
        "gap_days": "3", "days": {"A": 5, "B": 1, "D": 4, "E": 6},
        "verdict": "certifiedParetoEfficient",
    }


def test_procurement_recoding_preserves_duplicated_decisions():
    coding = run()["coding_and_capacity"]
    assert coding["original_front"] == ["A", "B", "D"]
    assert coding["mean_thresholds"] == ["12750", "4"]
    assert coding["coded_bids"] == {
        "A": [0, 1], "B": [1, 0], "D": [1, 1], "E": [0, 1],
    }
    assert coding["coded_front"] == ["A", "B", "E"]
    assert coding["C_capacity_10_original_scales"] == {
        "eligible": ["A", "B", "C", "D", "E"], "front": ["B", "C"],
    }


def test_procurement_delay_price_and_budget_are_distinct_rules():
    rules = run()["D_purchasing_rules"]
    assert rules["D_vs_A_minimum_v"] == "4000"
    assert rules["D_vs_B_maximum_v"] == "2000/3"
    assert rules["minimum_D_excess_EUR"] == "2500"
    assert rules["minimising_v_EUR_per_day"] == "1500"
    assert rules["costs_at_switch_EUR"] == {
        "A": "17500", "B": "17500", "D": "20000", "E": "20000",
    }
    assert rules["crossings_and_samples_EUR_per_day"]["1500"] == ["A", "B"]
    assert [(r["from_EUR_inclusive"], r["to_EUR_exclusive"], r["fastest"])
            for r in rules["hard_budget_minimise_days"]] == [
        (0, 10000, []), (10000, 11000, ["A"]), (11000, 14000, ["A"]),
        (14000, 16000, ["D"]), (16000, None, ["B"]),
    ]


def test_strictly_increasing_scale_restores_support_only():
    output = run()
    case = output["strictly_increasing_scale"]
    assert case["efficient_bids"] == output["coding_and_capacity"]["original_front"]
    assert case["price_in_thousands_plus_1.5_times_score"] == {"A":"35/2","B":"35/2","D":"17","E":"20"}
    assert case["unique_minimum"] == "D"
    assert not output["direct_and_linear_on_K0"]["D"]["price_weight_interval"]["supported"]
