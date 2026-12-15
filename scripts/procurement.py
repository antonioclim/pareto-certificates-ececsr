#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Antonio Clim

"""Synthetic award of a ten-lot contract to one supplier.

All bids quote a total price and a delivery time for the contract. Capacity
is checked separately. Numerical weights apply to thousands of euros and
days in the stated units. They describe a supporting trade-off, not an
estimate of a buyer's preferences. The counterfactuals change one
assumption at a time: measurement scale or eligibility. The alternative
purchasing rules use the original eligible bids and original measurements.
"""
from __future__ import annotations

import argparse
from fractions import Fraction as Q
from itertools import combinations
import json
from math import isclose
from pathlib import Path
import sys

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from pareto_certificates import (
    __version__, certificate_search, check_chebyshev_certificate, check_linear_certificate,
    chebyshev_certificate, pareto_status,
)
from pareto_certificates.core import nondominated_indices

# (total quoted price in EUR thousands, delivery time in days, lots available)
BIDS = {"A": (10, 5, 10), "B": (16, 1, 11), "C": (8, 4, 8),
        "D": (14, 4, 11), "E": (11, 6, 11)}
REQUIRED = 10
SEARCH_TOL = 1e-9
CROSS_CHECK_TOL = 1e-12


def require(condition, label):
    if not condition:
        raise ArithmeticError(f"Procurement cross-check failed: {label}")


def support_bounds(candidate, names):
    """Intersect t*d_price + (1-t)*d_days >= 0 over rivals, 0 <= t <= 1."""
    lo, hi = Q(0), Q(1)
    x, y = BIDS[candidate][:2]
    for name in names:
        a, b = BIDS[name][:2]
        slope = (a - x) - (b - y)
        if slope > 0:
            lo = max(lo, Q(y - b, slope))
        elif slope < 0:
            hi = min(hi, Q(y - b, slope))
        elif b < y:
            return {"supported": False, "better_at_all_weights": name}
    return {"lower": str(lo), "upper": str(hi), "supported": lo <= hi}


def equal_weight_multipliers(residual):
    """Solve L(k) - L(A) >= 0 for each bid k on V, with mu >= 0."""
    require(residual["A"] == 0, "A must be active")
    lower, upper = Q(0), None
    bounds = {}
    for k, g in residual.items():
        if k == "A":
            continue
        intercept = Q(sum(BIDS[k][:2]) - sum(BIDS["A"][:2]), 2)
        if g > 0:
            lower = max(lower, -intercept / g)
        elif g < 0:
            bound = -intercept / g
            upper = bound if upper is None else min(upper, bound)
        else:
            require(intercept >= 0, f"unsatisfiable multiplier constraint at {k}")
        bounds[k] = {"intercept": str(intercept), "slope": g}
    require((lower, upper) == (Q(3, 4), Q(1)), "full-domain multiplier interval")
    return {"lower_inclusive": str(lower), "upper_inclusive": str(upper),
            "rival_minus_A_affine_in_mu": bounds}


def bid_front(rows):
    """Compare every pair directly, retaining distinct bids with equal images."""
    names = list(rows)
    front = [k for k, (p, t) in rows.items()
             if not any(a <= p and b <= t and (a < p or b < t)
                        for a, b in rows.values())]
    indices = nondominated_indices(np.asarray(list(rows.values()), dtype=int))
    require(front == [names[j] for j in indices], "all efficient bids including ties")
    return front


def coding_and_capacity(eligible):
    """Adapt the two-class rule of Bărbulescu et al. (2024, p. 18).

    The application to these bids and the supplier capacity scenario are
    synthetic examples constructed here. The recoding is never combined
    with the capacity change.
    """
    all_rows = {k: (1000 * p, t) for k, (p, t, _) in BIDS.items()}
    rows = {k: all_rows[k] for k in eligible}
    means = [Q(sum(values), len(rows)) for values in zip(*rows.values())]
    coded = {k: [int(x >= mean) for x, mean in zip(point, means)]
             for k, point in rows.items()}
    revised = {k: point for k, point in all_rows.items()
               if (10 if k == "C" else BIDS[k][2]) >= REQUIRED}
    initial, recoded, changed = map(bid_front, (rows, coded, revised))
    require(means == [12750, 4] and coded["D"] == [1, 1], "mean boundary")
    require(initial == ["A", "B", "D"] and recoded == ["A", "B", "E"]
            and changed == ["B", "C"], "separate scenario frontiers")
    return {
        "units": ["EUR", "days"], "minimise_both": True,
        "original_front": initial,
        "mean_thresholds": list(map(str, means)),
        "rule": "0 below the eligible mean, 1 at or above the mean",
        "coded_bids": coded, "coded_front": recoded,
        "C_capacity_10_original_scales": {
            "eligible": list(revised), "front": changed,
        },
    }


def purchasing_rules(eligible):
    """Reconstruct the lower envelope of prices plus a common cost per day."""
    price = {k: 1000 * BIDS[k][0] for k in eligible}
    days = {k: BIDS[k][1] for k in eligible}

    def best(scores):
        if not scores:
            return []
        minimum = min(scores.values())
        return [k for k, value in scores.items() if value == minimum]

    def costs(v):
        return {k: price[k] + v * days[k] for k in eligible}

    def crossing(i, j):
        return Q(price[j] - price[i], days[i] - days[j])

    # Between consecutive intersections the order is fixed. Check all
    # endpoints, an interior point of every bounded interval and the last ray.
    cuts = {Q(0)}
    for i, j in combinations(eligible, 2):
        if days[i] != days[j]:
            v = crossing(i, j)
            if v >= 0:
                cuts.add(v)
    cuts = sorted(cuts)
    samples = sorted(cuts + [(u + v) / 2 for u, v in zip(cuts, cuts[1:])]
                     + [cuts[-1] + 1])
    switch = crossing("A", "B")
    winners = {str(v): best(costs(v)) for v in samples}
    require(all(winners[str(v)] == (["A"] if v < switch else
                                    ["B"] if v > switch else ["A", "B"])
                for v in samples), "lower envelope")
    require(best(days) == ["B"], "time-only endpoint")
    # D's excess above the envelope is affine on each interval and
    # strictly increasing after the last crossing.
    require(days["D"] > days["B"], "last-ray slope")
    excess, rate = min((costs(v)["D"] - min(costs(v).values()), v) for v in cuts)
    # Point on the A-B segment at D's delivery time. No split award is allowed.
    share=Q(days["D"]-days["B"],days["A"]-days["B"])
    benchmark=share*price["A"]+(1-share)*price["B"]
    require(share==Q(3,4) and benchmark==price["D"]-excess,"convex comparison")
    require((excess, rate, switch) == (2500, 1500, 1500), "minimum excess")
    # Under a hard budget, eligibility is constant until the next price.
    thresholds = sorted({0, *price.values()})
    budgets = [{"from_EUR_inclusive": limit,
                "to_EUR_exclusive": thresholds[j+1] if j+1 < len(thresholds) else None,
                "fastest": best({k: days[k] for k in eligible if price[k] <= limit})}
               for j, limit in enumerate(thresholds)]
    require([b for b in budgets if "D" in b["fastest"]] == [
        {"from_EUR_inclusive": 14000, "to_EUR_exclusive": 16000, "fastest": ["D"]}
    ], "hard-budget interval")
    return {
        "linear_rule": "Minimise price in EUR plus v times days, v >= 0",
        "D_vs_A_minimum_v": str(crossing("A", "D")),
        "D_vs_B_maximum_v": str(crossing("B", "D")),
        "crossings_and_samples_EUR_per_day": winners,
        "geometric_benchmark": {"A_share": str(share), "B_share": str(1-share),
                                 "days": days["D"], "price_EUR": int(benchmark), "admissible_award": False},
        "minimum_D_excess_EUR": str(excess), "minimising_v_EUR_per_day": str(rate),
        "costs_at_switch_EUR": {k: str(v) for k, v in costs(switch).items()},
        "hard_budget_minimise_days": budgets,
    }


def run():
    catalogue = list(BIDS)
    residual = {n: REQUIRED - BIDS[n][2] for n in catalogue}
    eligible = [n for n in catalogue if residual[n] <= 0]
    F = np.array([BIDS[n][:2] for n in catalogue], dtype=int)
    G = np.array([[residual[n]] for n in catalogue], dtype=int)
    Y = np.array([BIDS[n][:2] for n in eligible], dtype=int)
    result = {
        "kit_version": __version__,
        "case": "Synthetic single-supplier procurement",
        "verification": {
            "search_tolerance": SEARCH_TOL,
            "exact_calculation": "Integer bids and rational scalarisations",
            "Chebyshev_parameter_cross_check_absolute_tolerance": CROSS_CHECK_TOL,
            "tie_break": "First eligible bid in catalogue order",
        },
        "objectives_minimised": ["contract price (EUR thousands)", "delivery (days)"],
        "capacity_rule": "g = 10 - available lots <= 0",
        "V": {n: {"price": x, "days": y, "lots": z, "g": residual[n]}
              for n, (x, y, z) in BIDS.items()},
        "K0": eligible,
        "direct_and_linear_on_K0": {},
    }
    for i, n in enumerate(eligible):
        x, y = BIDS[n][:2]
        rivals = [k for k in eligible if k != n]
        better = [k for k in rivals if BIDS[k][0] <= x and BIDS[k][1] <= y
                  and BIDS[k][:2] != (x, y)]
        _, efficient, _, dominators = pareto_status(Y, Y[i])
        require(efficient == (not better) and [eligible[j] for j in dominators] == better,
                f"direct dominance at {n}")
        result["direct_and_linear_on_K0"][n] = {
            "rivals_compared": len(rivals), "dominators": better,
            "efficient": bool(efficient), "price_weight_interval": support_bounds(n, eligible),
        }

    # Compare identical objective weights on two different domains.
    case_a = {"weights": ["1/2", "1/2"],
              "V_mu_interval": equal_weight_multipliers(residual),
              "V_without_multipliers": support_bounds("A", catalogue)}
    require(not case_a["V_without_multipliers"]["supported"], "C defeats A on V")
    for domain, mu in (("K0", Q(0)), ("V", Q(0)), ("V", Q(3, 4)),
                       ("V", Q(7, 8)), ("V", Q(1))):
        names = eligible if domain == "K0" else catalogue
        scores = {n: Q(sum(BIDS[n][:2]), 2) + mu * residual[n] for n in names}
        gap = min(v for n, v in scores.items() if n != "A") - scores["A"]
        if domain == "K0":
            check = check_linear_certificate(Y, None, names.index("A"), [.5, .5])
        else:
            check = check_linear_certificate(F, G, names.index("A"), [.5, .5],
                                             mu=[float(mu)], active=[0])
        require(check.verdict.startswith("certified") == (gap >= 0), f"A on {domain}, mu={mu}")
        require(check.data["gap_exact"] == str(gap), "A scalar gap")
        case_a[f"{domain}_mu_{mu}"] = {
            "scores": {n: str(v) for n, v in scores.items()},
            "minimisers": [n for n in names if scores[n] == min(scores.values())],
            "gap": str(gap), "verdict": check.verdict,
        }
    result["A_domain_comparison"] = case_a

    # For B, count solves of the full four-row scalar problem. A master LP
    # and direct dominance comparisons are different kinds of operation.
    trace = []

    def separate(weights):
        a, b = map(lambda z: Q(float(z)), weights)
        scores = [a * BIDS[k][0] + b * BIDS[k][1] for k in eligible]
        j = scores.index(min(scores))  # input order breaks ties
        trace.append({"weights": [str(a), str(b)], "winner": eligible[j]})
        return j

    ib = eligible.index("B")
    winner = separate([.25, .75])
    known, = trace
    known_calls = len(trace)
    trace.clear()
    require(winner == ib, "known supporting weight")
    search_b = certificate_search(lambda j: Y[j], separate, Y[ib], mode="weak", tol=SEARCH_TOL)
    require(search_b["proposed"] and not search_b["certified"]
            and search_b["claim"] is None and search_b["conditional_claim"] == "weak_pareto"
            and search_b["iters"] == len(trace) and search_b["lam"] == [0, 1], "B search")
    # The zero price weight alone permits ties. Check strictness independently.
    checked_b = check_linear_certificate(Y, None, ib, search_b["lam"])
    days = {k: BIDS[k][1] for k in eligible}
    gap_days = min(t for k, t in days.items() if k != "B") - days["B"]
    require(checked_b.verdict == "certifiedParetoEfficient" and gap_days == 3
            and checked_b.data["gap_exact"] == str(gap_days), "B strict support")
    result["B_on_K0"] = {"given_weight": known, "given_weight_solves": known_calls,
                         "search_calls": len(trace), "search_trace": trace.copy(),
                         "search_claim": search_b["claim"],
                         "proposed": search_b["proposed"], "certified": search_b["certified"],
                         "conditional_claim": search_b["conditional_claim"],
                         "verified_on_K0": {"gap_days": str(gap_days), "days": days,
                                            "verdict": checked_b.verdict}}
    trace.clear()

    # D is efficient but no normalised non-negative weight supports it.
    i = eligible.index("D")
    refusal = certificate_search(lambda j: Y[j], separate, Y[i], mode="weak", tol=SEARCH_TOL)
    require(not refusal["certified"] and not refusal["proposed"]
            and refusal["reason"] == "finite_witness_refusal"
            and not support_bounds("D", eligible)["supported"],
            "D support refusal")
    r, w, rho, delta, bound, _ = chebyshev_certificate(Y, i)
    check = check_chebyshev_certificate(Y, i, r, w, rho)
    require(check.verdict == "certifiedParetoEfficient", "D Chebyshev check")
    # Independent exact construction on the full feasible image.
    u = [min(BIDS[k][j] for k in eligible) - 1 for j in (0, 1)]
    diff = {k: [BIDS[k][j] - u[j] for j in (0, 1)] for k in eligible}
    inv = [Q(1, v) for v in diff["D"]]
    weights = [q / sum(inv) for q in inv]
    base = {k: max(a * b for a, b in zip(weights, ds)) for k, ds in diff.items()}
    rivals = [k for k in eligible if k != "D"]
    d = min(base[k] - base["D"] for k in rivals)
    spread = max(abs(sum(diff[k]) - sum(diff["D"])) for k in rivals)
    aug = d / (2 * spread)
    values = {k: base[k] + aug * sum(diff[k]) for k in eligible}
    gap = min(values[k] - values["D"] for k in rivals)
    expected = [*u, *weights, aug, d, spread, gap]
    observed = [*r, *w, rho, delta, bound, check.gap]
    require(all(isclose(x, float(q), rel_tol=0, abs_tol=CROSS_CHECK_TOL)
                for x, q in zip(observed, expected)), "D exact witness")
    result["D_on_K0"] = {
        "search_calls": len(trace), "search_trace": trace, "search_reason": refusal["reason"],
        "r": u, "w": list(map(str, weights)), "delta": str(d), "Delta0": spread,
        "rho": str(aug), "scores": {k: str(v) for k, v in values.items()},
        "gap": str(gap), "verdict": check.verdict,
    }
    result["coding_and_capacity"] = coding_and_capacity(eligible)
    # This third comparison changes the disutility scale alone. The values
    # are delay scores at the observed times and are not days.
    delay = {1: 1, 4: 2, 5: 5, 6: 6}
    scored = {k: (BIDS[k][0], delay[BIDS[k][1]]) for k in eligible}
    total = {k: Q(p) + Q(3, 2) * s for k, (p, s) in scored.items()}
    require(bid_front(scored) == ["A", "B", "D"] and
            min(total[k] - total["D"] for k in eligible if k != "D") == Q(1, 2),
            "strictly increasing delay scale")
    result["strictly_increasing_scale"] = {
        "days_to_score": {str(k): v for k, v in delay.items()},
        "price_in_thousands_plus_1.5_times_score": {k: str(v) for k,v in total.items()},
        "efficient_bids": bid_front(scored), "unique_minimum": "D"
    }
    result["D_purchasing_rules"] = purchasing_rules(eligible)
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, help="write JSON here instead of stdout")
    args = parser.parse_args()
    data = json.dumps(run(), sort_keys=True, indent=2, allow_nan=False) + "\n"
    if args.out:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(data, encoding="utf-8", newline="\n")
    else:
        sys.stdout.write(data)


if __name__ == "__main__":
    main()
