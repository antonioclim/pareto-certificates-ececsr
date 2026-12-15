# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Antonio Clim

"""Recover exact intervals and alternative decisions for all 21 reconstructed cases."""
from fractions import Fraction as Q
import hashlib
import itertools
import json
import statistics
import numpy as np
from records import require as need, read


def digest(record, raw):
    d = dict(record['domain'])
    expected = d.pop('sha256')
    msg = json.dumps(dict(domain=d, data=raw), sort_keys=True, separators=(',', ':')).encode('ascii')
    need(hashlib.sha256(msg).hexdigest() == expected, 'different generated instance')


def scalar(value, t):
    return t * value[0] + (1 - t) * value[1]


def normal(pair):
    a, b = map(Q, pair)
    need(a >= 0 and b >= 0 and (a + b > 0), 'weights')
    return a / (a + b)


def instance(n, seed):
    r = np.random.default_rng(seed)
    a, b, w = (
        r.integers(10, 100, n).tolist(),
        r.integers(10, 100, n).tolist(),
        r.integers(5, 50, n).tolist()
    )
    return (a, b, w, sum(w) // 2)


class Pack:
    def __init__(self, n, seed, record=None):
        self.n = n
        self.a, self.b, self.w, self.cap = instance(n, seed)
        if record:
            digest(record, [list(map(float, self.a)), list(map(float, self.b)), self.w, self.cap])

    def value(self, x):
        need(
            len(x) == self.n and all((type(v) is int and v in (0, 1) for v in x)) and (sum((m * v for m, v in zip(self.w, x))) <= self.cap),
            'invalid subset'
        )
        return tuple((-sum((m * v for m, v in zip(u, x))) for u in (self.a, self.b)))

    def solve(self, t, exclude=None):
        # Best suffix for each capacity. With exclusion, pin the prefix
        # and flip the first different bit, then optimise the entire suffix.
        n, C = (self.n, self.cap)
        p = [t.numerator * a + (t.denominator - t.numerator) * b for a, b in zip(self.a, self.b)]
        val = [0] * (C + 1)
        mask = [0] * (C + 1)
        if exclude is not None:
            self.value(exclude)
            left = C - sum((w * x for w, x in zip(self.w, exclude)))
            base = sum((y * x for y, x in zip(p, exclude)))
            prefix = sum((x << i for i, x in enumerate(exclude)))
            best = None
        for i in reversed(range(n)):
            w, g, k = (self.w[i], p[i], 1 << i)
            if exclude is not None:
                x = exclude[i]
                left += x * w
                base -= x * g
                prefix -= x * k
                c = left - (1 - x) * w
                if c >= 0:
                    offer = (base + (1 - x) * g + val[c], prefix + (1 - x) * k + mask[c])
                    best = offer if best is None else max(best, offer)
            for c in range(C, w - 1, -1):
                u = val[c - w] + g
                if u > val[c]:
                    val[c], mask[c] = (u, mask[c - w] + k)
        z = mask[C] if exclude is None else best[1]
        return [z >> i & 1 for i in range(n)]


def hungarian(cost, forbid=None):
    """Exact minimisation. Potentials and a matching certify each solve."""
    n = len(cost)
    c = [[0] * (n + 1)] + [[0] + row[:] for row in cost]
    if forbid is not None:
        i, j = forbid
        # all allowed costs positive
        c[i + 1][j + 1] = 1 + n * max((max(row) for row in cost))
    p, u, v = ([0] * (n + 1), [0] * (n + 1), [0] * (n + 1))
    for row in range(1, n + 1):
        p[0] = row
        j = 0
        used = set()
        parent = [None] * (n + 1)
        slack = [None] * (n + 1)
        while p[j] != 0:
            used.add(j)
            i = p[j]
            delta = None
            for k in range(1, n + 1):
                if k in used:
                    continue
                a = c[i][k] - u[i] - v[k]
                if slack[k] is None or a < slack[k]:
                    slack[k], parent[k] = (a, j)
                if delta is None or slack[k] < delta:
                    delta, h = (slack[k], k)
            for k in range(n + 1):
                if k in used:
                    u[p[k]] += delta
                    v[k] -= delta
                else:
                    slack[k] -= delta
            j = h
        while j != 0:
            p[j] = p[parent[j]]
            j = parent[j]
    x = [None] * n
    for j in range(1, n + 1):
        x[p[j] - 1] = j - 1
    need(sorted(x) == list(range(n)) and (forbid is None or x[forbid[0]] != forbid[1]), 'permutation')
    need(
        all((u[i] + v[j] <= c[i][j] for i in range(1, n + 1) for j in range(1, n + 1)))
        and sum(u[1:]) + sum(v[1:]) == sum((cost[i][j] for i, j in enumerate(x))),
        'dual validation'
    )
    return x


class Assignment:
    def __init__(self, n, seed, record=None):
        self.n = n
        g = np.random.default_rng(seed)
        raw = [g.uniform(1, 50, (n, n)).tolist() for _ in range(2)]
        if record:
            digest(record, raw)
        # Exact binary64 matrix entries. Never round the aggregate to float.
        self.scale = max((x.as_integer_ratio()[1] for M in raw for row in M for x in row))
        self.a, self.b = [[[int(x * self.scale) for x in row] for row in M] for M in raw]

    def value(self, x):
        need(all((type(v) is int for v in x)) and sorted(x) == list(range(self.n)), 'permutation')
        return tuple((Q(sum((M[i][j] for i, j in enumerate(x))), self.scale) for M in (self.a, self.b)))

    def solve(self, t, exclude=None):
        u, v = (t.numerator, t.denominator - t.numerator)
        C = [[u * a + v * b for a, b in zip(A, B)] for A, B in zip(self.a, self.b)]
        if exclude is None:
            return hungarian(C)
        options = (hungarian(C, (i, j)) for i, j in enumerate(exclude))
        return min(options, key=lambda y: sum((C[i][j] for i, j in enumerate(y))))


def boundary(problem, x, side, anchor):
    v = problem.value(x)
    t = Q(side)
    trace = []
    while True:
        y = problem.solve(t)
        a, b = [i - j for i, j in zip(problem.value(y), v)]
        g = scalar((a, b), t)
        need(g <= 0, 'minimum exceeds candidate cost')
        trace.append(dict(weight=str(t), gap=str(g), rival=y, difference=[str(a), str(b)]))
        if g == 0:
            return (t, trace)
        # The newly identified global rival supplies a necessary half-interval.
        z = Q(-b, a - b)
        need(t < z <= anchor if side == 0 else anchor <= z < t, 'cut must advance towards anchor')
        t = z


def gap(problem, x, t):
    y = problem.solve(t, x)
    need(y != x, 'same decision')
    g = scalar(problem.value(y), t) - scalar(problem.value(x), t)
    return (g, y)


def test_small():
    counts = {'candidates': 0, 'unrestricted': 0, 'excluded': 0, 'intervals': 0}
    for model, n in [(Pack, 7), (Assignment, 5)]:
        for seed in range(1, 4):
            problem = model(n, seed)
            if model == Pack:
                X = [list(x) for x in itertools.product((0, 1), repeat=n) if sum((a * b for a, b in zip(x, problem.w))) <= problem.cap]
            else:
                X = [list(x) for x in itertools.permutations(range(n))]
            Y = [problem.value(x) for x in X]
            counts['candidates'] += len(X)
            for t in (Q(0), Q(1, 7), Q(1, 2), Q(3, 5), Q(1)):
                costs = [scalar(f, t) for f in Y]
                best = min(costs)
                need(scalar(problem.value(problem.solve(t)), t) == best, 'small solve')
                counts['unrestricted'] += 1
                for i, x in enumerate(X):
                    g, _ = gap(problem, x, t)
                    need(g == min(costs[:i] + costs[i + 1:]) - costs[i], 'small alternative')
                    counts['excluded'] += 1
                    if costs[i] == best:
                        L, U = (Q(0), Q(1))
                        for a, b in Y:
                            a -= Y[i][0]
                            b -= Y[i][1]
                            if a > b:
                                L = max(L, Q(-b, a - b))
                            if a < b:
                                U = min(U, Q(-b, a - b))
                        need(
                            [boundary(problem, x, k, t)[0] for k in (0, 1)] == [L, U],
                            'small interval'
                        )
                        counts['intervals'] += 1
    return counts


def run():
    checks = test_small()
    rows = []
    for name, model in [('knapsack', Pack), ('assignment', Assignment)]:
        logged, history = [read(name + '_supported', old) for old in (False, True)]
        need(len(logged) == len(history), 'number of rows')
        for case, hist in zip(logged, history):
            n, seed = (case['domain']['size'], case['domain']['generator_seed'])
            problem = model(n, seed, case)
            need(
                case['lam'] == hist['lam']
                and case['separation_calls'] == hist['iters']
                and (case['seed'] == hist['seed'])
                and (n == hist.get('size', hist.get('n'))),
                'historical match'
            )
            need(
                len(hist['repeats_ms']) == 7 and hist['median_ms'] == statistics.median(hist['repeats_ms']),
                'median'
            )
            need(case['proposed'] is True and case['certified'] is False
                 and case['claim'] is None, 'conditional search output')
            need(len(case['trace']) == case['separation_calls'] == case['iters']
                 and case['trace'][-1]['lam'] == case['lam'], 'trace length or final weight')
            x = case['x0']

            def recorded_value(y):
                if model is Pack:
                    return list(map(float, problem.value(y)))
                return [
                    float(np.array([matrix[i][j] / problem.scale for i, j in enumerate(y)]).sum())
                    for matrix in (problem.a, problem.b)
                ]

            need(recorded_value(x) == case['f0'], 'recorded candidate image')
            t = normal(case['lam'])
            anchor = Q(3, 5)
            stored = normal(case['generating_weights'])
            L, low = boundary(problem, x, 0, anchor)
            U, high = boundary(problem, x, 1, anchor)
            need(L < t < U and L <= stored <= U and (L <= anchor <= U), 'benchmark scope')
            observed = {}
            for w in [anchor, stored, t]:
                g, y = gap(problem, x, w)
                need(g >= 0, 'candidate not optimal')
                observed[str(w)] = dict(gap=str(g), alternative=y)
            need(Q(observed[str(t)]['gap']) > 0, 'unexpected recovered tie')
            for call in case['trace']:
                s = normal(call['lam'])
                need(call['f'] == recorded_value(call['x']), 'recorded rival image')
                need(call['difference'] == [a - b for a, b in zip(call['f'], case['f0'])],
                     'recorded image difference')
                need(
                    scalar(problem.value(call['x']), s) == scalar(problem.value(problem.solve(s)), s),
                    'trace'
                )
            rows.append(dict(
                model=name,
                n=n,
                seed=seed,
                x=x,
                recovered=str(t),
                stored=str(stored),
                lower=str(L),
                upper=str(U),
                width=str(U - L),
                edge_distance=str(min(t - L, U - t)),
                calls=len(case['trace']),
                boundary_solves=len(low) + len(high),
                cut_sequence=[low, high],
                alternatives=observed,
                median_ms=hist['median_ms']
            ))
    summary = dict(
        cases=len(rows),
        calls=sum((r['calls'] for r in rows)),
        positive_width=sum((Q(r['width']) > 0 for r in rows)),
        supported_equal=sum((Q(r['lower']) <= Q(1, 2) <= Q(r['upper']) for r in rows)),
        exact_endpoint_supported=sum((Q(r['lower']) == 0 or Q(r['upper']) == 1 for r in rows)),
        endpoint_solves=sum((r['boundary_solves'] for r in rows)),
        recovered_unique=sum((Q(r['alternatives'][r['recovered']]['gap']) > 0 for r in rows)),
        stored_unique=sum((Q(r['alternatives'][r['stored']]['gap']) > 0 for r in rows)),
        intended_unique=sum((Q(r['alternatives']['3/5']['gap']) > 0 for r in rows))
    )
    need(
        (summary['cases'], summary['calls'], summary['endpoint_solves']) == (21, 70, 189),
        'trace counts'
    )
    need(
        (summary['recovered_unique'], summary['stored_unique'], summary['intended_unique']) == (21, 21, 20),
        'uniqueness'
    )
    tied = [r for r in rows if Q(r['alternatives']['3/5']['gap']) == 0]
    need(
        [(r['model'], r['n'], r['seed'], r['lower'], r['upper']) for r in tied] == [('knapsack', 200, 3, '86/153', '3/5')],
        'unique nominal tie'
    )
    return {'small_full_enumeration_checks': checks, 'summary': summary, 'results': rows}


if __name__ == '__main__':
    print(json.dumps(run(), indent=2, allow_nan=False))
