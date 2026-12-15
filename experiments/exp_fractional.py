# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Antonio Clim

"""Historical experiment. Single-ratio comparison on the positive-denominator domain."""
from fractions import Fraction

from _common import candidate, domain, save
from pareto_certificates.instances import bi_knapsack, enumerate_knapsack
from pareto_certificates.fractional import parametric_certificate


def main():
    data = bi_knapsack(10, 1)
    v1, v2, _, _ = data
    X, _ = enumerate_knapsack(*data)
    feas = [x for x in X if (x @ v2) > 0]

    def numerator(x):
        return -int(x @ v1)

    def denominator(x):
        return int(x @ v2)

    def ratio(x):
        return Fraction(numerator(x), denominator(x))

    best = min(feas, key=ratio)
    out = parametric_certificate(numerator, denominator, feas, best)
    print(f"r0={out['r0']:.4f} certified={out['certified']} min_P={out['min_parametric_value']:.2e}")
    save("fractional.json", dict(
        **candidate(domain("fractional", 1, *data), best, [out["r0"]], 0.0),
        seed=1, feasible_decisions=len(feas), numerator=numerator(best),
        denominator=denominator(best), exact_ratio=str(ratio(best)), **out))


if __name__ == "__main__":
    main()
