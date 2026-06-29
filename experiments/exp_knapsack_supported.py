# SPDX-License-Identifier: LicenseRef-Proprietary-Research-Reproducibility-1.0
# Copyright (c) 2026 Antonio Clim. All rights reserved.
# See LICENSE.txt for permitted scholarly reproducibility use.

"""Table 1: certificate search for supported candidates on bi-objective knapsack."""
from _common import save, median_ms
from pareto_certificates.instances import bi_knapsack, dp_knapsack, knapsack_oracles
from pareto_certificates.search import certificate_search


def main():
    rows = []
    for n in [20, 50, 100, 200]:
        for seed in [1, 2, 3]:
            v1, v2, w, cap = bi_knapsack(n, seed)
            F_of, sep = knapsack_oracles(v1, v2, w, cap)
            x0 = dp_knapsack(0.6 * v1 + 0.4 * v2, w, cap)
            out, ms, raw = median_ms(lambda: certificate_search(F_of, sep, F_of(x0), mode="weak"), repeats=7)
            row = dict(n=n, seed=seed, median_ms=ms, repeats_ms=raw, **out)
            rows.append(row)
            print(f"n={n:4d} seed={seed} certified={out['certified']} claim={out.get('claim')} cuts={out['iters']} median={ms}ms")
    save("knapsack_supported.json", rows)


if __name__ == "__main__":
    main()
