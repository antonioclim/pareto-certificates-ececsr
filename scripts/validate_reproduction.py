#!/usr/bin/env python3
"""Compare generated outputs with archived reference outputs.

Wall-clock timing fields are intentionally ignored because they depend on hardware
and operating-system load. Mathematical and logical fields are compared exactly
after normalisation.
"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
REFERENCE = ROOT / "results"
GENERATED = ROOT / "reproduced_results"
FILES = [
    "assignment_supported.json",
    "fractional.json",
    "knapsack_supported.json",
    "negative_control.json",
    "stability.json",
]
IGNORED_KEYS = {"median_ms", "repeats_ms"}


def normalise(obj: Any) -> Any:
    if isinstance(obj, dict):
        return {k: normalise(v) for k, v in sorted(obj.items()) if k not in IGNORED_KEYS}
    if isinstance(obj, list):
        return [normalise(v) for v in obj]
    if isinstance(obj, float):
        # Keep numerical evidence stable while avoiding platform-level last-bit noise.
        return round(obj, 12)
    return obj


def main() -> int:
    failures: list[str] = []
    if not GENERATED.exists():
        print("Generated output directory is absent. Run `python experiments/run_all.py` first.")
        return 1
    for name in FILES:
        ref_path = REFERENCE / name
        gen_path = GENERATED / name
        if not gen_path.exists():
            failures.append(f"missing generated file: {name}")
            continue
        ref = normalise(json.loads(ref_path.read_text(encoding="utf-8")))
        gen = normalise(json.loads(gen_path.read_text(encoding="utf-8")))
        if ref != gen:
            failures.append(f"deterministic mismatch: {name}")
    if failures:
        print("Reproduction validation failed:")
        for failure in failures:
            print(f"- {failure}")
        return 1
    print("Reproduction validation passed for deterministic fields.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
