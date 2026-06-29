# SPDX-License-Identifier: LicenseRef-Proprietary-Research-Reproducibility-1.0
# Copyright (c) 2026 Antonio Clim. All rights reserved.
# See LICENSE.txt for permitted scholarly reproducibility use.

"""Strict gap and the stability-radius proposition on a concrete finite instance."""
from itertools import product as iproduct

import numpy as np

from _common import save
from pareto_certificates.core import check_linear_certificate
from pareto_certificates.instances import bi_knapsack, dp_knapsack


def main():
    rng = np.random.default_rng(7)
    v1, v2, w, cap = bi_knapsack(12, 2)
    X = np.array(list(iproduct([0, 1], repeat=12)), dtype=int)
    feas = X[(X @ w) <= cap]
    F_vals = np.column_stack([-(feas @ v1), -(feas @ v2)]).astype(float)
    x0 = dp_knapsack(0.6 * v1 + 0.4 * v2, w, cap)
    idx0 = int(np.where(np.all(feas == x0, axis=1))[0][0])
    lam = [0.6, 0.4]
    res = check_linear_certificate(F_vals, None, idx0, lam)
    assert res.verdict == "certifiedParetoEfficient"
    gamma = float(res.gap)
    radius = float(res.stability_radius)
    survived = 0
    failed = 0
    for _ in range(1000):
        eps = 0.99 * radius
        Ft = F_vals + rng.uniform(-eps, eps, size=F_vals.shape)
        r2 = check_linear_certificate(Ft, None, idx0, lam)
        if r2.verdict == "certifiedParetoEfficient":
            survived += 1
        else:
            failed += 1
    print(f"gamma={gamma:.6f} radius={radius:.6f} survived={survived}/1000 within-radius perturbations")
    save("stability.json", dict(gamma=gamma, stability_radius=radius, trials=1000,
                                survived=survived, failed=failed, lambda_used=lam))


if __name__ == "__main__":
    main()
