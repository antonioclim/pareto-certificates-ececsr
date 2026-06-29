# SPDX-License-Identifier: LicenseRef-Proprietary-Research-Reproducibility-1.0
# Copyright (c) 2026 Antonio Clim. All rights reserved.
# See LICENSE.txt for permitted scholarly reproducibility use.

"""Table 3: certificate search for supported candidates on bi-objective assignment."""
import numpy as np
from scipy.optimize import linear_sum_assignment

from _common import save, median_ms
from pareto_certificates.instances import bi_assignment, assignment_oracles
from pareto_certificates.search import certificate_search


def main():
    rows = []
    for size in [10, 20, 40]:
        for seed in [1, 2, 3]:
            C1, C2 = bi_assignment(size, 100 + seed)
            F_of, sep = assignment_oracles(C1, C2)
            _, p0 = linear_sum_assignment(0.6 * C1 + 0.4 * C2)
            out, ms, raw = median_ms(lambda: certificate_search(F_of, sep, F_of(p0), mode="weak"), repeats=7)
            row = dict(size=size, seed=seed, median_ms=ms, repeats_ms=raw, **out)
            rows.append(row)
            print(f"size={size:3d} seed={seed} certified={out['certified']} claim={out.get('claim')} cuts={out['iters']} median={ms}ms")
    save("assignment_supported.json", rows)


if __name__ == "__main__":
    main()
