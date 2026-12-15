# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Antonio Clim

"""Exact one-sided cap sensitivity via two-variable Fourier-Motzkin projection.

Shares the elementary elimination operator in projection.py.
The price cap remains a free real variable.
Use lexicographic optimisation of the affine intercept and slope after projection.
"""
from collections import Counter
from fractions import Fraction as Q
from itertools import product, combinations_with_replacement
from math import lcm
import hashlib
import json
from projection import project, require


def planes(bids, i):
    """Project onto (e,C) for every eligibility mask, using a distinct row model."""
    scale = lcm(*(x.denominator for pair in bids for x in pair))
    p, d = (int(x * scale) for x in bids[i])

    # z=adjusted selected price, v=daily rate, e=radius, C=cap.
    # Require C>=p separately when evaluating these projections.
    core = {
        (-1, 0, 0, 0, 0, False),
        (1, 0, 0, -1, 0, False),
        (1, 0, -1, 0, p, False),
        (-1, 0, -1, 0, -p, False),
        (0, -1, 0, 0, 0, False),
        (0, 0, -1, 0, 0, False)
    }
    parts = []
    for j, (s, h) in enumerate(bids):
        if j == i:
            continue
        s, h = (int(s * scale), int(h * scale))
        # Prepend rival's adjusted price y. It occurs in this rival's rows only.
        block = {(-1, 0, 0, 0, 0, 0, False), (1, 0, 0, -1, 0, s, False), (-1, 0, 0, -1, 0, -s, False)}
        outside = project(block | {(-1, 0, 0, 0, 1, 0, True)})
        inside = project(block | {(1, 0, 0, 0, -1, 0, False), (-1, 1, d - h, 0, 0, 0, False)})
        parts.append((outside, inside))
    projected = []
    for chosen in product(*parts):
        rows = project(project(core.union(*chosen)))

        # Every mask is feasible for every sufficiently large e, for each C>=p.
        # Row a*e + b*C <= k/scale (or <). Divide by a < 0 and reverse order.
        lines = set()
        for a, b, k, strict in rows:
            if a == 0:
                require(
                    b <= 0 and (b * p < k or (b * p == k and (not strict))),
                    ('cap restriction', a, b, k)
                )
            else:
                require(a < 0, 'unexpected upper bound on radius')
                lines.add((Q(k, a * scale), Q(-b, a), strict))
        projected.append(tuple(lines))
    return projected


def evaluate(projected, cap):
    branch_results = []
    for lines in projected:
        rows = [(k + s * cap, s, strict) for k, s, strict in lines]
        # At C use the strictest active row. At C+0 use the largest active slope.
        val, slope, _ = max(rows)
        is_open = any((t for r, _, t in rows if r == val))
        branch_results.append((val, slope, is_open))
    q, derivative, _ = min(branch_results)
    attained = any((not op for r, _, op in branch_results if r == q))
    require(derivative == (0 if attained else 1), ('unexpected slope', q, derivative, attained))
    return (q, attained, derivative)


def check():
    prices = (0, Q(1, 3), Q(5, 4), 2)
    days = (0, Q(1, 2), Q(5, 3))
    caps = (0, Q(1, 3), Q(1, 2), Q(5, 4), Q(3, 2), 2, Q(49, 24), Q(9, 4), Q(5, 2), 3)
    counts = Counter()
    h = hashlib.sha256()
    for n in range(1, 5):
        for bids in combinations_with_replacement(tuple(product(prices, days)), n):
            for i, (p, d) in enumerate(bids):
                regions = planes(bids, i)
                counts['profiles'] += 1
                counts['masks_projected_once_per_profile'] += len(regions)
                for c in caps:
                    if c < p:
                        continue
                    q, closed, slope = evaluate(regions, c)
                    counts['cases'] += 1
                    counts['slope_0_at_minimum' if closed else 'slope_1_without_minimum'] += 1
                    row = [[[str(s), str(t)] for s, t in bids], i, str(c), str(q), closed]
                    h.update((json.dumps(row, separators=(',', ':')) + '\n').encode('ascii'))
    require(
        h.hexdigest() == '192ec213f97e65722ecf4ed20d9676c8263516e65416813682259d93d381206d',
        'disagreement with the scalar reference grid in reference/projection.json'
    )
    base = ((10000, 5), (16000, 1), (14000, 4), (11000, 6))
    ex = {}
    for name, bids in [('ABDE', base), ('ABDEG', base + ((15000, 3),))]:
        regions = planes(bids, 2)
        ex[name] = []
        for c in [14000, 15000, 15750, 16000, 16500, 16750, 17250, 18000]:
            q, closed, slope = evaluate(regions, c)
            ex[name].append({
                'cap': c,
                'infimum': str(q),
                'attained': closed,
                'right_derivative': str(slope)
            })
    return {'counts': counts, 'ordered_case_sha256': h.hexdigest(), 'examples': ex}


if __name__ == '__main__':
    print(json.dumps(check(), sort_keys=True, indent=2))
