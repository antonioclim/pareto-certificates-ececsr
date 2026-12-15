# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Antonio Clim

"""Constructed boundary cases, separate from the benchmark instances.

The first two cases use the supplied numerical oracles. The singleton family
instead uses exact global separation at each proposed pair of binary weights.
"""
from collections import Counter
from fractions import Fraction as Q
from math import gcd

import numpy as np

from _common import __version__, save
from pareto_certificates import (
    certificate_search, certify_explicit_support, check_linear_certificate,
)
from pareto_certificates.instances import assignment_oracles, knapsack_oracles


def require(condition, message):
    if not condition:
        raise ArithmeticError(message)


def _rounding_case(name, data, oracles, decisions, expected_gap, endpoint):
    objective, separate = oracles
    image = [objective(x).tolist() for x in decisions]
    search = certificate_search(objective, separate, image[0])
    # Test the original equal-weight comparison, even if a different solver
    # breaks its numerical tie differently and continues the search.
    check = check_linear_certificate(image, None, 0, [0.5, 0.5])
    scores = [sum(map(Q, y)) / 2 for y in image]
    gap = min(scores[1:]) - scores[0]
    dominators = [i for i, y in enumerate(image)
                  if y != image[0] and all(a <= b for a, b in zip(y, image[0]))]
    require(dominators == [1] and gap == expected_gap, "unexpected model or rival")
    require(check.verdict == "notCertifiedByThisCertificate"
            and check.data["gap_exact"] == str(gap), "bad equal-weight comparison")
    require(search["certified"] is False and search["claim"] is None,
            "a numerical oracle cannot certify the decision")
    # Dominance does not exclude weak support at a zero objective weight.
    family = certify_explicit_support(image, 0)
    require(family["certified"] and family["claim"] == "weak_pareto"
            and family["lam_exact"] == endpoint, "incorrect endpoint claim")
    return dict(model=name, data=data, decisions=[x.tolist() for x in decisions],
                image=image, candidate=0, dominators=dominators,
                equal_weight_oracle=separate(np.array([0.5, 0.5])).tolist(),
                numerical_search=search, equal_weight_verdict=check.verdict,
                equal_weight_gap=str(gap), complete_image_support=family)


def rounding_cases():
    perm = np.array([0, 1])
    a = np.full((2, 2), 5.)
    b = a.copy()
    b[0, 1] = b[1, 0] = np.nextafter(5., 0.)
    data = dict(C1=a.tolist(), C2=b.tolist(), aggregate=(0.5 * a + 0.5 * b).tolist())
    assignment = _rounding_case("assignment", data, assignment_oracles(a, b),
                                [perm, 1 - perm], Q(-1, 2**50), ["1", "0"])
    z = 2**52
    u, v, w = np.array([z, z + 1]), np.array([z, z]), np.array([1, 1])
    data = dict(v1=u.tolist(), v2=v.tolist(), w=w.tolist(), capacity=1,
                aggregate=(0.5 * u + 0.5 * v).tolist())
    knapsack = _rounding_case("knapsack", data, knapsack_oracles(u, v, w, 1),
                              [1 - perm, perm, 0 * perm], Q(-1, 2), ["0", "1"])
    return [assignment, knapsack]


def exact_separation(image, candidate):
    """Minimise on all supplied rows, breaking ties by row order."""
    trace = []

    def separate(lam):
        weights = list(map(Q, lam.tolist()))
        scores = [sum(w * v for w, v in zip(weights, y)) for y in image]
        rival = scores.index(min(scores))
        trace.append(dict(weights=lam.tolist(), row=rival,
                          residual_exact=str(scores[rival] - scores[candidate])))
        return rival

    answer = certificate_search(image.__getitem__, separate, image[candidate],
                                p=len(image[candidate]))
    require(answer["certified"] is False and answer["claim"] is None,
            "a numerical search alone cannot certify support")
    return dict(image=image, candidate=candidate, search=answer, trace=trace)


def singleton_family():
    cases = []
    for m in range(1, 21):
        for n in range(1, 21):
            if gcd(m, n) != 1:
                continue
            image = [[0, 2*m], [n, m], [2*n, 0]]
            # The two rivals impose opposite inequalities on m - (m+n)t.
            t = Q(m, m+n)
            exact = certify_explicit_support(image, 1)
            require(exact["certified"] and exact["claim"] == "pareto_efficient"
                    and exact["interval_exact"] == [str(t)] * 2
                    and exact["lam_exact"] == [str(t), str(1-t)],
                    "wrong exact singleton certificate")
            run = exact_separation(image, 1)
            search = run["search"]
            u, v = map(Q, search["lam"])
            last = u / (u + v)
            require(search["reason"] != "finite_witness_refusal", "false refusal")
            if search["proposed"]:
                require(last == t and search["conditional_claim"] == "pareto_efficient",
                        "incorrect conditional proposal")
            cases.append(dict(m=m, n=n, t_exact=str(t), last_t=str(last),
                              raw_pair=search["lam"],
                              calls=len(run["trace"]), reason=search["reason"]))
            if (m, n) == (1, 2):
                example = dict(**run, complete_image_support=exact)
    require(len({x["t_exact"] for x in cases}) == 255, "incomplete singleton family")
    return dict(distinct_supports=len(cases), exact_confirmations=len(cases),
                numerical_counts=dict(Counter(x["reason"] for x in cases)),
                one_third=example, cases=cases)


def three_objectives():
    # The maximum of min_i(-lambda_i) on the simplex is -1/3.
    result = exact_separation([[0, 0, 0], [-1, 0, 0], [0, -1, 0], [0, 0, -1]], 0)
    require(not result["search"]["proposed"], "impossible proposal")
    return dict(**result, analytical_master_margin="-1/3")


def main():
    report = dict(kit_version=__version__, rounding_cases=rounding_cases(),
                  singleton_family=singleton_family(), three_objectives=three_objectives())
    print("Constructed singleton cases:", report["singleton_family"]["numerical_counts"])
    save("diagnostics.json", report)


if __name__ == "__main__":
    main()
