# SPDX-License-Identifier: LicenseRef-Proprietary-Research-Reproducibility-1.0
# Copyright (c) 2026 Antonio Clim. All rights reserved.
# See LICENSE.txt for permitted scholarly reproducibility use.

"""Table 2: unsupported efficient points -- linear refusal, Chebyshev certification."""
from itertools import product as iproduct

import numpy as np

from _common import save, median_ms
from pareto_certificates.core import chebyshev_certificate, check_chebyshev_certificate, nondominated_indices
from pareto_certificates.instances import bi_knapsack, knapsack_oracles
from pareto_certificates.search import certificate_search

N = 14


def image_and_frontier(seed):
    v1, v2, w, cap = bi_knapsack(N, seed)
    X = np.array(list(iproduct([0, 1], repeat=N)), dtype=int)
    feas = X[(X @ w) <= cap]
    V = np.column_stack([-(feas @ v1), -(feas @ v2)]).astype(float)
    Vu = np.unique(V, axis=0)
    nd_idx = nondominated_indices(Vu)
    nd = Vu[nd_idx]
    # Supported-point diagnostic on the nondominated image.
    supported = set()
    for l1 in np.linspace(0.0005, 0.9995, 4999):
        lam = np.array([l1, 1.0 - l1])
        sv = nd @ lam
        m = sv.min()
        for k in np.where(sv <= m + 1e-9)[0]:
            supported.add(int(k))
    unsup = [k for k in range(len(nd)) if k not in supported]
    return v1, v2, w, cap, Vu, nd, nd_idx, supported, unsup


def main():
    rows = []
    for seed in [3, 4, 5]:
        v1, v2, w, cap, Vu, nd, nd_idx, sup, unsup = image_and_frontier(seed)
        F_of, sep = knapsack_oracles(v1, v2, w, cap)
        cheb_ok = 0
        cheb_details = []
        for k in unsup:
            # Construct and verify against the full feasible image, not merely the frontier.
            idx_full = int(np.where(np.all(np.isclose(Vu, nd[k]), axis=1))[0][0])
            r, wgt, rho, delta, Delta0, rho_bound = chebyshev_certificate(Vu, idx_full)
            res = check_chebyshev_certificate(Vu, idx_full, r, wgt, rho)
            cheb_ok += int(res.verdict == "certifiedParetoEfficient")
            cheb_details.append(dict(point=nd[k].tolist(), rho=float(rho), delta=float(delta),
                                     Delta0=float(Delta0), rho_bound=float(rho_bound) if np.isfinite(rho_bound) else None,
                                     cheb_gap=res.gap, verdict=res.verdict))
        lin = []
        for k in unsup[:2]:
            out, ms, raw = median_ms(lambda k=k: certificate_search(F_of, sep, nd[k], mode="weak"), repeats=7)
            lin.append(dict(point=nd[k].tolist(), certified=out["certified"], reason=out["reason"],
                            cuts=out["iters"], median_ms=ms, repeats_ms=raw,
                            witness=out["witness"]))
        rows.append(dict(seed=seed, full_image_size=len(Vu), nondominated=len(nd),
                         supported=len(sup), unsupported=len(unsup), linear_runs=lin,
                         chebyshev_certified_full_image=cheb_ok,
                         chebyshev_total=len(unsup), chebyshev_details=cheb_details))
        print(f"seed={seed} |Y|={len(Vu)} |ND|={len(nd)} unsupported={len(unsup)} "
              f"linear_refusals={sum(1 for r_ in lin if not r_['certified'])}/{len(lin)} "
              f"Chebyshev_full_image={cheb_ok}/{len(unsup)}")
    save("negative_control.json", rows)


if __name__ == "__main__":
    main()
