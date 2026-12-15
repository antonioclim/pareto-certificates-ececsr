# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Antonio Clim

"""Recheck every nondominated image in the three small knapsack instances.

The subset enumeration, objective sums and full-image score comparisons use
Python integers. Only the instance generator and numerical search are shared
with the primary experiment. No reference results are read.
"""
from fractions import Fraction as Q
from itertools import combinations

import numpy as np

from _common import __version__, domain, save
from pareto_certificates import certificate_search, certify_explicit_support
from pareto_certificates.instances import bi_knapsack, knapsack_oracles


def require(condition, message):
    if not condition:
        raise ValueError(message)


def enumerate_images(data):
    """Enumerate by cardinality and retain the first lexicographic preimage."""
    v1, v2, w, cap = data
    u, v, mass = [list(map(int, a)) for a in (v1, v2, w)]
    n = len(w)
    first, count = {}, 0
    for size in range(n + 1):
        for subset in combinations(range(n), size):
            if sum(mass[i] for i in subset) > cap:
                continue
            count += 1
            point = (-sum(u[i] for i in subset), -sum(v[i] for i in subset))
            # The first item is the most significant bit.
            code = sum(1 << (n - 1 - i) for i in subset)
            if point not in first or code < first[point]:
                first[point] = code
    images = sorted(first)
    # Scan by the second criterion, reversing the primary experiment's order.
    frontier, best = [], None
    for point in sorted(images, key=lambda a: (a[1], a[0])):
        if best is None or point[0] < best:
            frontier.append(point)
            best = point[0]
    representatives = {p: [int(bit) for bit in format(first[p], f"0{n}b")]
                       for p in sorted(frontier)}
    return images, count, representatives


def bounds(images, point):
    """Intersect all first-weight inequalities using integral differences."""
    lo, hi = Q(0), Q(1)
    for x, y in images:
        a, b = x - point[0], y - point[1]
        if a == b and a < 0:
            return Q(1), Q(0)
        if a > b:
            lo = max(lo, Q(-b, a - b))
        elif a < b:
            hi = min(hi, Q(-b, a - b))
    return lo, hi


def margins(images, point, reference):
    """Exact ideal weights and augmentation, with no binary rounding."""
    r, s = reference
    a, b = point[0] - r, point[1] - s
    den = a + b
    require(a > 0 and b > 0 and len(images) > 1, "invalid reference or image size")
    # Weights (b, a) / (a + b) make both base coordinates equal to ab/(a+b).
    scaled = [(max((x - r) * b, (y - s) * a) - a * b, x + y - sum(point))
              for x, y in images if (x, y) != point]
    base = Q(min(d for d, _ in scaled), den)
    delta0 = max(abs(change) for _, change in scaled)
    rho = base / (2 * delta0) if delta0 else Q(1)
    augmented = min(Q(d, den) + rho * change for d, change in scaled)
    require(base > 0 and augmented >= base - rho * delta0 > 0, "non-strict comparison")
    return dict(weights=[str(Q(b, den)), str(Q(a, den))], base_gap=str(base),
                Delta0=delta0, rho=str(rho), augmented_gap=str(augmented))


def checked_search(data, images, point, lo, hi):
    F, solve = knapsack_oracles(*data)
    v1, v2, w, cap = data
    trace, answers = [], []

    def separate(lam):
        x = solve(lam)
        require(len(x) == len(w) and all(t in (0, 1) for t in x), "invalid decision")
        chosen = [i for i, t in enumerate(x) if t]
        require(sum(int(w[i]) for i in chosen) <= cap, "infeasible separator")
        y = tuple(-sum(int(v[i]) for i in chosen) for v in (v1, v2))
        require(tuple(F(x)) == y and y in images, "wrong separator objectives")
        a, b = map(Q, lam.tolist())
        require(a >= 0 and b >= 0 and a + b > 0, "invalid proposal")
        t = a / (a + b)
        u, v = t.numerator, t.denominator - t.numerator
        minimum = min(u * i + v * j for i, j in images)
        require(u * y[0] + v * y[1] == minimum, "non-global separator")
        answers.append(y)
        trace.append(dict(lam=lam.tolist(), t_exact=str(t), x=x.tolist(),
                          image=list(y), minimum_exact=str(Q(minimum, t.denominator))))
        return x

    out = certificate_search(F, separate, np.array(point))
    require(len(trace) == out["separation_calls"] and not out["certified"]
            and out["claim"] is None, "invalid search record")
    if lo <= hi:
        t = Q(trace[-1]["t_exact"])
        require(out["proposed"] and lo <= t <= hi and out["lam"] == trace[-1]["lam"],
                "unsupported proposal")
    else:
        left, right = bounds(answers, point)
        require(not out["proposed"] and out["reason"] == "finite_witness_refusal"
                and left > right and len(trace) == out["cuts_added"] == 2,
                "invalid two-cut refusal")
        expected = [[str(x - point[0]), str(y - point[1])] for x, y in answers]
        require(out["witness_exact"] == expected, "mismatched refusal witness")
    return dict(**out, trace=trace)


def check_seed(seed):
    data = bi_knapsack(14, seed)
    images, feasible, representatives = enumerate_images(data)
    reference = [min(z) - 1 for z in zip(*images)]
    rows, refusals = [], 0
    for point, x0 in representatives.items():
        dominators = sum(x <= point[0] and y <= point[1] and (x, y) != point
                         for x, y in images)
        require(dominators == 0, "dominated point on frontier")
        lo, hi = bounds(images, point)
        explicit = certify_explicit_support(images, images.index(point))
        require(explicit["certified"] == (lo <= hi)
                and explicit["bounds_exact"] == [str(lo), str(hi)],
                "explicit support disagreement")
        if lo <= hi:
            a, b = map(Q, explicit["lam_exact"])
            require(a + b == 1 and lo <= a <= hi, "invalid exact weight")
            require(tuple(map(Q, explicit["interval_exact"])) == (lo, hi),
                    "support interval disagreement")
            u, v = a.numerator, a.denominator - a.numerator
            gap = min(u * (x - point[0]) + v * (y - point[1])
                      for x, y in images if (x, y) != point)
            require(gap > 0 and explicit["gap_exact"] == str(Q(gap, a.denominator))
                    and explicit["claim"] == "pareto_efficient", "invalid strict support")
        else:
            witness = [images[j] for j in explicit["witness_indices"]]
            left, right = bounds(witness, point)
            require(len(witness) == 2 and left > right, "invalid explicit refusal")
            refusals += 1
        search = checked_search(data, images, point, lo, hi)
        rows.append(dict(point=list(point), x0=x0, direct_dominators=dominators,
                         lower=str(lo), upper=str(hi), supported=lo <= hi,
                         in_primary_linear_sample=lo > hi and refusals <= 2,
                         explicit=explicit, search=search,
                         chebyshev=margins(images, point, reference)))
    return dict(seed=seed, domain=domain("knapsack", seed, *data),
                feasible=feasible, distinct_images=len(images), nondominated=len(rows),
                supported=len(rows) - refusals, refusals=refusals,
                exact_calls=sum(r["search"]["separation_calls"] for r in rows),
                reference=reference, rows=rows)


def evaluate():
    instances = [check_seed(seed) for seed in (3, 4, 5)]
    rows = [r for s in instances for r in s["rows"]]
    primary = [r for r in rows if r["in_primary_linear_sample"]]
    summary = dict(nondominated=len(rows), supported=sum(r["supported"] for r in rows),
                   refusals=sum(s["refusals"] for s in instances),
                   primary_refusals=len(primary),
                   extra_refusals=sum(not r["supported"] and not r["in_primary_linear_sample"]
                                      for r in rows),
                   exact_calls=sum(s["exact_calls"] for s in instances),
                   overlapping_calls=sum(r["search"]["separation_calls"] for r in primary),
                   base_strict=sum(Q(r["chebyshev"]["base_gap"]) > 0 for r in rows),
                   augmented_strict=sum(Q(r["chebyshev"]["augmented_gap"]) > 0 for r in rows),
                   weak_proposals=sum(r["search"]["conditional_claim"] == "weak_pareto" for r in rows),
                   strong_proposals=sum(r["search"]["conditional_claim"] == "pareto_efficient" for r in rows))
    return dict(kit_version=__version__, summary=summary, instances=instances)


if __name__ == "__main__":
    report = evaluate()
    print("All small frontiers", report["summary"])
    save("fronts.json", report)
