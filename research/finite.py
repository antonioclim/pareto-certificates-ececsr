# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Antonio Clim

"""Small finite tests of the mathematical rules. No package solvers are used."""
from fractions import Fraction as Q
from itertools import product
from collections import Counter
import json
from functools import lru_cache
from records import require


def points(k):
    seq = list(product(*[range(size) for size in k]))
    for y in seq:
        rivals = [z for z in seq if z != y]
        for mask in range(1 << len(rivals)):
            yield (y, tuple((z for j, z in enumerate(rivals) if mask >> j & 1)))


def dom(y, z):
    return z != y and all((u <= v for u, v in zip(z, y)))


def scalar(d, t):
    return d[0] * t + d[1] * (1 - t)


def interval(D):
    lo, hi = (Q(0), Q(1))
    for a, b in D:
        if a == b:
            if a < 0:
                return None
        elif a > b:
            lo = max(lo, Q(-b, a - b))
        else:
            hi = min(hi, Q(-b, a - b))
    return (lo, hi) if lo <= hi else None


@lru_cache(None)
def master(C):
    if not C:
        return (Q(1, 2),)

    # The minimum of affine functions is a concave polyhedral function of t.
    # If a maximising plateau exists, use its endpoints. No sampling.
    ts = {Q(0), Q(1)}
    for a, b in C:
        for c, d in C:
            z = a - b - c + d
            if z and 0 <= Q(d - b, z) <= 1:
                ts.add(Q(d - b, z))
    margins = {t: min((scalar(u, t) for u in C)) for t in ts}
    tmax = max(margins.values())
    return tuple((k for k in ts if margins[k] == tmax)) if tmax >= 0 else ()


def path(D):

    @lru_cache(None)
    def step(C):
        opt = master(C)
        if not opt:
            require(interval(D) is None, 'interval(D) is None')
            return 0
        longest = 0
        for t in opt:
            mini = min([Q(0)] + [scalar(z, t) for z in D])
            if mini == 0:
                require(interval(D) is not None, 'interval(D) is not None')
                longest = max(longest, 1)
            else:
                for z in D:
                    if scalar(z, t) == mini:
                        require(z not in C, 'a violated cut was repeated')
                        longest = max(longest, 1 + step(tuple(sorted(C + (z,)))))
        return longest
    return step(())


def check():
    out = Counter()
    for p, k in [(2, (3, 4)), (3, (2, 2, 2))]:
        for y, S in points(k):
            out['positions_p' + str(p)] += 1
            efficient = not any((dom(y, z) for z in S))
            if p == 2:
                D = tuple(((a - y[0], b - y[1]) for a, b in S))
                I = interval(D)
                if I:
                    lo, hi = I
                    t = (lo + hi) / 2
                    require((lo < 1 and hi > 0) == efficient, '(lo<1 and hi>0)==efficient')
                    require(all((scalar(z, t) >= 0 for z in D)), 'all(scalar(z,t)>=0 for z in D)')
                    if not efficient:
                        require(lo == hi, 'lo==hi')
                        a = 0 if lo == 0 else 1
                        require(
                            any((z[a] < 0 and z[1 - a] == 0 for z in D)),
                            'any(z[a]<0 and z[1-a]==0 for z in D)'
                        )
                    out['non_empty_' + ('efficient' if efficient else 'dominated')] += 1
                else:
                    out['empty_' + ('efficient' if efficient else 'dominated')] += 1
                m = path(D)
                require(m <= 1 + len(D), 'm<=1+len(D)')
                out['max_separation_calls_seen'] = max(m, out['max_separation_calls_seen'])
                out['master_checked'] += 1
            if not S:
                out['singletons'] += 1
                continue
            # The vector r with all coordinates -1 is strictly utopian on each grid.
            B = lambda z: max((Q(v + 1, u + 1) for u, v in zip(y, z)))
            delta = min((B(z) - 1 for z in S))
            dmax = max((abs(sum(z) - sum(y)) for z in S))
            require((delta > 0) == efficient, '(delta>0)==efficient')
            if efficient:
                rho = Q(7) if dmax == 0 else delta / (2 * dmax)
                g = min((B(z) - 1 + rho * (sum(z) - sum(y)) for z in S))
                require(g > 0 and g >= delta - rho * dmax, 'g>0 and g>=delta-rho*dmax')
                out['strict_Chebyshev_delta0zero' if dmax == 0 else 'strict_Chebyshev_delta0positive'] += 1
            else:
                require(
                    any((B(z) <= 1 and sum(z) < sum(y) for z in S)),
                    'any(B(z)<=1 and sum(z)<sum(y) for z in S)'
                )
                out['dominated_excluded'] += 1
    # Cautionary examples.
    require(interval(((-1, 0),)) == (0, 0), 'interval(((-1,0),))==(0,0)')
    require(interval(((-6, 4),)) == (0, Q(2, 5)), 'interval(((-6,4),))==(0,Q(2,5))')
    require(
        interval(((-1, -1),)) is None and (not master(((-1, -1),))),
        'interval(((-1,-1),)) is None and not master(((-1,-1),))'
    )
    require(interval(((1, -1), (-1, 0))) is None, 'interval(((1,-1),(-1,0))) is None')

    # Sharpness of the strict augmentation threshold.
    # y=(0,2), z=(1,0), r=(-1,-1), alpha=1, w=(1,1/3).
    B = lambda x: max(x[0] + 1, Q(x[1] + 1, 3))
    y, z = ((0, 2), (1, 0))
    require(B(z) - B(y) == 1 and sum(y) - sum(z) == 1, 'B(z)-B(y)==1 and sum(y)-sum(z)==1')
    require(B(z) + sum(z) == B(y) + sum(y), 'B(z)+sum(z)==B(y)+sum(y)')

    # Positive radius does not characterise Pareto stability.
    # y=(0,0), z=(2,0), equal weights, margin=1. Symmetric eps=1/2.
    require(
        scalar((1, -1), Q(1, 2)) == 0 and (not dom((0, 0), (1, -1))),
        'scalar((1,-1),Q(1,2))==0 and not dom((0,0),(1,-1))'
    )
    return dict(sorted(out.items()))


if __name__ == '__main__':
    print(json.dumps(check(), indent=2, sort_keys=True))
