# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Antonio Clim

"""Fixed domains, active constraints, sparse mixtures and partial support intervals."""
from fractions import Fraction as Q
from itertools import combinations as choose, product
from collections import Counter
import json

def require(test, context):
    if not test:
        raise ArithmeticError(context)

def dot(x, y):
    require(len(x) == len(y), 'shape')
    return sum(a * b for a, b in zip(x, y))

def solve(rows):
    # Unique solution of a square system, RHS in the last column.
    a = [list(map(Q, row)) for row in rows]
    n = len(a)
    for i in range(n):
        k = next((k for k in range(i, n) if a[k][i]), None)
        if k is None:
            return None
        a[k], a[i] = a[i], a[k]
        scale = a[i][i]
        a[i] = [v / scale for v in a[i]]
        for k in range(n):
            if k != i and a[k][i]:
                a[k] = [v - a[k][i] * w for v, w in zip(a[k], a[i])]
    return tuple(row[-1] for row in a)

def primal(bids):
    # First bid = target. Price, time, active residuals.
    # Variables: discount, daily rate and nonnegative penalties.
    target = bids[0]
    n = len(target)
    rows = [(1,) + tuple(bid[i] - target[i] for i in range(1, n)) +
            (target[0] - bid[0],) for bid in bids[1:]]
    rows.extend(tuple(int(i == k) for i in range(n)) + (0,) for k in range(n))
    feasible = set()
    for subset in choose(rows, n):
        value = solve(subset)
        if value is not None and all(dot(row[:-1], value) >= row[-1] for row in rows):
            feasible.add(value)
    require(feasible, 'primal feasibility')
    return min(feasible)  # objective then deterministic lexicographic tiebreak

def dual(bids):
    target = bids[0]
    n = len(target)
    vertices = {}
    for size in range(1, min(len(bids), n) + 1):
        for ids in choose(range(len(bids)), size):
            for bind in choose(range(1, n), size - 1):
                rows = [(1,) * (size + 1)] + [
                    tuple(bids[i][j] for i in ids) + (target[j],) for j in bind]
                mass = solve(rows)
                if mass is None or min(mass) <= 0:
                    continue
                mix = tuple(mass[ids.index(i)] if i in ids else Q(0)
                            for i in range(len(bids)))
                averages = tuple(dot(mix, col) for col in zip(*bids))
                if all(averages[j] <= target[j] for j in range(1, n)):
                    vertices[mix] = averages[0]
    require(vertices, 'dual feasibility')
    best = min(vertices.values())
    opt = sorted((x for x in vertices if vertices[x] == best),
                 key=lambda x: (sum(a > 0 for a in x), x))
    return best, opt

def compare(bids):
    require(len(bids[0]) >= 2 and not any(bids[0][2:]), 'activity')
    require(all(len(b) == len(bids[0]) and min(b[:2]) >= 0 for b in bids), 'data')
    delta, *rates = primal(bids)
    benchmark, opt = dual(bids)
    require(delta == bids[0][0] - benchmark, 'duality gap')
    mix = opt[0]
    scores = tuple(b[0] + dot(b[1:], rates) for b in bids)
    require((scores[0] - min(scores)) == delta, 'attainment')
    require(all(s == min(scores) for s, w in zip(scores, mix) if w), 'on envelope')
    require(all(not r or dot(mix, col) == col[0] for r, col in
                zip(rates, list(zip(*bids))[1:])), 'resource complementarity')
    if delta:
        require(mix[0] == 0, 'target in improving mix')
    return {'bids_target_first': bids, 'discount': delta, 'price_benchmark': benchmark,
            'daily_rate_and_multipliers': rates, 'scores_before_discount': scores,
            'one_minimum_support_mix': mix, 'optimal_dual_vertices': len(opt),
            'minimum_support': sum(a > 0 for a in mix)}

def three_domains(bids, labels):
    feasible = [b[:2] for b in bids if b[2] <= 0]
    all_bids = [b[:2] for b in bids]
    full = bids if bids[0][2] == 0 else all_bids
    return {'full_order': labels, 'eligible_order': ''.join(
        k for b, k in zip(bids, labels) if b[2] <= 0),
        'eligible': compare(feasible), 'all_with_active': compare(full),
        'all_no_penalties': compare(all_bids)}

def check_prices():
    original = {'A': (10000, 5, 0), 'B': (16000, 1, -1), 'C': (8000, 4, 2),
                'D': (14000, 4, -1), 'E': (11000, 6, -1)}
    report = {}
    for name in 'ABDE':
        ids = name + ''.join(k for k in original if k != name)
        report[name] = three_domains([original[k] for k in ids], ids)
    report['T_synthetic'] = three_domains(
        [(11000, 4, 0), (12000, 3, -1), (8000, 5, -1), (7000, 4, 1)], 'TUWZ')
    for key, expected in zip(report, [(0, 0, 2000), (0, 0, 0), (2500, 6000, 6000),
                                      (1000, 3000, 3000), (1000, 2500, 4000)]):
        require(tuple(report[key][scope]['discount'] for scope in
                      ('eligible', 'all_with_active', 'all_no_penalties')) == expected, key)
    t = (2, 1, 0)
    grid = sorted(set(product((1, 2, 3), (0, 1, 2), (-1, 0, 1))) - {t})
    counts, uniq = Counter(), set()
    for n in range(4):
        for rivals in choose(grid, n):
            bids = [t, *rivals]
            active = compare(bids)
            eligible = tuple(sorted(set(b[:2] for b in rivals if b[2] <= 0) - {t[:2]}))
            loose = tuple(sorted(set(b[:2] for b in rivals) - {t[:2]}))
            uniq.update((eligible, loose))
            def zero_mu(r):
                # Independent check by direct crossings of affine gaps.
                rates = {Q(0)}
                rows = (t[:2],) + r
                for a, b in choose(rows, 2):
                    if a[1] != b[1]:
                        q = Q(b[0] - a[0], a[1] - b[1])
                        if q >= 0:
                            rates.add(q)
                return min(max(t[0] - p + (t[1] - d) * v for p, d in rows) for v in rates)
            lo, mid, hi = zero_mu(eligible), active['discount'], zero_mu(loose)
            require(lo <= mid <= hi, 'domain or multiplier nesting')
            counts['catalogues'] += 1
            counts['higher_than_eligible'] += (mid > lo)
            counts['lower_than_no_penalties'] += (mid < hi)
            counts['strict_both_inequalities'] += (lo < mid < hi)
            counts['minimum_mix_size_3'] += (active['minimum_support'] == 3)
    counts['distinct_zero_mu_rival_sets'] = len(uniq)
    # Sharpness when there are q active constraints.
    sharp = {}
    for q in range(6):
        n = q + 1
        base = (2,) + (0,) * q
        bids = [(11,) + base]
        bids.extend((8,) + tuple(v + int(i == j) for j, v in enumerate(base)) for i in range(n))
        bids.append((10 + 2*n,) + tuple(v - 1 for v in base))
        r = compare(bids)
        require(r['discount'] == 1 and r['minimum_support'] == q+2
                and r['optimal_dual_vertices'] == 1, 'sharp')
        sharp[str(q)] = r
    return {'named_bids': report, 'fixed_grid': dict(counts), 'sharp_q': sharp}

def support(rivals):
    lo, hi = Q(0), Q(1)
    for a, b in rivals:
        if a == b:
            if a < 0:
                return None
        elif a > b:
            lo = max(lo, Q(-b, a - b))
        else:
            hi = min(hi, Q(-b, a - b))
    return None if lo > hi else (lo, hi)

def check_partial():
    # Exhaustive assignments of rival differences to absent, hidden or retained.
    ds = tuple(x for x in product(range(-1, 2), repeat=2) if x != (0, 0))
    counts = Counter()
    for labels in product(range(3), repeat=len(ds)):
        full = tuple(x for x, label in zip(ds, labels) if label)
        pool = tuple(x for x, label in zip(ds, labels) if label == 2)
        final, partial = support(full), support(pool)
        counts['pool_full_pairs'] += 1
        def valid(weight):
            return all(weight*a + (1-weight)*b >= 0 for a, b in full)
        if partial is None:
            require(final is None, 'inconsistent pool cannot be repaired by more cuts')
            counts['empty_pool_interval'] += 1
            continue
        a, b = partial
        exact = valid(a) and valid(b)
        require(exact == (final == partial), 'endpoint certificate')
        counts['certified_entire_interval'] += exact
        if valid((a+b)/2) and not exact:
            counts['midpoint_ok_incomplete_interval'] += 1
        if not valid((a+b)/2) and final is not None:
            counts['midpoint_failed_nonempty_interval'] += 1
    return dict(counts)

if __name__ == '__main__':
    print(json.dumps({'intervals': check_partial(), 'pricing': check_prices()},
                     indent=2, sort_keys=True, default=str))
