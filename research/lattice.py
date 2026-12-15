# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Antonio Clim

"""Enumerate whole price vectors and intersect cost lines on a unit price lattice.
The exhaustive search uses neither the profile nor the convex combinations.
"""
from collections import Counter
from fractions import Fraction as Q
from itertools import product, combinations_with_replacement, combinations
import json
from math import ceil, floor
import sys
from records import ROOT, require
sys.path.insert(0, str(ROOT / 'src'))
from pareto_certificates.price_profile import build_profile


def kernels(selected, peers):
    """Extreme convex averages. Return (obstruction height, largest price in support)."""
    p, d = selected
    data = [(Q(p - a, 2), Q(a)) for a, b in peers if b <= d and a < p]
    for j, k in combinations(peers, 2):
        (a, b), (u, w) = sorted((j, k), key=lambda x: x[1])
        if b < d < w:
            avg = Q(a * (w - d) + u * (d - b), w - b)
            if avg < p:
                data.append(((p - avg) / 2, Q(max(a, u))))
    return tuple(data)


def tick_brute(bids, i, c):
    """Integer price vectors, rescored at 0 and all nonnegative pair crossings."""
    scanned = 0
    for e in range(bids[i][0] + 1):
        for x in product(*(range(max(0, p - e), p + e + 1) for p, d in bids)):
            scanned += 1
            if x[i] > c:
                continue
            R = [j for j in range(len(x)) if x[j] <= c]
            rates = {0}
            for j in R:
                for k in R:
                    if j >= k or bids[k][1] == bids[j][1]:
                        continue
                    w = Q(x[j] - x[k], bids[k][1] - bids[j][1])
                    if w >= 0:
                        rates.add(w)
            if any((x[i] + v * bids[i][1] == min((x[j] + v * bids[j][1] for j in R)) for v in rates)):
                return (e, scanned)
    raise ArithmeticError('no discrete solution')


def tick_grid():
    points = tuple(product(range(4), range(3)))
    count = Counter()
    for n in range(1, 4):
        for bids in combinations_with_replacement(points, n):
            for i, (p, d) in enumerate(bids):
                peers = bids[:i] + bids[i + 1:]
                profile = build_profile(bids, i)
                barriers = kernels(bids[i], peers)
                for c in (0, 1, Q(3, 2), 2, Q(5, 2), 3, Q(7, 2), 4, 5):
                    if c < p:
                        continue
                    r, ok, rate, _ = profile.query(c)
                    step = max([0] + [min(ceil(b), 1 + floor(c - m)) for b, m in barriers])
                    brute, scanned = tick_brute(bids, i, c)
                    require(step == brute == (ceil(r) if ok else floor(r) + 1), ('tick', bids, i, c))
                    costs = [
                        (max(price - step, 0) if j == i else price + step) + days * rate
                        for j, (price, days) in enumerate(bids)
                        if j == i or price + step <= c
                    ]
                    require(max(0, p - step) + d * rate == min(costs), 'lattice rate')
                    count['cases'] += 1
                    count['price_vectors_tested_until_first_winner'] += scanned
                    if not ok and step > ceil(r):
                        count['ceil_alone_fails'] += 1
                    if step != r:
                        count['tick_changes_value'] += 1
    return count


if __name__ == '__main__':
    print(json.dumps(tick_grid(), sort_keys=True, indent=2))
