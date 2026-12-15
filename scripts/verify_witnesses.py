#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Antonio Clim

"""Audit five primary experiment logs and bind all eight input digests.

Python >= 3.11 and NumPy. Example from the root of the kit:
    python -B scripts/verify_witnesses.py --results results --out ../audit.json

Scope: these fixed synthetic instances and the saved logical search traces.
NumPy supplies the same pseudo-random data source. Each optimality check uses
independent code. No assertion depends on Python's optimisation flags. Candidate
generation and the stability theorem use the intended ratio 3:2. Logged search
weights and assignment entries are treated as the exact rationals denoted by
their binary64 values. The weights may be divided by their exact sum, which
does not change optimality. Small display tolerances apply only to numerical
fields, never to the sign of a support, optimality or strict-gap test.

The checks establish the mathematical outcomes for the supplied decisions and
weights. Only this separate evidence record upgrades a numerical proposal to a
certificate for the regenerated domain. Selection labels are checked against
the specified protocols. They do not prove execution provenance, the LP
solver's internal steps, other instances or the correctness of all code paths.
The trace is one replay per search. For timed repetitions only the consistency
of the reported median is checked. The three supplementary files undergo separate independent checks in check_exports.py.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import sys
from fractions import Fraction as Q
from pathlib import Path

import numpy as np

sys.dont_write_bytecode = True
from record_io import ROOT, VERSION, check_median, read_logs, decode

SELECTION = {
    "knapsack": "binary64 DP, omit current item on ties",
    "assignment": "scipy.optimize.linear_sum_assignment, stored permutation",
    "negative": "first two unsupported points in lexicographic order, first binary preimage of each point",
}
CANDIDATE = "kit_version domain tolerance x0 f0 "
SEARCH = (CANDIDATE + "certified proposed claim conditional_claim reason scope iters "
          "separation_calls cuts_added lam separator_value strict_gap stability_radius "
          "master_margin witness trace median_ms repeats_ms ")


def require(condition, message):
    if not condition:
        raise ValueError(message)


def schema(row, keys):
    """Reject missing, extra or conflicting fields in the reference logs."""
    require(type(row) is dict, "record must be a JSON object")
    delta = set(row) ^ set(keys.split())
    require(not delta, f"unexpected or missing fields: {sorted(delta)}")


def numeric_list(values, size):
    return (type(values) is list and len(values) == size
            and all(type(x) in (float, int) for x in values))


def close(x, expected, tolerance=1e-12):
    # 1e-12 is for derived quantities with binary64 rounding in these logs.
    require(type(x) in (float, int) and math.isclose(x, expected, abs_tol=tolerance, rel_tol=0),
            f"observed {x!r}, expected {expected} within {tolerance}")


def read(folder, stem, hashes):
    raw = (folder / (stem + ".json")).read_bytes()
    obj = decode(raw)
    hashes[stem + ".json"] = hashlib.sha256(raw).hexdigest()
    return obj


def generate(model, n, seed):
    rng = np.random.default_rng(seed)
    if model == "assignment":
        return [rng.uniform(1, 50, (n, n)).tolist() for _ in range(2)]
    a, b = [rng.integers(10, 100, n).tolist() for _ in range(2)]
    w = rng.integers(5, 50, n).tolist()
    return [a, b, w, sum(w) // 2]


def check_domain(row, data, model, n, seed):
    schema(row["domain"], "model size generator_seed V sha256" +
           (" capacity" if model != "assignment" else ""))
    domain = row["domain"].copy()
    digest = domain.pop("sha256")
    require((domain["model"], domain["size"], domain["generator_seed"]) == (model, n, seed),
            "incorrect domain identifier")
    descriptions = {
        "knapsack": "binary x, w @ x <= capacity, minimise (-v1 @ x, -v2 @ x)",
        "fractional": "binary x, w @ x <= capacity, v2 @ x > 0, minimise (-v1 @ x)/(v2 @ x)",
        "assignment": "zero-based column permutation x, minimise the two sums of C[i,x[i]]",
    }
    require(domain["V"] == descriptions[model], "different comparison domain")
    packed = data
    if model != "assignment":
        a, b, w, cap = data
        require(domain["capacity"] == cap, "wrong capacity")
        packed = [list(map(float, a)), list(map(float, b)), w, cap]
    raw = json.dumps({"domain": domain, "data": packed}, sort_keys=True,
                     separators=(",", ":"), allow_nan=False).encode("ascii")
    require(hashlib.sha256(raw).hexdigest() == digest, "different domain fingerprint")
    require(row["kit_version"] == VERSION, "unexpected results schema")


def decode_weights(lam, positive=False):
    require(numeric_list(lam, 2), "invalid weights")
    a, b = map(Q, lam)
    require(min(a, b) >= 0 and (not positive or min(a, b) > 0), "invalid weight signs")
    close(float(a + b), 1.0)
    t = a / (a + b)
    return t.numerator, t.denominator - t.numerator


def knapsack(data, decision):
    a, b, w, cap = data
    require(type(decision) is list and len(decision) == len(w)
            and all(type(j) is int and j in (0, 1) for j in decision),
            "expected a binary decision")
    selected = [k for k, bit in enumerate(decision) if bit]
    require(sum(w[k] for k in selected) <= cap, "capacity violation")
    return tuple(-sum(v[k] for k in selected) for v in (a, b))


def optimal_knapsack(data, y, weights):
    # Descending updates ensure each item is included at most once.
    a, b, w, cap = data
    u, v = weights
    best = [0] * (cap + 1)
    for x, z, weight in zip(a, b, w):
        profit = u * x + v * z
        for c in range(cap, weight - 1, -1):
            value = best[c - weight] + profit
            if value > best[c]:
                best[c] = value
    require(u * y[0] + v * y[1] == -best[cap], "suboptimal knapsack")


def selection_knapsack(data, decision):
    """Independently replay the specified binary64 choice and omission tie rule."""
    a, b, w, cap = data
    states = [(0.0, 0)] * (cap + 1)
    for i, (x, y, mass) in enumerate(zip(a, b, w)):
        profit = 0.6 * x + 0.4 * y
        for c in range(cap, mass - 1, -1):
            old, mask = states[c - mass]
            if old + profit > states[c][0]:
                states[c] = (old + profit, mask | (1 << i))
    require(decision == [(states[cap][1] >> i) & 1 for i in range(len(w))],
            "candidate differs from binary64 knapsack selection")


def initial_tie(data, row):
    """Count all maximisers of 3a+2b for the 200-item example.

    Each state stores a value, a count and at most two bit masks. Descending
    capacity updates partition the solutions by inclusion of the current item.
    Truncating the list of examples has no effect on the count.
    """
    a, b, w, cap = data
    dp = [(0, 1, (0,))] * (cap + 1)
    for i, (x, y, weight) in enumerate(zip(a, b, w)):
        profit = 3*x + 2*y
        for c in range(cap, weight - 1, -1):
            old, count, masks = dp[c]
            val, extra, examples = dp[c-weight]
            trial = val + profit
            if trial >= old:
                new = tuple(m | (1 << i) for m in examples)
                dp[c] = ((trial, extra, new) if trial > old
                         else (old, count+extra, (masks+new)[:2]))
    total, count, masks = dp[cap]
    require((total, count) == (38950, 2), "different knapsack tie")
    choices = [[(m >> i) & 1 for i in range(len(w))] for m in masks]
    points = [knapsack(data, choice) for choice in choices]
    require(set(points) == {(-7984, -7499), (-7994, -7484)} and row["x0"] in choices,
            "wrong set of tied alternatives")
    u, v = decode_weights(row["lam"], True)
    vals = [u*x + v*y for x,y in points]
    require(vals[choices.index(row["x0"])] == min(vals) < max(vals), "tie unresolved")
    a0, b0 = map(Q, row["generating_weights"])
    scores = [a0*x + b0*y for x, y in points]
    chosen = choices.index(row["x0"])
    initial_diff = scores[chosen] - scores[1-chosen]
    require(initial_diff == Q(-5, 2**53), "unexpected binary64 ordering at the intended tie")
    return dict(initial_optima=count, initial_score=Q(-total,5), images=points,
                selected_image=points[chosen],
                binary64_selected_minus_other=initial_diff,
                selected_item_indices=[[j for j, k in enumerate(bits) if k] for bits in choices],
                recovered_difference=Q(max(vals)-min(vals),u+v))


def assignment(data, decision, weights, dual=None):
    # An assignment is optimal iff its column exchange graph has no negative
    # cycle. All costs in [1,50) scale exactly to integers by 2**52.
    a, b = data
    n = len(a)
    require(type(decision) is list and all(type(j) is int for j in decision)
            and sorted(decision) == list(range(n)),
            "expected a zero-based permutation")
    u, v = weights
    scale = 2 ** 52
    distance = [None] * n
    for i, col in enumerate(decision):
        row = [u * int(x * scale) + v * int(z * scale) for x, z in zip(a[i], b[i])]
        distance[col] = [val - row[col] for val in row]
    for k in range(n):
        for i in range(n):
            via = distance[i][k]
            distance[i] = [min(d, via + z) for d, z in zip(distance[i], distance[k])]
    require(min(distance[i][i] for i in range(n)) == 0, "negative assignment exchange cycle")
    y = tuple(sum(Q(cost[i][j]) for i, j in enumerate(decision)) for cost in data)
    if dual is not None:
        # A zero-cost super-source reaches every column. Its shortest-path
        # potentials p satisfy p[k]-p[j] <= c[i,k]-c[i,j] for assigned j.
        denom = scale * (u + v)
        col = [Q(min(d[j] for d in distance), denom) for j in range(n)]
        costs = [[(u*Q(x) + v*Q(z))/(u+v) for x, z in zip(left, right)]
                 for left, right in zip(a, b)]
        row = [costs[i][j] - col[j] for i, j in enumerate(decision)]
        require(all(row[i]+col[j] <= costs[i][j] for i in range(n) for j in range(n)),
                "infeasible assignment dual")
        value = (u*y[0] + v*y[1])/(u+v)
        require(sum(row)+sum(col) == value, "assignment duality gap")
        dual.update(rows=row, columns=col, value=value, checked_inequalities=n*n)
    return y


def verify_decision(data, x, f, weights, is_assignment, dual=None):
    require(numeric_list(f, 2), "wrong objective dimension or type")
    if is_assignment:
        y = assignment(data, x, weights, dual)
        # Allow the worst-case accumulation error n * epsilon per positive sum.
        for value, exact in zip(f, y):
            close(value, exact, len(x) * sys.float_info.epsilon * float(exact))
    else:
        y = knapsack(data, x)
        require(tuple(f) == y, "knapsack objectives differ")
        optimal_knapsack(data, y, weights)
    return y


def check_master(cuts, next_lam, reported):
    """Solve the 1-D restricted master with rational coefficients.

    The lower envelope attains a maximum at an endpoint or a pairwise
    intersection. A numerical LP solution may differ in its last digits.
    The objective comparison tolerance is the recorded search tolerance,
    independent of the exact lower/upper bound check on a refusal.
    """
    lines = [(Q(x) - Q(y), Q(y)) for x, y in cuts]
    tests = [Q(0), Q(1)]
    for i, (a, b) in enumerate(lines):
        for u, v in lines[:i]:
            if a != u:
                root = (v - b) / (a - u)
                if 0 < root < 1:
                    tests.append(root)

    def value(t):
        return min(a * t + b for a, b in lines)

    optimum = max(map(value, tests))
    deficit = None
    if next_lam is not None:
        u, v = decode_weights(next_lam)
        deficit = optimum - value(Q(u, u + v))
        require(0 <= deficit <= Q(1, 10**9), "weights inconsistent with restricted master")
    if reported is not None:
        require(type(reported) in (float, int) and abs(Q(reported) - optimum) <= Q(1, 10**9),
                "inconsistent restricted master margin")
    return optimum, deficit


def verify_search(row, data, is_assignment, positive, evidence=None):
    extra = ("seed generating_weights selection " + ("size" if is_assignment else "n")
             if positive else "point cuts witness_exact")
    schema(row, SEARCH + extra)
    check_median(row)
    require(row["certified"] is False and row["claim"] is None and row["proposed"] is positive,
            "numerical search may only propose a certificate")
    require(type(row["trace"]) is list and row["trace"]
            and all(type(row[k]) is int for k in ("iters", "separation_calls", "cuts_added")),
            "invalid trace or counts")
    require(row["trace"][0]["lam"] == [0.5, 0.5], "unexpected initial weights")
    require(len(row["trace"]) == row["separation_calls"] == row["iters"], "wrong number of calls")
    require(row["tolerance"] == 1e-9 and numeric_list(row["lam"], 2)
            and row["trace"][-1]["lam"] == row["lam"],
            "wrong search tolerance or final weights")
    require(row["strict_gap"] is None and row["stability_radius"] is None,
            "unexpected strictness claim")
    dual = {} if is_assignment else None
    require(type(row["separator_value"]) in (int, float), "invalid separator value")
    if positive:
        model = "assignment" if is_assignment else "knapsack"
        require(row["selection"] == SELECTION[model], "incorrect selection protocol")
        require(row["generating_weights"] == [0.6, 0.4] and row["conditional_claim"] == "pareto_efficient"
                and row["scope"] == "conditional_on_global_oracle"
                and row["reason"] == "candidate_by_separation" and row["witness"] is None,
                "unexpected claim or generating weights")
        require(row["separator_value"] == 0, "unexpected final residual")
        y0 = verify_decision(data, row["x0"], row["f0"], (3, 2), is_assignment)
        verify_decision(data, row["x0"], row["f0"],
                        decode_weights(row["generating_weights"], True), is_assignment)
        if not is_assignment:
            selection_knapsack(data, row["x0"])
        # Also validate the candidate itself at the final positive weights.
        weights = decode_weights(row["lam"], True)
        verify_decision(data, row["x0"], row["f0"], weights, is_assignment, dual=dual)
    else:
        y0 = knapsack(data, row["x0"])
        require(list(y0) == row["f0"] == row["point"], "wrong refusal decision")
        require(row["reason"] == "finite_witness_refusal" and row["scope"] == "linear_family"
                and row["conditional_claim"] is None and type(row["master_margin"]) in (int, float)
                and row["master_margin"] < -row["tolerance"],
                "incorrect refusal type")
    cuts, original, diagnostics = [], [], []
    for k, step in enumerate(row["trace"]):
        schema(step, "lam x f difference")
        u, v = decode_weights(step["lam"])
        y = verify_decision(data, step["x"], step["f"], (u, v), is_assignment)
        diff = [x - z for x, z in zip(step["f"], row["f0"])]
        require(numeric_list(step["difference"], 2) and step["difference"] == diff, "wrong logged cut")
        # Branch on the exact objective change, including the final tie.
        exact = [x-z for x,z in zip(y, y0)]
        change = u * exact[0] + v * exact[1]
        # Also check the branch on binary64 objective sums as returned to the search.
        supplied = [Q(x)-Q(z) for x,z in zip(step["f"], row["f0"])]
        recorded_change = u * supplied[0] + v * supplied[1]
        if positive and k == len(row["trace"]) - 1:
            require(change == recorded_change == 0, "final separator does not tie the candidate")
        else:
            require(change < 0 and recorded_change < 0 and diff not in cuts and exact not in original,
                    "invalid or repeated cut")
            cuts.append(diff)
            original.append(exact)
            nxt = row["trace"][k + 1]["lam"] if k + 1 < len(row["trace"]) else None
            last_cut = k + 1 == len(row["trace"]) - int(positive)
            margin = row["master_margin"] if last_cut else None
            check_master(cuts, nxt, margin)
            # The solver receives rounded cuts. Check also against the sums
            # of the unrounded original cost entries for these decisions.
            optimum, deficit = check_master(original, nxt, margin)
            diagnostics.append(dict(
                coordinate_error=max(abs(Q(item)-true) for item,true in zip(diff, exact)),
                exact_master_optimum=optimum, deficit=deficit,
                margin_error=None if margin is None else abs(Q(margin)-optimum)))
    require(len(cuts) == row["cuts_added"], "wrong number of added cuts")
    require((row["master_margin"] is None) == (not cuts), "unexpected master margin")
    if not positive:
        require(row["witness_exact"] == [[str(Q(x)) for x in d] for d in cuts], "wrong exact cuts")
        residual = sum(Q(x) * Q(t) for x, t in zip(cuts[-1], row["lam"]))
        close(row["separator_value"], residual)
    elif evidence is not None:
        # A separate, domain-bound result. Never modify the numerical log.
        u, v = weights
        evidence.update(certified=True, verified_global=True, claim="pareto_efficient",
                        scope="regenerated_feasible_domain", domain=row["domain"],
                        x0=row["x0"], exact_objectives=y0, multipliers="zero",
                        exact_weights=[Q(u,u+v), Q(v,u+v)],
                        exact_minimum=(u*Q(y0[0])+v*Q(y0[1]))/(u+v),
                        master_checks=diagnostics,
                        method="exact_assignment_duality" if is_assignment else "integer_knapsack_dp")
        if is_assignment:
            evidence["dual"] = dual
    return cuts


def positives(rows, model):
    is_assignment = model == "assignment"
    key = "size" if is_assignment else "n"
    sizes = [10, 20, 40] if is_assignment else [20, 50, 100, 200]
    require(all(type(r[key]) is type(r["seed"]) is int for r in rows)
            and [(r[key], r["seed"]) for r in rows] == [(n, s) for n in sizes for s in (1, 2, 3)],
            "missing or unexpected positive instance")
    summary = []
    for row in rows:
        n, seed = row[key], row["seed"] + (100 if is_assignment else 0)
        data = generate(model, n, seed)
        check_domain(row, data, model, n, seed)
        certificate = {}
        cuts = verify_search(row, data, is_assignment, True, evidence=certificate)
        u, v = decode_weights(row["lam"], True)
        summary.append(dict(n=n, generator_seed=seed, exact_first_weight=Q(u, u + v),
                            separation_calls=len(row["trace"]), cuts=len(cuts),
                            certificate=certificate))
    return summary


def catalogue(data):
    a, b, w, cap = data
    # Enumerate feasible choices in lexicographic order, preserving duplicates.
    rows = [(0, 0, 0, [])]
    for u, v, weight in zip(a, b, w):
        rows = [(c + k * weight, x - k * u, z - k * v, bits + [k])
                for c, x, z, bits in rows for k in (0, 1) if c + k * weight <= cap]
    return [((x, z), bits) for _, x, z, bits in rows]


def support(differences):
    low, high = Q(0), Q(1)
    for x, y in differences:
        if x > y:
            low = max(low, Q(-y, x - y))
        elif x < y:
            high = min(high, Q(-y, x - y))
        elif x < 0:
            return Q(1), Q(0)
    return low, high


def chebyshev(entry, data, points, point, r):
    schema(entry, CANDIDATE + "point r w rho delta Delta0 rho_bound cheb_gap cheb_gap_binary_exact verdict")
    require(list(point) == entry["point"] == entry["f0"], "wrong Chebyshev point")
    require(knapsack(data, entry["x0"]) == point, "wrong Chebyshev decision")
    require(entry["r"] == list(r), "reference point mismatch")
    require(entry["verdict"] == "certifiedParetoEfficient", "wrong Chebyshev verdict")
    x, y = point
    a, b = x - r[0], y - r[1]
    require(numeric_list(entry["w"], 2), "wrong Chebyshev dimension")
    close(entry["w"][0], Q(b, a + b))
    close(entry["w"][1], Q(a, a + b))
    diffs = [(i - r[0], j - r[1], i + j - x - y) for i, j in points if (i, j) != point]
    delta = Q(min(max(i * b, j * a) for i, j, _ in diffs) - a * b, a + b)
    spread = max(abs(z) for _, _, z in diffs)
    require(delta > 0 and spread > 0, "non-positive construction parameters")
    rho = delta / (2 * spread)
    gap = Q(min(2 * spread * (max(b * i, a * j) - a * b) + int(delta * (a + b)) * z
                for i, j, z in diffs), 2 * spread * (a + b))
    require(gap > 0, "non-strict canonical Chebyshev gap")
    for field, value in (("rho", rho), ("delta", delta), ("Delta0", spread),
                         ("rho_bound", 2 * rho), ("cheb_gap", gap)):
        close(entry[field], value)
    # Verify the rounded witness as actually saved as well as the ideal formula.
    params = [Q(t) for t in entry["w"] + [entry["rho"]]]
    require(min(params) > 0, "non-positive stored scalarisation parameter")
    scale = math.lcm(*(t.denominator for t in params))
    u, v, p = [int(t * scale) for t in params]
    saved_delta = Q(min(max(u * i, v * j) for i, j, _ in diffs) - max(u * a, v * b), scale)
    require(0 < params[2] < saved_delta / spread, "saved augmentation outside sufficient bound")
    require(entry["rho"] == float(saved_delta / (2 * spread))
            and entry["rho_bound"] == float(saved_delta / spread)
            and entry["delta"] == float(saved_delta), "wrong rounded construction")
    actual = Q(min(max(u * i, v * j) + p * z for i, j, z in diffs) - max(u * a, v * b), scale)
    require(actual > 0 and entry["cheb_gap_binary_exact"] == str(actual),
            "non-strict or incorrect saved Chebyshev gap")
    close(entry["cheb_gap"], actual)
    return dict(point=point, delta=delta, Delta0=spread, rho=rho, gap=gap, saved_gap=actual)


def negatives(rows):
    require([r["seed"] for r in rows] == [3, 4, 5], "wrong negative instances")
    reports = []
    for row in rows:
        schema(row, "kit_version seed domain feasible_decisions full_image_size nondominated supported "
               "unsupported support_bounds selection linear_runs chebyshev_certified_full_image "
               "chebyshev_total chebyshev_details")
        require(row["selection"] == SELECTION["negative"], "incorrect refusal selection protocol")
        seed = row["seed"]
        data = generate("knapsack", 14, seed)
        check_domain(row, data, "knapsack", 14, seed)
        pairs = catalogue(data)
        first = {}
        for point, bits in pairs:
            first.setdefault(point, bits)
        points = sorted(first)
        require(len(points) == row["full_image_size"] and len(pairs) == row["feasible_decisions"] == 8192,
                "wrong image size")
        front, upper = [], math.inf
        for x, y in points:
            if y < upper:
                front.append((x, y))
                upper = y
        unsupported = []
        for (x, y), item in zip(front, row["support_bounds"], strict=True):
            schema(item, "point lower upper supported")
            lo, hi = support((i - x, j - y) for i, j in points)
            require(item["point"] == [x, y] and (item["lower"], item["upper"]) == (str(lo), str(hi))
                    and item["supported"] is (lo <= hi), "different support interval")
            if lo > hi:
                unsupported.append((x, y))
        require(row["nondominated"] == len(front) and row["supported"] == len(front) - len(unsupported)
                and row["unsupported"] == row["chebyshev_total"] ==
                row["chebyshev_certified_full_image"] == len(unsupported), "wrong classification counts")
        refusals = []
        for run, point in zip(row["linear_runs"], unsupported[:2], strict=True):
            check_domain(run, data, "knapsack", 14, seed)
            require(tuple(run["point"]) == point and run["x0"] == first[point], "unexpected refusal case")
            cuts = verify_search(run, data, False, False)
            require(len(cuts) == run["cuts"] == 2 and run["witness"] == cuts, "wrong refusal witness")
            # All differences are between integral objective coordinates verified above.
            lo, hi = support((int(x), int(y)) for x, y in cuts)
            require(lo > hi, "the submitted witness does not imply refusal")
            refusals.append(dict(point=point, lower=lo, upper=hi, separation_calls=len(run["trace"]),
                                 scope="no_support_with_zero_multipliers_on_regenerated_domain",
                                 x0=run["x0"], domain_sha256=run["domain"]["sha256"],
                                 differences=run["witness_exact"],
                                 rivals=[s["x"] for s in run["trace"]]))
        r = (min(i for i, _ in points) - 1, min(j for _, j in points) - 1)
        cheb = []
        for entry, point in zip(row["chebyshev_details"], unsupported, strict=True):
            check_domain(entry, data, "knapsack", 14, seed)
            require(entry["x0"] == first[point] and entry["tolerance"] == 1e-12,
                    "different Chebyshev representative or tolerance")
            cheb.append(chebyshev(entry, data, points, point, r))
        reports.append(dict(seed=seed, feasible=len(pairs), unique=len(points), nondominated=len(front),
                            reference=r, refusals=refusals, chebyshev=cheb))
    return reports


def stability(row):
    schema(row, CANDIDATE + "seed feasible_decisions perturbation_seed gamma gamma_binary_exact "
           "stability_radius epsilon trials survived failed lambda_used")
    data = generate("knapsack", 12, 2)
    check_domain(row, data, "knapsack", 12, 2)
    pts = catalogue(data)
    require(type(row["feasible_decisions"]) is int and len(pts) == row["feasible_decisions"] == 2078 and row["lambda_used"] == [0.6, 0.4]
            and row["seed"] == 2 and row["perturbation_seed"] == 7 and row["tolerance"] == 1e-10,
            "incorrect stability inputs")
    p = verify_decision(data, row["x0"], row["f0"], (3, 2), False)
    selection_knapsack(data, row["x0"])
    first = pts.index((p, row["x0"]))
    gaps = [3 * (a - p[0]) + 2 * (b - p[1]) for (a, b), x in pts if x != row["x0"]]
    gamma = Q(min(gaps), 5)
    u, v = decode_weights(row["lambda_used"], True)
    binary_gap = Q(min(u * (a - p[0]) + v * (b - p[1])
                       for (a, b), x in pts if x != row["x0"]), u + v)
    require(binary_gap > 0 and row["gamma_binary_exact"] == str(binary_gap), "wrong binary64 gap")
    require(gamma == Q(31, 5), "wrong stability gap")
    close(row["gamma"], gamma)
    close(row["stability_radius"], gamma / 2)
    eps = Q(99, 100) * gamma / 2
    # Re-evaluate the pseudo-random perturbations numerically. Their strict
    # positivity has a separate exact worst-case bound gamma - 2*eps.
    observed_eps = row["epsilon"]
    close(observed_eps, eps)
    stored_bound = binary_gap - 2*Q(observed_eps)
    require(stored_bound > 0, "non-positive perturbation guarantee for stored inputs")
    a = np.array([y for y, _ in pts])
    rng = np.random.default_rng(7)
    minimum = math.inf
    for _ in range(1000):
        trial = a + rng.uniform(-observed_eps, observed_eps, a.shape)
        scores = (3 * trial[:, 0] + 2 * trial[:, 1]) / 5
        minimum = min(minimum, float(np.delete(scores - scores[first], first).min()))
    require(minimum >= float(gamma - 2 * eps) and row["trials"] == row["survived"] == 1000
            and type(row["failed"]) is int and row["failed"] == 0, "wrong stability outcome")
    return dict(feasible=len(pts), gamma=gamma, binary_gap=binary_gap, radius=gamma/2, epsilon=eps,
                guaranteed_gap=gamma - 2 * eps, guaranteed_gap_stored=stored_bound,
                survived=1000, minimum_sampled_gap=minimum)


def fractional(row):
    schema(row, CANDIDATE + "seed feasible_decisions numerator denominator exact_ratio r0 certified "
           "min_parametric_value r0_exact min_parametric_value_exact")
    data = generate("fractional", 10, 1)
    check_domain(row, data, "fractional", 10, 1)
    n0, neg_d0 = knapsack(data, row["x0"])
    require(neg_d0 < 0 and row["certified"] is True and type(row["seed"]) is int
            and row["seed"] == 1 and type(row["tolerance"]) in (int,float) and row["tolerance"] == 0,
            "invalid ratio candidate")
    ratio = Q(n0, -neg_d0)
    pts = [(a, -b) for (a, b), _ in catalogue(data) if b < 0]
    require(type(row["feasible_decisions"]) is int and len(pts) == row["feasible_decisions"] == 511 and min(Q(a, b) for a, b in pts) == ratio == Q(-19, 6),
            "different minimum ratio")
    residual = min(a - ratio * b for a, b in pts)
    require(residual == 0 and row["f0"] == [row["r0"]] and row["exact_ratio"] == row["r0_exact"] == str(ratio)
            and row["min_parametric_value_exact"] == str(residual) and row["numerator"] == n0
            and row["denominator"] == -neg_d0, "invalid parametric certificate")
    close(row["r0"], ratio)
    close(row["min_parametric_value"], residual)
    return dict(feasible=len(pts), numerator=n0, denominator=-neg_d0, ratio=ratio,
                minimum_residual=residual)


def verify(folder):
    logs, hashes = read_logs(folder)
    report = dict(kit_version=VERSION, sha256=hashes, numpy=np.__version__,
                  search_weights="binary64 normalised exactly")
    for model in ("knapsack", "assignment"):
        rows = logs[model + "_supported"]
        report[model] = positives(rows, model)
        if model == "knapsack":
            report["tie_n200_seed3"] = initial_tie(generate("knapsack", 200, 3), rows[-1])
    report["negative"] = negatives(logs["negative_control"])
    report["stability"] = stability(logs["stability"])
    report["fractional"] = fractional(logs["fractional"])
    pos = report["knapsack"] + report["assignment"]
    neg = [r for seed in report["negative"] for r in seed["refusals"]]
    calls = sum(r["separation_calls"] for r in pos)
    cuts = sum(r["cuts"] for r in pos)
    refusal_calls = sum(r["separation_calls"] for r in neg)
    cheb = sum(len(r["chebyshev"]) for r in report["negative"])
    require((len(pos), calls, cuts, len(neg), refusal_calls, cheb) == (21, 70, 49, 6, 12, 11),
            "counts differ from the paper")
    masters = [m for r in report["assignment"] for m in r["certificate"]["master_checks"]]
    margins = [m["margin_error"] for m in masters if m["margin_error"] is not None]
    report["assignment_precision"] = dict(
        cuts=len(masters), rounded_cuts=sum(m["coordinate_error"] != 0 for m in masters),
        max_coordinate_error=max(m["coordinate_error"] for m in masters),
        nonzero_master_deficits=sum(m["deficit"] != 0 for m in masters),
        max_master_deficit=max(m["deficit"] for m in masters),
        final_margins=len(margins), max_margin_error=max(margins))
    verified = sum(r["certificate"]["verified_global"] for r in pos)
    duals = [r["certificate"]["dual"] for r in report["assignment"]]
    require(verified == 21 and len(duals) == 9, "missing final certificates")
    report["summary"] = dict(positive=len(pos), proposed=len(pos), verified_global=verified,
                             assignment_duals=len(duals),
                             dual_inequalities=sum(d["checked_inequalities"] for d in duals),
                             positive_calls=calls, positive_cuts=cuts,
                             linear_refusals=len(neg), refusal_calls=refusal_calls,
                             chebyshev=cheb, separator_optima=calls + refusal_calls)
    return report


def main():
    parser = argparse.ArgumentParser(description="Check the five primary experiment logs and record the digests of all eight inputs.")
    parser.add_argument("--results", type=Path, default=Path(__file__).resolve().parents[1] / "results")
    parser.add_argument("--out", type=Path, help="Optional new JSON report file, fractions as strings")
    args = parser.parse_args()
    try:
        if args.out and args.out.resolve().is_relative_to(ROOT):
            raise ValueError("Choose a new report file outside the source kit.")
        report = verify(args.results)
        if args.out:
            with args.out.open("x", encoding="utf-8") as file:
                json.dump(report, file, indent=2, default=str, allow_nan=False)
                file.write("\n")
    except (OSError, ValueError, KeyError, TypeError, IndexError, ArithmeticError) as exc:
        print(f"Verification unsuccessful: {exc}", file=sys.stderr)
        return 1
    print("Bound eight input files. Primary mathematical checks cover five logs.")
    print("Verified 21 proposed candidates globally, 70 separator calls and 49 added cuts.")
    print("Verified 9 final assignment duals and", report["summary"]["dual_inequalities"], "inequalities.")
    print("Verified the two initial optima and the recovered choice at n=200, seed 3.")
    print("Verified 6 linear refusals, 12 further calls and 11 strict Chebyshev certificates.")
    print("All 82 logged separator decisions are optimal for their stored binary64 weights.")
    print("Stability: gap 31/5, radius 31/10, 1000/1000 perturbations survived.")
    print("Ratio: -19/6 over 511 alternatives, minimum parametric residual 0.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
