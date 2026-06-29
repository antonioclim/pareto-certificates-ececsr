# SPDX-License-Identifier: LicenseRef-Proprietary-Research-Reproducibility-1.0
# Copyright (c) 2026 Antonio Clim. All rights reserved.
# See LICENSE.txt for permitted scholarly reproducibility use.

import json
import os
import statistics
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
ROOT = Path(__file__).resolve().parents[1]
# Preserve archived manuscript results in results/. New reproductions are
# written outside the immutable reference directory unless the caller
# explicitly sets PARETO_CERT_RESULTS_DIR.
RESULTS = Path(os.environ.get("PARETO_CERT_RESULTS_DIR", ROOT / "reproduced_results"))
RESULTS.mkdir(parents=True, exist_ok=True)


def save(name, payload):
    RESULTS.mkdir(parents=True, exist_ok=True)
    (RESULTS / name).write_text(json.dumps(payload, indent=2), encoding="utf-8")
    print(f"[saved] {RESULTS.relative_to(ROOT) / name if RESULTS.is_relative_to(ROOT) else RESULTS / name}")


def median_ms(fn, repeats=7):
    values = []
    last = None
    for _ in range(repeats):
        t0 = time.perf_counter()
        last = fn()
        values.append((time.perf_counter() - t0) * 1000.0)
    return last, round(statistics.median(values), 3), [round(v, 3) for v in values]
