# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Antonio Clim

"""Historical experiment. Certificate search for supported bi-objective knapsack candidates."""
from _common import domain, recorded_search, save
from pareto_certificates.instances import bi_knapsack, dp_knapsack, knapsack_oracles


def main():
    rows = []
    for n in [20, 50, 100, 200]:
        for seed in [1, 2, 3]:
            v1, v2, w, cap = bi_knapsack(n, seed)
            spec = domain("knapsack", seed, v1, v2, w, cap)
            F_of, sep = knapsack_oracles(v1, v2, w, cap)
            x0 = dp_knapsack(0.6 * v1 + 0.4 * v2, w, cap)
            out = recorded_search(spec, x0, F_of, sep)
            rows.append(dict(n=n, seed=seed, generating_weights=[0.6, 0.4],
                             selection="binary64 DP, omit current item on ties", **out))
            print(f"n={n:4d} seed={seed} proposed={out['proposed']} "
                  f"calls={out['separation_calls']} cuts={out['cuts_added']} median={out['median_ms']}ms")
    save("knapsack_supported.json", rows)


if __name__ == "__main__":
    main()
