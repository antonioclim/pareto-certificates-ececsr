# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Antonio Clim

"""Exercise the package on rounding, positive weights and extreme display cases."""
from fractions import Fraction as Q
import itertools
import json
from math import gcd
from pathlib import Path
from records import ROOT, read
import sys
import numpy as np

sys.path.insert(0, str(ROOT / 'src'))
import pareto_certificates as pc
from pareto_certificates.instances import assignment_oracles, strict_gap_from_values


def check(condition, label):
    if not condition:
        raise ValueError(label)


check(Path(pc.__file__).resolve() == ROOT / 'src/pareto_certificates/__init__.py', 'local package')


def run():
    out = {}

    # Both criteria use the same binary64 entries. The exact difference of two sums
    # is lost by rounding each sum before doing an exact comparison on the image.
    C = np.full((2, 2), 5.0)
    C[0, 1] = np.nextafter(5.0, 0.0)
    F, sep = assignment_oracles(C, C)
    perms = [np.array(p) for p in itertools.permutations(range(2))]
    rounded = [F(x).tolist() for x in perms]
    exact = [[sum((Q(C[i, j]) for i, j in enumerate(x)))] * 2 for x in perms]
    gap = exact[1][0] - exact[0][0]
    check(gap == -Q(1, 2 ** 50) and rounded == [[10.0, 10.0]] * 2, 'assignment input')
    num = pc.certificate_search(F, sep, rounded[0])
    rx = pc.certify_explicit_support(rounded, 0)
    ex = pc.certify_explicit_support(exact, 0)
    check(
        num['proposed']
        and (not num['certified'])
        and (rx['claim'] == 'pareto_efficient')
        and (ex['reason'] == 'finite_witness_refusal'),
        'assignment outcomes'
    )
    out['aggregated_rows'] = {
        'permutations': [x.tolist() for x in perms],
        'binary64': rounded,
        'exact': exact,
        'exact_difference_per_coordinate': gap,
        'actual_separator': sep(np.array([0.5, 0.5])).tolist(),
        'search': num,
        'rounded_support': rx,
        'exact_support': ex
    }

    # Given the known ratio, use proportional dyadic inputs. The construction
    # assumes the answer and tests the representation of positive weights.
    dom = 2 ** 53
    saved = read('diagnostics')['singleton_family']['cases']
    cases = {(r['m'], r['n']): r for r in saved}
    errors = []
    recovered = 0
    raw_misses = 0
    sample = None
    for m, n in itertools.product(range(1, 21), repeat=2):
        if gcd(m, n) != 1:
            continue
        k = (dom + (m + n) // 2) // (m + n)
        pair = [m * k / dom, n * k / dom]
        check(
            max(m * k, n * k) < dom and all((Q(x) == Q(i * k, dom) for i, x in zip((m, n), pair))),
            'pair representation'
        )
        err = abs(sum(map(Q, pair)) - 1)
        check(err <= Q(m + n, 2 * dom) < Q(1, 10 ** 10), 'sum error bound')
        errors.append(err)
        Y = [[0, 2 * m], [n, m], [2 * n, 0]]
        r = pc.check_linear_certificate(Y, None, 1, pair)
        check(
            r.verdict == 'certifiedParetoEfficient' and r.data['gap_exact'] == '0',
            'positive-weight tie'
        )
        check(r.data['lambda_exact'] == [str(Q(i, m + n)) for i in (m, n)], 'wrong normalised ratio')
        raw = cases[m, n]['raw_pair']
        missed = Q(raw[0]) / sum(map(Q, raw)) != Q(m, m + n)
        check(missed == (cases[m, n]['reason'] == 'repeated_violated_cut'), 'saved raw pair')
        raw_misses += missed
        recovered += 1
        if (m, n) == (1, 2):
            sample = {
                'recorded': raw,
                'dyadic_pair': pair,
                'exact_sum': sum(map(Q, pair)),
                'normalised': r.data['lambda_exact']
            }
    check((len(cases), raw_misses, recovered, errors.count(0)) == (255, 222, 255, 19), 'counts')
    out['known_ratios'] = {
        'recorded_raw_pair_misses': raw_misses,
        'constructed_verified': recovered,
        'raw_sum_exactly_one': errors.count(0),
        'max_raw_sum_error': max(errors),
        'one_third': sample
    }

    # Swap criteria only. Keep the candidate and the order of the three rows fixed.
    def replay(Y):

        def separate(lam):
            a, b = map(Q, lam.tolist())
            return min(range(3), key=lambda j: a * Y[j][0] + b * Y[j][1])
        val = pc.certificate_search(Y.__getitem__, separate, Y[1])
        check(not val['certified'] and val['claim'] is None, 'unconditional result')
        return val

    def classify(vs):
        return sum((int(z['proposed']) for z in vs))
    pair_counts = [0, 0, 0]
    different = []
    for (m, n), record in cases.items():
        if m >= n:
            continue
        Y = [[0, 2 * m], [n, m], [2 * n, 0]]
        trans = [list(reversed(y)) for y in Y]
        r, s = (replay(Y), replay(trans))
        for (x, y), rows, val in [((m, n), Y, r), ((n, m), trans, s)]:
            check(
                val['reason'] == cases[x, y]['reason'] and val['lam'] == cases[x, y]['raw_pair'],
                'reorientation status'
            )
            exact = pc.certify_explicit_support(rows, 1)
            check(
                exact['interval_exact'] == [str(Q(x, x + y))] * 2 and exact['claim'] == 'pareto_efficient',
                'complementary support'
            )
        num = classify([r, s])
        pair_counts[num] += 1
        if num == 1:
            different.append(dict(
                m=m,
                n=n,
                original_reason=r['reason'],
                reversed_reason=s['reason'],
                original_lam=r['lam'],
                reversed_lam=s['lam']
            ))
    check(pair_counts == [104, 14, 9], 'reference environment outcomes')
    out['criterion_order'] = {
        'pairs': sum(pair_counts),
        'neither': pair_counts[0],
        'exactly_one': pair_counts[1],
        'both': pair_counts[2],
        'symmetric_case': cases[1, 1],
        'asymmetric': different
    }
    # Two supplementary software limits outside the reported samples.
    Y = [[0.0, 0.0], [1.0, 1.0 + 3 * 2 ** (-52)]]
    strict = pc.certificate_search(
        Y.__getitem__,
        lambda lam: 0,
        Y[0],
        mode='strict',
        gap_oracle=lambda lam: strict_gap_from_values(Y, Y[0], lam)
    )
    fixed = pc.check_linear_certificate(Y, None, 0, [0.5, 0.5])
    truth = (Q(Y[1][0]) + Q(Y[1][1])) / 4
    check(
        not strict['certified']
        and strict['proposed']
        and (Q(strict['stability_radius']) <= truth)
        and (Q(strict['stability_radius_exact']) == truth)
        and (Q(strict['strict_gap_exact']) == 2 * truth)
        and (Q(fixed.stability_radius) <= truth),
        'conservative radius'
    )
    previous = Q(float(2 * truth)) / 2
    check(previous - truth == Q(1, 2 ** 54), 'effect of rounding the gap before division')
    out['strict_proposal_radius'] = {
        'mathematical_radius': truth,
        'reported_proposal_radius': strict['stability_radius'],
        'excess_if_rounded_early': previous - truth,
        'verified_conservative_radius': fixed.stability_radius,
        'search_certified': strict['certified']
    }
    edge = pc.check_linear_certificate([[1.7e+308], [-1.7e+308]], None, 1, [1.0])
    check(
        edge.verdict == 'certifiedParetoEfficient'
        and edge.gap is None
        and (Q(edge.data['gap_exact']) == 2 * Q(1.7e+308))
        and (edge.data['display_status']['gap'] == 'overflow'),
        'extreme display range'
    )
    out['extreme_display'] = {
        'verdict': edge.verdict,
        'gap_exact': edge.data['gap_exact'],
        'gap': edge.gap,
        'display': edge.data['display_status']['gap']
    }
    return out


if __name__ == '__main__':
    print(json.dumps(run(), indent=2, default=str, allow_nan=False))
