# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Antonio Clim

"""Historical experiment. Decision-level gap and perturbations of a finite value table."""
import numpy as np

from _common import candidate, domain, save
from pareto_certificates.core import check_linear_certificate
from pareto_certificates.instances import bi_knapsack, dp_knapsack, enumerate_knapsack

LINEAR_TOL = 1e-10


def main():
    rng = np.random.default_rng(7)
    data = bi_knapsack(12, 2)
    v1, v2, w, cap = data
    feas, F_vals = enumerate_knapsack(*data)
    x0 = dp_knapsack(0.6 * v1 + 0.4 * v2, w, cap)
    idx0 = int(np.flatnonzero(np.all(feas == x0, axis=1))[0])
    lam = [0.6, 0.4]
    res = check_linear_certificate(F_vals, None, idx0, lam, tol=LINEAR_TOL)
    if res.verdict != "certifiedParetoEfficient":
        raise RuntimeError(f"baseline rejected: {res.verdict}")
    gamma = float(res.gap)
    radius = float(res.stability_radius)
    survived = 0
    eps = 0.99 * radius
    for _ in range(1000):
        Ft = F_vals + rng.uniform(-eps, eps, size=F_vals.shape)
        r2 = check_linear_certificate(Ft, None, idx0, lam, tol=LINEAR_TOL)
        if r2.verdict == "certifiedParetoEfficient" and r2.gap is not None and r2.gap > 0:
            survived += 1
    print(f"gamma={gamma:.6f} radius={radius:.6f} survived={survived}/1000 within-radius perturbations")
    save("stability.json", dict(
        **candidate(domain("knapsack", 2, *data), x0, F_vals[idx0], LINEAR_TOL),
        seed=2, feasible_decisions=len(feas), perturbation_seed=7,
        gamma=gamma, gamma_binary_exact=res.data["gap_exact"], stability_radius=radius, epsilon=eps, trials=1000,
        survived=survived, failed=1000 - survived, lambda_used=lam))


if __name__ == "__main__":
    main()
