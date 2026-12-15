# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Antonio Clim

"""Compare bid-price envelopes with weighted benchmarks at fixed eligibility."""
from itertools import combinations
from fractions import Fraction as Q
from collections import Counter
import json
from records import read


def check(ok):
    if not ok:
        raise ArithmeticError('Consistency check failed')


def candidates(bids):
    # All finite, non-negative crossing rates and the left endpoint.
    r = {Q(0)}
    for (p, d), (s, e) in combinations(bids.values(), 2):
        if d != e:
            v = Q(s - p, d - e)
            if v >= 0:
                r.add(v)
    # The final ray cannot improve on its left end (bid itself is present).
    return sorted(r)


def score_check(bids):
    rates = candidates(bids)
    envelopes = {v: min((p + v * d for p, d in bids.values())) for v in rates}
    values = {}
    for k, (p, d) in bids.items():
        g, v = min(((p + a * d - b, a) for a, b in envelopes.items()))
        minimisers = sorted((i for i, (s, e) in bids.items() if s + v * e == envelopes[v]))
        values[k] = (g, v, minimisers)
    return values


def deadline_check(bids):
    out = {}
    for k, (p, d) in bids.items():
        # Pure bids meeting the deadline, then each pair straddling it.
        pure = [(Q(s), ((i, Q(1)),)) for i, (s, e) in bids.items() if e <= d]
        opts = pure.copy()
        for i, j in combinations(bids, 2):
            s, e = bids[i]
            t, h = bids[j]
            if min(e, h) < d < max(e, h):
                a = Q(d - h, e - h)
                opts.append((a * s + (1 - a) * t, ((i, a), (j, 1 - a))))
        out[k] = (min(pure)[0], *min(opts))
    return out


def analyse_bids(bids):
    costs, deadlines = (score_check(bids), deadline_check(bids))
    rows = {}
    for k, (p, d) in bids.items():
        g, v, mins = costs[k]
        one, mix, support = deadlines[k]
        feasible_mixture_time = sum((w * bids[i][1] for i, w in support))
        check(g == p - mix >= 0 and mix <= one <= p)
        check(all((i in mins for i, w in support)))
        check(feasible_mixture_time <= d and (v == 0 or feasible_mixture_time == d))
        efficient = not any((s <= p and e <= d and ((s, e) != (p, d)) for s, e in bids.values()))
        if efficient:
            check(one == p)
        rows[k] = {
            'efficient': efficient,
            'gap': str(g),
            'first_minimising_rate': str(v),
            'winners_at_rate': mins,
            'minimum_pure_price_by_deadline': str(one),
            'benchmark_price': str(mix),
            'comparison_shares': {i: str(w) for i, w in support}
        }
    return rows


def grid():
    points = [(p, d) for p in range(4) for d in range(3)]
    counts = Counter()
    for size in range(1, len(points) + 1):
        for subset in combinations(points, size):
            bids = dict(enumerate(subset))
            for k, row in analyse_bids(bids).items():
                name = ('efficient' if row['efficient'] else 'dominated') + ('_zero' if row['gap'] == '0' else '_positive')
                counts[name] += 1
    check(sum(counts.values()) == 24576 and len(counts) == 4)
    return {
        'price': list(range(4)),
        'time': list(range(3)),
        'nonempty_subsets': 4095,
        'candidate_checks': sum(counts.values()),
        'counts_by_efficiency_and_gap': dict(counts)
    }


def main():
    src = read('procurement')
    bids = {i: (b['price'] * 1000, b['days']) for i, b in src['V'].items() if b['lots'] >= 10}
    check(sorted(bids) == ['A', 'B', 'D', 'E'])
    rows = analyse_bids(bids)
    d = rows['D']
    check(d['gap'] == '2500' and d['first_minimising_rate'] == '1500' and (d['winners_at_rate'] == ['A', 'B']))
    check(d['benchmark_price'] == '11500' and d['minimum_pure_price_by_deadline'] == '14000')
    check(d['comparison_shares'] == {'A': '3/4', 'B': '1/4'})
    check(rows['E']['gap'] == '1000' and (not rows['E']['efficient']))
    # Protect the catalogue when measuring a hypothetical discount.
    for cut in (2499, 2500, 2501):
        changed = dict(bids)
        changed['D'] = (14000 - cut, 4)
        check(analyse_bids(changed)['D']['gap'] == str(max(2500 - cut, 0)))
        at_rate = {i: p + 1500 * t for i, (p, t) in changed.items()}
        winners = sorted(i for i, x in at_rate.items() if x == min(at_rate.values()))
        check(winners == (['A', 'B'] if cut < 2500 else ['A', 'B', 'D'] if cut == 2500 else ['D']))

    # Simultaneous adjustments with fixed eligibility. At rate v, every
    # cost difference to a rival can improve by at most 2*epsilon.
    two_sided = {}
    for eps in (1249, 1250, 1251):
        changed = {i: (p + (-eps if i == 'D' else eps), t) for i, (p, t) in bids.items()}
        opt = analyse_bids(changed)['D']
        check(opt['gap'] == str(max(2500 - 2 * eps, 0)))
        v = 1500
        costs = {i: p + v * t for i, (p, t) in changed.items()}
        mins = sorted((i for i, x in costs.items() if x == min(costs.values())))
        check(mins == (['A', 'B'] if eps < 1250 else ['A', 'B', 'D'] if eps == 1250 else ['D']))
        two_sided[eps] = {'minimum_gap': opt['gap'], 'winners_at_rate_1500': mins}
    budgets = []
    thresholds = sorted({0, *[p for p, d in bids.values()]})
    for j, cap in enumerate(thresholds):
        ok = {k: (p, d) for k, (p, d) in bids.items() if p <= cap}
        fastest = sorted((k for k, (p, d) in ok.items() if d == min((x[1] for x in ok.values()))))
        row = {
            'from_inclusive_EUR': cap,
            'to_exclusive_EUR': thresholds[j + 1] if j + 1 < len(thresholds) else None,
            'fastest': fastest,
            'D': analyse_bids(ok).get('D') if ok else None
        }
        budgets.append(row)
    check(budgets[-2]['D']['gap'] == '0' and budgets[-2]['D']['first_minimising_rate'] == '4000')
    check(budgets[-2]['D']['winners_at_rate'] == ['A', 'D'] and budgets[-1]['D'] == d)
    # Check the two threshold rates for the normalised price-weight interpretation.
    check(Q(1000) * (1 - Q(1, 5)) / Q(1, 5) == 4000)
    check(Q(1000) * (1 - Q(3, 5)) / Q(3, 5) == Q(2000, 3))
    print(json.dumps(
        {'source': 'results/procurement.json',
         'independent_price_changes_EUR': two_sided,
         'units': ['euros', 'days', 'euros per day'],
         'no_price_cap': rows,
         'price_caps': budgets,
         'discounts_checked_at_1500_EUR_per_day': [2499, 2500, 2501],
         'exact_finite_grid': grid()},
        indent=2,
        sort_keys=True
    ))


if __name__ == '__main__':
    main()
