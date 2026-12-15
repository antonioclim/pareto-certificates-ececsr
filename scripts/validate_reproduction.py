# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Antonio Clim

"""Check an exact replay, plus backwards agreement with the historical logs."""
from __future__ import annotations
import argparse
import math
from pathlib import Path
import sys
sys.dont_write_bytecode = True
from record_io import ROOT, PRIMARY, FILES, check_median, inventory, read, read_logs

def check(a, b, where, archival, report):
    if type(a) is dict:
        if type(b) is not dict or (set(a) - set(b) if archival else set(a) ^ set(b)):
            raise ValueError(f"{where}: unexpected or missing fields")
        for record in (a, b):
            if "repeats_ms" in record or "median_ms" in record:
                check_median(record)
        if "repeats_ms" in a:
            report["timing_pairs"] += 1
        for key in a:
            if key not in {"median_ms", "repeats_ms"}:
                check(a[key], b[key], where + "." + key, archival, report)
    elif type(a) is list:
        if type(b) is not list or len(a) != len(b):
            raise ValueError("Shape mismatch: " + where)
        for j, (x, y) in enumerate(zip(a, b)):
            check(x, y, f"{where}[{j}]", archival, report)
    else:
        report["values"] += 1
        if type(a) is float and type(b) is float:
            diff = abs(a - b)
            report["max_abs_diff"] = max(report["max_abs_diff"], diff)
            if math.isfinite(diff) and diff <= (1e-12 if archival else 0):
                return
        elif type(a) is type(b) and a == b:
            return
        raise ValueError(f"{where}: {a!r} vs {b!r}")

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--results", type=Path, default=ROOT / "results")
    args = parser.parse_args()
    incoming, _ = read_logs(args.results)
    archived, _ = read_logs(ROOT / "results")
    history = ROOT / "historical/v1.1.0/results"
    inventory(history, {stem + ".json" for stem in PRIMARY})
    for historical in (True, False):
        report = {"values": 0, "max_abs_diff": 0, "timing_pairs": 0}
        for name in (PRIMARY if historical else FILES):
            expected = read(history / (name + ".json")) if historical else archived[name]
            actual = incoming[name]
            if historical and name.endswith("_supported"):
                # The public workflow used certified/reason/claim for the search
                # output. Compare the same numerical quantities unchanged and
                # test the intentionally changed status semantics separately.
                for old, new in zip(expected, actual):
                    if (old["certified"] is not True or old["reason"] != "verified_by_separation"
                            or old["claim"] != new["conditional_claim"]
                            or new["proposed"] is not True or new["certified"] is not False
                            or new["reason"] != "candidate_by_separation"
                            or new["scope"] != "conditional_on_global_oracle"
                            or new["claim"] is not None):
                        raise ValueError(f"{name}: proposal semantics or archival status mismatch")
                    for key in ("certified","reason","claim"):
                        del old[key]
            check(expected, actual, name, historical, report)
        if report["timing_pairs"] != 27:
            raise ValueError("Expected 27 seven-run timing records")
        print("Shared v1.1.0 fields" if historical else "All current fields", report)
    print("63 legacy status fields tested separately under the new contract. Each timing series was checked internally and excluded from comparisons.")

if __name__ == "__main__":
    main()
