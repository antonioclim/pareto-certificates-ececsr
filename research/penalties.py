# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Antonio Clim

"""Price profiles with one or two active penalties, checked by direct elimination and dual mixtures.
All inputs synthetic. Outcome of interest is (radius, minimum attained).
A row is (price, feature differences relative to the target). The first difference
is time. All other differences are residuals relative to zero. No economic data.
"""
from fractions import Fraction as Q
from itertools import combinations
from math import gcd
from random import Random
from bisect import bisect_right
from collections import Counter
import json
import hashlib


def need(x, reason):
    if not x:
        raise ArithmeticError(reason)


def det(a):
    if not a:
        return 1
    return sum(((1 if j % 2 == 0 else -1) * x * det([row[:j] + row[j + 1:] for row in a[1:]]) for j, x in enumerate(a[0]) if x))


def dual(p, rows, m):
    """Enumerate vertices by support and a basis of binding resource constraints."""
    for k in range(1, min(m + 1, len(rows)) + 1):
        for subset in combinations(range(len(rows)), k):
            sub = [rows[j] for j in subset]
            for cols in combinations(range(m), k - 1):
                a = [[1] * k] + [[z[c] for s, z in sub] for c in cols]
                d = det(a)
                if d == 0:
                    continue
                # Cramer's rule, RHS (1,0,...,0)
                nums = [(-1) ** j * det([r[:j] + r[j + 1:] for r in a[1:]]) for j in range(k)]
                if any((x * d <= 0 for x in nums)):
                    continue
                if any((d * sum((x * z[c] for x, (s, z) in zip(nums, sub))) > 0 for c in range(m))):
                    continue
                avg = Q(sum((x * s for x, (s, z) in zip(nums, sub))), d)
                h = max(Q(0), (p - avg) / 2)
                yield (max((s for s, z in sub)), h, subset, tuple((Q(x, d) for x in nums)))


def profile(vertices, c):
    """Unattained when a maximiser has right slope one, also at zero."""
    r, opened = max([(Q(0), False)] + [(
        min(h, max(0, c - M)),
        0 <= c - M < h
    ) for M, h, j, w in vertices])
    return (r, not opened)


def project(system):
    """Rows a.w+b*e >= rhs. Eliminate w variables using exact integer operations."""
    while len(system[0]) > 2:
        high = [r for r in system if r[0] < 0]
        low = [r for r in system if r[0] > 0]
        raw = [r[1:] for r in system if not r[0]]
        for x in low:
            for y in high:
                raw.append(tuple((x[0] * b - y[0] * a for a, b in zip(x[1:], y[1:]))))
        # Positive rescaling only. Identical normal vectors keep the tightest RHS.
        best = {}
        for row in raw:
            k = gcd(*row) or 1
            lhs = tuple((a // k for a in row[:-1]))
            rhs = row[-1] // k
            if not any(lhs):
                if rhs > 0:
                    return None
            elif lhs not in best or rhs > best[lhs]:
                best[lhs] = rhs
        system = [lhs + (b,) for lhs, b in best.items()]
    return (max((Q(b, a) for a, b in system if a > 0)), min((Q(b, a) for a, b in system if a < 0)))


def primal(p, rows, m, c):
    """No dual witnesses or hull. Branch on every possible final list.
    The target may be set to p-e, since e<=p/2 suffices. For each admitted
    row choose y in [max(0,s-e,p-e-z.w), min(C,s+e)]. Eliminate y directly.
    For omitted rows e > C-s is necessary and sufficient. Scale to integer RHS.
    """
    scale = c.denominator
    C = c.numerator
    P = scale * p
    zeros = (0,) * m
    initial = [zeros + (1, 0), zeros + (-2, -P)]
    initial += [tuple((int(i == j) for i in range(m))) + (0, 0) for j in range(m)]
    best = None
    for mask in range(1 << len(rows)):
        system = initial.copy()
        excluded = []
        for j, (s, z) in enumerate(rows):
            S = scale * s
            if mask >> j & 1:
                system.extend([zeros + (1, S - C), z + (2, P - S), z + (1, P - C)])
            else:
                excluded.append(C - S)
        interval = project(system)
        if interval is None:
            continue
        lo, hi = interval
        opened = bool(excluded) and max(excluded) >= lo
        if opened:
            lo = Q(max(excluded))
        if lo > hi or (opened and lo == hi):
            continue
        candidate = (lo / scale, opened)
        if best is None or candidate < best:
            best = candidate
    need(best is not None, 'missing feasible list at p/2')
    return (best[0], not best[1])


def fixed(p, rows, m):
    """Minimise r for a fixed list by exact enumeration in m+1 dimensions."""
    constraints = [tuple((int(i == j) for j in range(m + 1))) + (0,) for i in range(m + 1)]
    constraints += [z + (2, p - s) for s, z in rows]
    best = None
    for basis in combinations(constraints, m + 1):
        a = [row[:-1] for row in basis]
        den = det(a)
        if not den:
            continue
        nums = [det([r[:j] + (r[-1],) + r[j + 1:-1] for r in basis]) for j in range(m + 1)]
        if any((den * (sum((x * y for x, y in zip(nums, row))) - den * row[-1]) < 0 for row in constraints)):
            continue
        value = (Q(nums[-1], den), tuple((Q(x, den) for x in nums[:-1])))
        if best is None or value < best:
            best = value
    need(best is not None, 'missing fixed LP optimum')
    return best


def prefixes(p, rows, m, vertices):
    """Store constant witnesses for intervals between record increases, including tied starts."""
    heights = [Q(0)]
    starts = []
    lower = [None]
    upper = []
    prev = (Q(0),) * m
    for M in sorted(set((s for s, z in rows))):
        h, w = fixed(p, [(s, z) for s, z in rows if s <= M], m)
        need(h >= heights[-1], 'monotone prefix')
        if h > heights[-1]:
            starts.append(M + heights[-1])
            upper.append(prev)
            lower.append(next((v for v in vertices if v[0] == M and v[1] == h)))
            heights.append(h)
        prev = w
    upper.append(prev)

    def query(c):
        k = bisect_right(starts, c)
        if k == 0:
            return (Q(0), True, upper[0], None)
        M, h, s, weights = lower[k]
        closed = c >= M + h
        return (min(h, c - M), closed, upper[k if closed else k - 1], lower[k])
    return query


def check(p, rows, m, c, certificate):
    r, closed, v, lower = certificate
    need(0 <= 2 * r <= p and len(v) == m and (min(v) >= 0), 'domain')
    for s, z in rows:
        if s + r < c or (closed and s + r == c):
            need(s + 2 * r + sum((x * y for x, y in zip(v, z))) >= p, 'upper certificate')
    if not r and closed:
        return
    M, h, ids, weights = lower
    need(len(ids) == len(weights) <= m + 1 and len(set(ids)) == len(ids), 'support size')
    need(
        min(weights) > 0 and sum(weights) == 1 and (max((rows[j][0] for j in ids)) == M),
        'support validity'
    )
    for l in range(m):
        need(sum((a * rows[j][1][l] for a, j in zip(weights, ids))) <= 0, 'resources')
    avg = sum((a * rows[j][0] for a, j in zip(weights, ids)))
    valid = M + r <= c and p - avg == 2 * r if closed else M + r == c and p - avg > 2 * r
    need(valid, 'lower certificate')


def sharp(m):
    # Target time may be set to 2. Penalty residuals at the target are zero.
    M = 8 + m
    rows = [(7, tuple((int(i == j) for j in range(m)))) for i in range(m)] + [(M, (-1,) * m)]
    return (10, rows)


def run(q):
    m = q + 1
    rng = Random(170100 + q)
    digest = hashlib.sha256()
    cases = [
        sharp(m),
        (0, []),
        (0, [(0, (0,) * m)]),
        (3, [(2, (1,) * m)]),
        (7, [(0, (0,) * m)] * 3),
        (4, [(1, (-1,) * m), (1, (1,) * m), (4, (0,) * m)])
    ]
    for k in range(96):
        p = rng.randint(0, 12)
        rows = [(
            rng.randint(0, 16),
            tuple((rng.randint(-2, 3) for _ in range(m)))
        ) for j in range(2 + k % 4)]
        cases.append((p, rows))
    counts = Counter()
    witness = []
    for case, (p, rows) in enumerate(cases):
        vertices = sorted(set(dual(p, rows, m)))
        query = prefixes(p, rows, m, vertices)
        counts['prefix_programmes'] += len({s for s, z in rows})
        counts['catalogues'] += 1
        counts['empty_dual'] += int(not vertices)
        counts['vertices'] += len(vertices)
        counts['full_support_vertices'] += sum((len(s) == m + 1 for _, _, s, w in vertices))
        # All potential breakpoints, including intersections of one plateau and another ramp.
        breaks = sorted({Q(p), Q(p + 20)} | {Q(M) + a for M, _, _, _ in vertices for a in [Q(0)] + [v[1] for v in vertices] if M + a >= p})
        caps = set(breaks) | {(a + b) / 2 for a, b in zip(breaks, breaks[1:])}
        if case == 0:
            M = m + 8
            special = {Q(M), Q(M + 1) - Q(1, 2 * m), Q(M + 1)}
            caps.update(special | {Q(M + 1) + Q(z, 10 ** 40) for z in (-1, 1)})
        for c in sorted(caps):
            expected = profile(vertices, c)
            observed = primal(p, rows, m, c)
            need(expected == observed, ('disagreement', case, q, p, rows, c, expected, observed))
            certificate = query(c)
            check(p, rows, m, c, certificate)
            need(certificate[:2] == observed, 'prefix witness disagreement')
            counts['certificates'] += 1
            r, closed = observed
            counts['comparisons'] += 1
            counts['branches'] += 1 << len(rows)
            counts['open'] += int(not closed)
            counts['open_zero'] += int(not closed and (not r))

            # A support suffices at r if the lower bound is tight (closed)
            # or strictly violated at r (open) and all its rivals still remain.
            if r > 0 or not closed:
                cardinality = min((len(s) for M, h, s, w in vertices if M + r <= c and (closed and h == r or (not closed and h > r))))
                counts['max_size_necessary'] += int(cardinality == m + 1)
                if case == 0 and c in special:
                    if c != m + 8:
                        need(cardinality == m + 1, 'improper sharpness')
                    witness.append(dict(cap=c, radius=r, attained=closed, required_support=cardinality))
            digest.update((json.dumps(
                [p, rows, str(c), str(r), closed],
                separators=(',', ':')
            ) + '\n').encode())
    return dict(
        q=q,
        counts=counts,
        ordered_sha256=digest.hexdigest(),
        sharp_case=cases[0],
        probes=witness
    )


if __name__ == '__main__':
    print(json.dumps([run(1), run(2)], default=str, indent=2, sort_keys=True))
