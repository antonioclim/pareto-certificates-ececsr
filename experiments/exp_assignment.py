# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Antonio Clim

"""Historical experiment. Supported candidates, two independent uniform [1,50) cost matrices."""
from scipy.optimize import linear_sum_assignment

from _common import domain, recorded_search, save
from pareto_certificates.instances import bi_assignment, assignment_oracles


def main():
    rows = []
    for size in [10, 20, 40]:
        for seed in [1, 2, 3]:
            # Keep the original label in 'seed' and the actual seed in 'domain'.
            C1, C2 = bi_assignment(size, 100 + seed)
            spec = domain("assignment", 100 + seed, C1, C2)
            F_of, sep = assignment_oracles(C1, C2)
            _, p0 = linear_sum_assignment(0.6 * C1 + 0.4 * C2)
            out = recorded_search(spec, p0, F_of, sep)
            rows.append(dict(size=size, seed=seed, generating_weights=[0.6, 0.4],
                             selection="scipy.optimize.linear_sum_assignment, stored permutation", **out))
            print(f"size={size:3d} generator_seed={seed+100} proposed={out['proposed']} "
                  f"calls={out['separation_calls']} cuts={out['cuts_added']} median={out['median_ms']}ms")
    save("assignment_supported.json", rows)


if __name__ == "__main__":
    main()
