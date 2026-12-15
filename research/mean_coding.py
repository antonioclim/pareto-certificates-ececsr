# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Antonio Clim

"""Sensitivity to mean thresholds and to adding a dominated bid. Units are EUR and days."""
from fractions import Fraction as Q
from itertools import product, combinations
import json
from records import read


def need(ok, name):
    if not ok:
        raise ValueError(name)


raw = {'A': (10000, 5), 'B': (16000, 1), 'D': (14000, 4), 'E': (11000, 6)}


def dominates(a, b):
    return a != b and a[0] <= b[0] and (a[1] <= b[1])


def front(y):
    return sorted((i for i, v in y.items() if not any((dominates(w, v) for w in y.values()))))


def means(y):
    return tuple((Q(sum(t), len(y)) for t in zip(*y.values())))


def code(y, ref=None, high_at_tie=True):
    ref = means(y) if ref is None else ref
    return {i: tuple((int(v >= m if high_at_tie else v > m) for v, m in zip(point, ref))) for i, point in y.items()}


def raw_gap(y):
    vs = {Q(0)}
    for (p, d), (s, t) in combinations(y.values(), 2):
        if d != t and Q(s - p, d - t) >= 0:
            vs.add(Q(s - p, d - t))
    p, d = y['D']
    return min(((p + d * v - min((s + t * v for s, t in y.values())), v) for v in vs))


def summary(y, ref=None, high_at_tie=True):
    z = code(y, ref, high_at_tie)
    gap, rate = raw_gap(y)
    return dict(
        means=means(y),
        raw_front=front(y),
        coded=z,
        coded_front=front(z),
        distinct_coded_front_images=len({z[i] for i in front(z)}),
        raw_gap_D=gap,
        first_minimum_gap_rate=rate
    )


def table():
    a = front(raw)
    b = code(raw)
    c = front(b)
    rows = []
    for i, (p, d) in raw.items():
        rows.append([
            i,
            f'{p:,}',
            str(d),
            f'{p + 1500 * d:,}',
            ', '.join((('Low', 'High')[j] for j in b[i])),
            ' / '.join((('No', 'Yes')[i in S] for S in (a, c)))
        ])
    return rows


def sources():
    a = read('procurement')
    r = {i: (1000 * b['price'], b['days']) for i, b in a['V'].items() if b['lots'] >= 10}
    need(r == raw and sorted(r) == a['K0'], 'eligible bids')
    s = a['coding_and_capacity']
    need(s['coded_bids'] == {i: list(b) for i, b in code(raw).items()}, 'codes')
    need(s['coded_front'] == front(code(raw)) and s['original_front'] == front(raw), 'fronts')
    need(s['mean_thresholds'] == list(map(str, means(raw))), 'thresholds')
    need(s['C_capacity_10_original_scales']['front'] == front({**r, 'C': (8000, 4)}), 'C')


def changed(e, all_prices):
    return {i: (p - e if i == 'D' else p + e if all_prices else p, d) for i, (p, d) in raw.items()}


def thresholds():
    out = {}
    for recompute, all_prices in product((False, True), repeat=2):
        ref = None if recompute else means(raw)
        b = (Q(5000, 6) if all_prices else Q(5000, 3)) if recompute else Q(1250)
        first_cent = Q(int(b * 100) + 1, 100)
        tests = [b - Q(1, 10000), b, b + Q(1, 10000), first_cent - Q(1, 100), first_cent]
        for x in tests:
            need(('D' in front(code(changed(x, all_prices), ref))) == (x > b), 'boundary')
        key = ('update' if recompute else 'fixed') + ('_all' if all_prices else '_D')
        out[key] = dict(infimum=b, attained=False, first_cent_count=int(100 * first_cent),
                        checks=len(tests))
    return out


def exhaustive():
    # Selected last bid is in high time class. First m positions are in low time class.
    # All low-time bids initially in high price class. Selected high price and positive.
    cases = nontrivial = controls = 0
    for n in range(2, 5):
        for m in range(1, n):
            for ps in product(range(4), repeat=n):
                if not ps[-1] or n * ps[-1] < sum(ps) or any((n * x < sum(ps) for x in ps[:m])):
                    continue
                cases += 1
                gap = n * ps[-1] - sum(ps)
                nontrivial += int(gap > 0)

                def efficient(prices):
                    y = {i: (v, int(i >= m)) for i, v in enumerate(prices)}
                    return n - 1 in front(code(y))
                for e in range(4):
                    ranges = [range(max(0, p - e), p + e + 1) for p in ps]
                    unilateral = any((efficient((*ps[:-1], p)) for p in range(max(0, ps[-1] - e), ps[-1] + 1)))
                    bilateral = any((efficient(q) for q in product(*ranges)))
                    need(
                        unilateral == (e * (n - 1) > gap) and bilateral == (2 * e * (n - 1) > gap),
                        'finite criterion'
                    )
                    controls += 2
    return dict(catalogues=cases, strictly_positive_gap=nontrivial, integer_feasibility_tests=controls)


def main():
    sources()
    a = summary(raw)
    need(a['raw_front'] == ['A', 'B', 'D'] and a['coded_front'] == ['A', 'B', 'E'], 'baseline')
    need(a['distinct_coded_front_images'] == 2, 'two images')
    b = summary(raw, high_at_tie=False)
    need(b['coded_front'] == ['A', 'B', 'D', 'E'], 'mean convention')
    scenarios = {
        'baseline': a,
        'sensitivity_tie_class_low': b,
        'H_15000_fixed_thresholds': summary({**raw, 'H': (15000, 6)}, means(raw))
    }
    for p in (15000, 19000, Q(1900001, 100), 20000, 29000, Q(2900001, 100)):
        y = {**raw, 'H': (p, 6)}
        z = summary(y)
        need(
            z['raw_front'] == a['raw_front'] and z['raw_gap_D'] == 2500 and (z['first_minimum_gap_rate'] == 1500),
            'irrelevant raw H'
        )
        need(dominates(z['coded']['D'], z['coded']['B']) == (19000 < p <= 29000), 'D versus B')
        need((z['coded']['D'] == z['coded']['B']) == (p <= 19000 or p > 29000), 'D ties B')
        scenarios['H_EUR_' + str(p)] = z
    vals = {**raw, 'C': (8000, 4)}
    need(front(vals) == ['B', 'C'], 'capacity C')
    out = dict(
        source='results/procurement.json',
        bid_table=table(),
        scenarios=scenarios,
        continuous_and_grid=thresholds(),
        finite_screen=exhaustive(),
        status='PASS'
    )
    print(json.dumps(out, default=str, indent=2, sort_keys=True))


if __name__ == '__main__':
    main()
