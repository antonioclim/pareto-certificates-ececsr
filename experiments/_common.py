# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Antonio Clim

"""Build replayable records. Search traces are collected outside timing runs."""
import hashlib
import json
import os
import statistics
import sys
import time
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from pareto_certificates import __version__
from pareto_certificates.search import certificate_search

RESULTS = Path(os.environ.get("PARETO_CERT_RESULTS_DIR", ROOT / "reproduced_results"))
SEARCH_TOL = 1e-9


def save(name, payload):
    RESULTS.mkdir(parents=True, exist_ok=True)
    (RESULTS / name).write_text(json.dumps(payload, indent=2, allow_nan=False) + "\n", encoding="utf-8")
    print(f"[saved] {RESULTS.relative_to(ROOT) / name if RESULTS.is_relative_to(ROOT) else RESULTS / name}")


def domain(model, seed, *data):
    """Hash compact sorted JSON for the domain and ordered instance data.

    Assignment uses [C1,C2]. Both knapsack models use [v1,v2,w,cap].
    Omit sha256 from the embedded domain when recomputing the hash.
    """
    conditions = {
        "knapsack": "binary x, w @ x <= capacity, minimise (-v1 @ x, -v2 @ x)",
        "fractional": "binary x, w @ x <= capacity, v2 @ x > 0, minimise (-v1 @ x)/(v2 @ x)",
        "assignment": "zero-based column permutation x, minimise the two sums of C[i,x[i]]",
    }
    spec = dict(model=model, size=len(data[0]), generator_seed=seed, V=conditions[model])
    if model != "assignment":
        spec["capacity"] = int(data[-1])
    payload = dict(domain=spec, data=[np.asarray(z).tolist() for z in data])
    raw = json.dumps(payload, sort_keys=True, separators=(",", ":"), allow_nan=False)
    return dict(spec, sha256=hashlib.sha256(raw.encode("ascii")).hexdigest())


def candidate(spec, x0, f0, tolerance):
    return dict(kit_version=__version__, domain=spec, tolerance=tolerance,
                x0=np.asarray(x0).tolist(), f0=np.asarray(f0).tolist())


def median_ms(fn, repeats=7):
    values = []
    first = None
    for _ in range(repeats):
        t0 = time.perf_counter()
        out = fn()
        values.append((time.perf_counter() - t0) * 1000.0)
        if first is None:
            first = out
        elif first != out:
            raise RuntimeError("search output changed across timed repetitions")
    return first, round(statistics.median(values), 3), [round(v, 3) for v in values]


def recorded_search(spec, x0, F_of, separate):
    """Time seven searches, then replay once with a complete separator trace."""
    f0 = F_of(x0)

    def run(oracle):
        return certificate_search(F_of, oracle, f0, mode="weak", tol=SEARCH_TOL)

    out, ms, raw = median_ms(lambda: run(separate))
    trace = []

    def traced(lam):
        x = separate(lam)
        fx = F_of(x)
        trace.append(dict(lam=lam.tolist(), x=x.tolist(), f=fx.tolist(),
                          difference=(fx - f0).tolist()))
        return x

    if run(traced) != out or out["separation_calls"] != len(trace):
        raise RuntimeError("instrumented replay differs from timed search")
    return dict(**candidate(spec, x0, f0, SEARCH_TOL), **out,
                trace=trace, median_ms=ms, repeats_ms=raw)
