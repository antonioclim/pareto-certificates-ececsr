# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Antonio Clim

"""Check efficient images, distinct decisions, isolated weights, ratios and gap sensitivity."""
from collections import Counter
import itertools
import json
import math
from fractions import Fraction as Q
import numpy as np
from intervals import normal, Pack, scalar
from records import require as need, read


def enumerate_pack(p):
    for x in itertools.product((0, 1), repeat=p.n):
        if sum((w * v for w, v in zip(p.w, x))) <= p.cap:
            yield (x, p.value(x))


def support(Y, z):
    L, U = (Q(0), Q(1))
    for x, y in Y:
        a, b = (x - z[0], y - z[1])
        if a == b and a < 0:
            return (Q(1), Q(0))
        if a > b:
            L = max(L, Q(-b, a - b))
        if a < b:
            U = min(U, Q(-b, a - b))
    return (L, U)


def global_min(Y, z, t):
    return min((scalar(y, t) for y in Y)) == scalar(z, t)


def fronts():
    out = []
    negative = read('negative_control')
    cases = read('fronts')['instances']
    need([c['seed'] for c in cases] == [3, 4, 5], 'small seeds')
    grid = np.linspace(0.0005, 0.9995, 4999)
    need(len(cases) == len(negative), 'negative sample length')
    for r, neg in zip(cases, negative):
        pack = Pack(14, r['seed'], r)
        decisions = list(enumerate_pack(pack))
        counts = Counter((p for _, p in decisions))
        Y = sorted(counts)
        frontier = []
        for x, y in Y:
            if not frontier or y < frontier[-1][1]:
                frontier.append((x, y))
        need(
            sum(counts.values()) == r['feasible']
            and len(Y) == r['distinct_images']
            and (frontier == [tuple(row['point']) for row in r['rows']]),
            'frontier'
        )
        ref = (min((x for x, y in Y)) - 1, min((y for x, y in Y)) - 1)
        M = np.array(frontier, dtype=float)
        grid_winners = set()
        for u in grid:
            scores = M @ np.array([u, 1 - u])
            grid_winners.update(np.flatnonzero(scores <= scores.min() + 1e-09).tolist())
        unsupported = []
        traces = overlap = weak = 0
        for i, row in enumerate(r['rows']):
            z0 = frontier[i]
            L, U = support(Y, z0)
            need(
                str(L) == row['lower'] and str(U) == row['upper'] and ((L <= U) == (i in grid_winners)),
                'interval'
            )
            if L > U:
                unsupported.append(z0)
            else:
                mid = (L + U) / 2
                need(
                    L < U and all((scalar(y, mid) > scalar(z0, mid) for y in Y if y != z0)),
                    'strict interior'
                )
            a, b = (z0[0] - ref[0], z0[1] - ref[1])
            den = a + b
            # Integer-scaled exact base score and increments.
            rivals = [(
                max((x - ref[0]) * b, (y - ref[1]) * a) - a * b,
                x + y - sum(z0)
            ) for x, y in Y if (x, y) != z0]
            m = min((v for v, d in rivals))
            delta = max((abs(d) for v, d in rivals))
            rho = Q(m, 2 * delta * den)
            gap = Q(min((2 * delta * v + m * d for v, d in rivals)), 2 * delta * den)
            cheb = row['chebyshev']
            need(
                gap > 0 and gap == Q(cheb['augmented_gap']) and (Q(m, den) == Q(cheb['base_gap'])) and (rho == Q(cheb['rho'])),
                'strict Chebyshev'
            )
            proposal = row['search']
            need((L <= U) == proposal['proposed'], 'support vs proposal')
            if proposal['proposed']:
                u = normal(proposal['lam'])
                need(L <= u <= U, 'proposed weight')
                weak += int(u in (0, 1))
            else:
                need(
                    len(proposal['trace']) == 2 and proposal['reason'] == 'finite_witness_refusal',
                    'refusal'
                )
            for call in proposal['trace']:
                u = normal(call['lam'])
                f = pack.value(call['x'])
                need(
                    list(f) == call['image'] and global_min(Y, f, u) and (scalar(f, u) == Q(call['minimum_exact'])),
                    'global call'
                )
                traces += 1
        need([tuple(rec['point']) for rec in neg['linear_runs']] == unsupported[:2], 'selection')
        for rec in neg['linear_runs']:
            prior = next((x for x in r['rows'] if x['point'] == rec['point']))
            need(len(prior['search']['trace']) == len(rec['trace']) == 2, 'sample')
            for a, b in zip(prior['search']['trace'], rec['trace']):
                need(a['x'] == b['x'] and a['lam'] == b['lam'], 'call overlap')
                overlap += 1
        out.append(dict(
            seed=r['seed'],
            feasible=sum(counts.values()),
            distinct=len(Y),
            nondominated=len(frontier),
            unsupported=len(unsupported),
            historical_grid_supported=len(grid_winners),
            ND_preimages=sum((counts[p] for p in frontier)),
            unsupported_preimages=sum((counts[p] for p in unsupported)),
            repeated=[dict(point=p, preimages=[x for x, y in decisions if y == p], supported=p not in unsupported) for p in frontier if counts[p] > 1],
            calls=traces,
            also_in_sample=overlap,
            endpoint_proposals=weak,
            strict_Chebyshev=len(frontier)
        ))
    Y = np.array([[0, 2], [2, 1], [4, 0]], dtype=float)
    vals = Y @ np.vstack([grid, 1 - grid])
    missed = int(np.count_nonzero(vals[1] <= vals.min(axis=0) + 1e-09))
    return dict(
        fronts=out,
        third_example_grid_hits=missed,
        third_example_exact_support=[str(x) for x in support([(0, 2), (2, 1), (4, 0)], (2, 1))],
        overlap=sum((r['also_in_sample'] for r in out))
    )


def ratios():
    cases = read('diagnostics')['singleton_family']['cases']
    lookup = {(r['m'], r['n']): r for r in cases}
    need(
        len(lookup) == len(cases) == 255
        and set(lookup) == {(m, n) for m in range(1, 21) for n in range(1, 21) if math.gcd(m, n) == 1},
        'coprime pairs'
    )
    side_counts = Counter()
    err = []
    hits = {}
    limits = [20, 39, 40, 1000, 10 ** 6, 2 ** 52, 2 ** 57]
    recovered = Counter()
    rejected = 0
    for (m, n), r in lookup.items():
        Y = [(0, 2 * m), (n, m), (2 * n, 0)]
        t = normal(r['raw_pair'])
        target = Q(m, m + n)
        need(support(Y, Y[1]) == (target, target) and t == Q(r['last_t']), 'singleton')
        hit = global_min(Y, Y[1], t)
        need(
            r['reason'] == ('candidate_by_separation' if hit else 'repeated_violated_cut'),
            'stored case'
        )
        hits[m, n] = hit
        dyadic = target.denominator & target.denominator - 1 == 0
        side_counts['dyadic' if dyadic else 'other'] += int(hit)
        err.append(abs(t - target))
        for D in limits:
            # Candidate depends only on the raw pair and the common bound.
            candidate = t.limit_denominator(D)
            ok = global_min(Y, Y[1], candidate)
            recovered[D] += int(ok)
            if D == 40:
                need(ok, 'recovery under a common bound')

                # Negative control: duplicate one endpoint at lower height.
                # Scaling by two preserves the old decisions and all old ties.
                altered = [(2 * u, 2 * v) for u, v in Y] + [(0, 4 * m - 1)]
                L, U = support(altered, altered[1])
                efficient = not any((a <= 2 * n and b <= 2 * m and ((a, b) != (2 * n, 2 * m)) for a, b in altered))
                need(
                    efficient and L > U and (not global_min(altered, altered[1], candidate)),
                    'stale certificate'
                )
                rejected += 1
    orientation = Counter((int(hits[m, n]) + int(hits[n, m]) for m, n in hits if m < n))
    need(max(err) < Q(1, 2 * 40 * 39), 'minimum separation bound')
    return dict(
        cases=len(cases),
        raw_hits=sum(hits.values()),
        hit_type=side_counts,
        asymmetric_pairs_by_number_of_hits=dict(orientation),
        maximum_absolute_error=str(max(err)),
        uniform_sufficient_error_radius_open='1/3120',
        globally_checked_after_reconstruction=dict(recovered),
        efficient_but_unsupported_stale_proposals_rejected=rejected
    )


def fractional():
    r = read('fractional')
    p = Pack(10, 1, r)
    items = [Q(-x, y) for x, y in zip(p.a, p.b)]
    pairs = [(x, Q(-a, b)) for x, (a, b) in enumerate_pack(p) if b < 0]
    need(len(pairs) == r['feasible_decisions'], 'positive denominators')
    best = min(v for x, v in pairs)
    numerator, negative_denominator = p.value(r['x0'])
    need((numerator, -negative_denominator) == (r['numerator'], r['denominator']),
         'ratio witness')
    residual = min(a + best * b for _, (a, b) in enumerate_pack(p) if b < 0)
    need(residual == Q(r['min_parametric_value_exact']) == 0
         and best == Q(r['r0_exact']) and r['certified'] is True, 'ratio residual')
    winners = [list(x) for x, v in pairs if v == best]
    need(best == min(items) == Q(r['exact_ratio']) and winners == [r['x0']], 'ratio')
    return dict(
        feasible_positive=len(pairs),
        all_singletons_feasible=max(p.w) <= p.cap,
        singleton_ratios=list(map(str, items)),
        winner_item_1based=items.index(best) + 1,
        ratio=str(best),
        next_distinct_ratio=str(min((v for x, v in pairs if v > best)))
    )


def stability():
    r = read('stability')
    p = Pack(12, 2, r)
    X, Y = zip(*enumerate_pack(p))
    j = X.index(tuple(r['x0']))
    need(len(X) == r['feasible_decisions'] and list(Y[j]) == r['f0'], 'stability sample')
    need(r['trials'] == r['survived'] == 1000 and r['failed'] == 0, 'trial counts')

    def nearest(t):
        return min(((scalar(y, t) - scalar(Y[j], t), i) for i, y in enumerate(Y) if i != j))
    t = normal(r['lambda_used'])
    gamma, second = nearest(Q(3, 5))
    gb, _ = nearest(t)
    need(gb == Q(r['gamma_binary_exact']) and gamma == Q(31, 5), 'gaps')

    # Move every coordinate of the candidate up, the closest rival down.
    # This leaves all other rivals unchanged.
    checks = []
    for eps in (Q(3069, 1000), Q(31, 10), Q(3101, 1000)):
        values = list(Y)
        values[j] = tuple((v + eps for v in Y[j]))
        values[second] = tuple((v - eps for v in Y[second]))
        diff = min((scalar(y, Q(3, 5)) for i, y in enumerate(values) if i != j)) - scalar(values[j], Q(3, 5))
        need(diff == gamma - 2 * eps, 'sharpness')
        checks.append(dict(epsilon=str(eps), gap=str(diff)))
    # Outward rounding around each binary64 multiplication and addition.
    rng = np.random.default_rng(r['perturbation_seed'])
    A = np.array(Y, dtype=float)
    e = r['epsilon']
    worst = float('inf')
    for _ in range(r['trials']):
        pair = (A + rng.uniform(-e, e, A.shape)) * np.array(r['lambda_used'])
        low = np.nextafter(pair, -np.inf)
        high = np.nextafter(pair[j], np.inf)
        lower = np.nextafter(low[:, 0] + low[:, 1], -np.inf)
        upper = np.nextafter(high[0] + high[1], np.inf)
        lower[j] = np.inf
        worst = min(worst, float(np.nextafter(lower.min() - upper, -np.inf)))
    need(worst > 0, 'perturbation replay')
    return dict(
        feasible=len(X),
        decimal_gap=str(gamma),
        binary_gap=str(gb),
        epsilon_binary64=repr(e),
        decimal_radius=str(gamma / 2),
        tests=checks,
        trials=r['trials'],
        all_strict=True,
        sample_lower_bound_binary64=worst,
        nearest_at_nominal=list(Y[second])
    )


def reused_streams():
    pack = assign = 0
    for seed in range(1, 4):
        cases = [Pack(n, seed) for n in (20, 50, 100, 200)]
        for small, big in zip(cases, cases[1:]):
            need(small.a + small.b == big.a[:2 * small.n], 'profit stream overlap')
            pack += 1
        matrices = []
        for n in (10, 20, 40):
            generator = np.random.default_rng(seed + 100)
            matrices.append([generator.uniform(1, 50, (n, n)).ravel().tolist() for _ in range(2)])
        for (u, v), (a, b) in zip(matrices, matrices[1:]):
            need(u + v == a[:2 * len(u)], 'cost stream overlap')
            assign += 1
    return dict(knapsack_adjacent_sizes_same_prefix=pack, assignment_adjacent_sizes_same_prefix=assign)


def run():
    report = fronts()
    rows = report['fronts']
    totals = {key: sum((row[key] for row in rows)) for key in (
        'feasible',
        'distinct',
        'nondominated',
        'ND_preimages',
        'unsupported',
        'unsupported_preimages',
        'calls',
        'also_in_sample'
    )}
    need(tuple(totals.values()) == (24576, 20940, 22, 24, 11, 13, 44, 12), 'front counts')
    return {
        'seed_overlap': reused_streams(),
        'small_domains': report,
        'totals_by_instance': totals,
        'singletons': ratios(),
        'stability': stability(),
        'ratio': fractional()
    }


if __name__ == '__main__':
    print(json.dumps(run(), indent=2, allow_nan=False))
