# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Antonio Clim

"""Historical experiment. Linear support, refusal witnesses and Chebyshev certificates."""
import numpy as np

from _common import __version__, candidate, domain, recorded_search, save
from pareto_certificates.core import chebyshev_certificate, check_chebyshev_certificate
from pareto_certificates.instances import bi_knapsack, enumerate_knapsack, knapsack_oracles
from pareto_certificates.support import support_bounds

N = 14
CHEB_TOL = 1e-12


def image_and_frontier(seed):
    v1, v2, w, cap = bi_knapsack(N, seed)
    decisions, values = enumerate_knapsack(v1, v2, w, cap)
    # First lexicographic decision for each distinct image vector.
    Y, first = np.unique(values, axis=0, return_index=True)
    # In lexicographic order, exactly the strict records in the second
    # coordinate are nondominated. All coordinates in this experiment are integers.
    frontier = []
    best = np.inf
    for i, (_, y) in enumerate(Y):
        if y < best:
            frontier.append(i)
            best = y
    bounds = []
    unsupported = []
    for i in frontier:
        lo, hi = support_bounds(Y, i)
        bounds.append(dict(point=Y[i].tolist(), lower=str(lo), upper=str(hi), supported=lo <= hi))
        if lo > hi:
            unsupported.append(i)
    return (v1, v2, w, cap), Y, decisions[first], len(decisions), bounds, unsupported


def main():
    rows = []
    for seed in [3, 4, 5]:
        data, Y, representatives, n_feas, bounds, unsupported = image_and_frontier(seed)
        spec = domain("knapsack", seed, *data)
        F_of, sep = knapsack_oracles(*data)
        cheb_ok = 0
        cheb_details = []
        for i in unsupported:
            r, weights, rho, delta, Delta0, bound = chebyshev_certificate(Y, i, tol=CHEB_TOL)
            res = check_chebyshev_certificate(Y, i, r, weights, rho, tol=CHEB_TOL)
            cheb_ok += int(res.verdict == "certifiedParetoEfficient")
            cheb_details.append(dict(
                **candidate(spec, representatives[i], Y[i], CHEB_TOL), point=Y[i].tolist(),
                r=r.tolist(), w=weights.tolist(), rho=float(rho), delta=float(delta),
                Delta0=float(Delta0), rho_bound=float(bound) if np.isfinite(bound) else None,
                cheb_gap=res.gap, cheb_gap_binary_exact=res.data["gap_exact"], verdict=res.verdict))
        lin = []
        for i in unsupported[:2]:
            out = recorded_search(spec, representatives[i], F_of, sep)
            lin.append(dict(point=Y[i].tolist(), cuts=out["cuts_added"], **out))
        rows.append(dict(
            kit_version=__version__, seed=seed, domain=spec, feasible_decisions=n_feas,
            full_image_size=len(Y), nondominated=len(bounds), supported=len(bounds) - len(unsupported),
            unsupported=len(unsupported), support_bounds=bounds,
            selection="first two unsupported points in lexicographic order, first binary preimage of each point",
            linear_runs=lin, chebyshev_certified_full_image=cheb_ok,
            chebyshev_total=len(unsupported), chebyshev_details=cheb_details))
        refusals = sum(row["reason"] == "finite_witness_refusal" for row in lin)
        print(f"seed={seed} |Y|={len(Y)} |ND|={len(bounds)} unsupported={len(unsupported)} "
              f"linear_refusals={refusals}/{len(lin)} Chebyshev_full_image={cheb_ok}/{len(unsupported)}")
    save("negative_control.json", rows)


if __name__ == "__main__":
    main()
