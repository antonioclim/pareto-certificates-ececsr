# SPDX-License-Identifier: LicenseRef-Proprietary-Research-Reproducibility-1.0
# Copyright (c) 2026 Antonio Clim. All rights reserved.
# See LICENSE.txt for permitted scholarly reproducibility use.

"""Metamorphic and property tests tying the code to the manuscript theorems."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

import numpy as np

from pareto_certificates.core import (
    check_linear_certificate,
    pareto_status,
    chebyshev_certificate,
    check_chebyshev_certificate,
    nondominated_indices,
)
from pareto_certificates.search import certificate_search

rng = np.random.default_rng(2026)


def test_theorem1_certificate_implies_weak_pareto():
    confirmed = 0
    for _ in range(500):
        n, p = int(rng.integers(3, 12)), int(rng.integers(2, 5))
        F = rng.normal(size=(n, p))
        lam = rng.dirichlet(np.ones(p))
        idx0 = int(np.argmin(F @ lam))
        res = check_linear_certificate(F, None, idx0, lam)
        if res.verdict in {"certifiedWeakPareto", "certifiedParetoEfficient"}:
            weak, eff, *_ = pareto_status(F, F[idx0])
            assert weak
            if res.verdict == "certifiedParetoEfficient":
                assert eff
            confirmed += 1
    assert confirmed > 0


def test_lemma1_multipliers_redundant_over_K0():
    for _ in range(300):
        n, p, m = int(rng.integers(3, 10)), int(rng.integers(2, 4)), int(rng.integers(1, 4))
        F = rng.normal(size=(n, p))
        G = rng.normal(size=(n, m))
        feas = np.all(G <= 1e-12, axis=1)
        if feas.sum() < 2:
            continue
        rows = np.where(feas)[0]
        idx = int(rng.choice(rows))
        # Force at least one active constraint at the candidate.
        G[idx, int(rng.integers(0, m))] = 0.0
        lam = rng.dirichlet(np.ones(p))
        Ff, Gf = F[rows], G[rows]
        i0 = int(np.where(rows == idx)[0][0])
        active = [j for j in range(m) if abs(Gf[i0, j]) <= 1e-12]
        mu = rng.uniform(0, 2, size=len(active))
        with_mu = check_linear_certificate(Ff, Gf, i0, lam, mu=mu, active=active)
        if with_mu.verdict.startswith("certified"):
            without = check_linear_certificate(Ff, None, i0, lam)
            assert without.verdict.startswith("certified")


def test_chebyshev_completeness_on_full_image():
    for _ in range(200):
        n, p = int(rng.integers(4, 14)), int(rng.integers(2, 5))
        Y = np.unique(rng.uniform(0, 10, size=(n, p)), axis=0)
        for k in nondominated_indices(Y):
            r, w, rho, delta, Delta0, rho_bound = chebyshev_certificate(Y, k)
            assert delta > 0
            assert rho > 0
            if np.isfinite(rho_bound):
                assert rho < rho_bound
            res = check_chebyshev_certificate(Y, k, r, w, rho)
            assert res.verdict == "certifiedParetoEfficient"


def test_chebyshev_rejects_dominated_point_on_full_image():
    Y = np.array([[0.0, 0.0], [1.0, 1.0], [0.5, 2.0]], dtype=float)
    r, w, rho, delta, Delta0, rho_bound = chebyshev_certificate(Y, 1)
    assert rho == 0.0 or delta <= 0.0


def test_proposition1_stability_radius():
    for _ in range(300):
        n, p = int(rng.integers(3, 10)), int(rng.integers(2, 4))
        F = rng.normal(size=(n, p))
        lam = rng.dirichlet(np.ones(p))
        idx0 = int(np.argmin(F @ lam))
        res = check_linear_certificate(F, None, idx0, lam)
        if not res.verdict.startswith("certified") or res.stability_radius in (None, 0.0):
            continue
        eps = 0.99 * res.stability_radius
        Ft = F + rng.uniform(-eps, eps, size=F.shape)
        res2 = check_linear_certificate(Ft, None, idx0, lam)
        assert res2.verdict.startswith("certified")


def test_zero_margin_weak_certificate_not_refused():
    Y = np.array([[-2.0, -2.0], [-2.0, -1.0], [-2.0, 0.0]])
    F_of = lambda i: Y[int(i)]
    separate = lambda lam: int(np.argmin(Y @ lam))
    out = certificate_search(F_of, separate, Y[1], mode="weak")
    assert out["certified"] is True
    assert out["claim"] == "weak_pareto"
    out_strict = certificate_search(F_of, separate, Y[1], mode="strict", gap_oracle=lambda lam: 0.0)
    assert out_strict["certified"] is False
    assert out_strict["reason"] == "no_strict_gap_certificate"


def test_refusal_is_not_domination_and_chebyshev_certifies():
    Y = np.array([[0.0, 1.0], [1.0, 0.0], [0.6, 0.6]])
    F_of = lambda i: Y[int(i)]
    separate = lambda lam: int(np.argmin(Y @ lam))
    out = certificate_search(F_of, separate, Y[2], mode="weak")
    assert out["certified"] is False and out["witness"] is not None
    weak, eff, *_ = pareto_status(Y, Y[2])
    assert weak and eff
    r, w, rho, *_ = chebyshev_certificate(Y, 2)
    res = check_chebyshev_certificate(Y, 2, r, w, rho)
    assert res.verdict == "certifiedParetoEfficient"


def test_invalid_inputs_rejected():
    F = np.array([[0.0, 1.0], [1.0, 0.0]])
    assert check_linear_certificate(F, None, 0, [0.7, 0.7]).verdict == "invalidInput"
    assert check_linear_certificate(F, None, 0, [-0.1, 1.1]).verdict == "invalidInput"
