# SPDX-License-Identifier: LicenseRef-Proprietary-Research-Reproducibility-1.0
# Copyright (c) 2026 Antonio Clim. All rights reserved.
# See LICENSE.txt for permitted scholarly reproducibility use.

"""Proposition 2: parametric certificate for a ratio objective on a knapsack instance."""
import numpy as np
from _common import save
from pareto_certificates.instances import bi_knapsack, dp_knapsack
from pareto_certificates.fractional import parametric_certificate
from itertools import product as iproduct

def main():
    v1, v2, w, cap = bi_knapsack(10, 1)
    X = np.array(list(iproduct([0, 1], repeat=10)))
    feas = [x for x in X if (x @ w) <= cap and (x @ v2) > 0]
    N = lambda x: -(x @ v1)            # minimise -value1 per unit of value2
    D = lambda x: float(x @ v2)
    best = min(feas, key=lambda x: N(x) / D(x))
    out = parametric_certificate(N, D, feas, best)
    print(f"r0={out['r0']:.4f} certified={out['certified']} min_P={out['min_parametric_value']:.2e}")
    save("fractional.json", out)

if __name__ == "__main__":
    main()
