# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Antonio Clim

"""Check 32 in-memory changes against five primary logs after reading all eight."""
import argparse
import copy
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.dont_write_bytecode = True
sys.path.insert(0, str(ROOT / "scripts"))
import verify_witnesses as verifier

CHANGES = (
    # Modify the inputs, traces, bounds and numerical conclusions of the five experiments.
    ("knapsack_supported","0.domain.sha256","0"*64),
    ("knapsack_supported","0.lam.0",-.5),
    ("knapsack_supported","0.x0.0",2),
    ("knapsack_supported","3.trace.1.lam",[0.9,0.1]),
    ("knapsack_supported","3.master_margin",1234),
    ("assignment_supported","0.trace.0.x.1",99),
    ("assignment_supported","0.f0.1",0),
    ("assignment_supported","0.cuts_added",999),
    ("negative_control","0.chebyshev_details.0.cheb_gap_binary_exact","0"),
    ("negative_control","0.chebyshev_details.0.w",[0.6,0.4]),
    ("negative_control","0.chebyshev_details.0.r.0",-1),
    ("negative_control","0.linear_runs.0.witness_exact.0.0","0"),
    ("negative_control","0.support_bounds.1.lower","0"),
    ("stability","gamma_binary_exact","5/1"),
    ("stability","survived",999),
    ("fractional","exact_ratio","0"),
    ("fractional","x0.0",1),
    # Selection metadata, scope, result promotion, false claims and JSON types.
    ("knapsack_supported", "0.selection", "Uniform random choice instead of dynamic programming"),
    ("assignment_supported", "0.selection", "sorted rows"),
    ("negative_control", "0.selection", "last two unsupported points"),
    ("knapsack_supported", "0.certified", True),
    ("knapsack_supported", "0.proposed", False),
    ("knapsack_supported", "0.conditional_claim", "weak_pareto"),
    ("assignment_supported", "0.claim", "pareto_efficient"),
    ("assignment_supported", "0.reason", "verified_by_separation"),
    ("assignment_supported", "0.scope", "regenerated_feasible_domain"),
    ("negative_control", "0.linear_runs.0.certified", True),
    ("negative_control", "0.linear_runs.0.conditional_claim", "dominated"),
    ("negative_control", "0.linear_runs.0.proposed", True),
    ("negative_control", "0.linear_runs.0.scope", "all_multipliers"),
    ("stability", "failed", False),
    ("fractional", "seed", True),
)


def run(folder):
    # A rejected mutation is meaningful only if the matching baseline passes.
    report = verifier.verify(folder)
    baseline = {}
    hashes = {}
    for stem, path, wrong in CHANGES:
        if stem not in baseline:
            baseline[stem] = verifier.read(folder, stem, hashes)
            verifier.require(hashes[stem + ".json"] == report["sha256"][stem + ".json"],
                             "baseline changed during mutation check")
        data = copy.deepcopy(baseline[stem])
        entry = data
        for piece in path.split("."):
            parent = entry
            key = int(piece) if piece.isdigit() else piece
            entry = parent[key]
        verifier.require(type(entry) is not type(wrong) or entry != wrong,
                         "unchanged control value: " + stem + " " + path)
        parent[key] = wrong
        try:
            if stem.endswith("_supported"):
                verifier.positives(data, stem.split("_")[0])
            elif stem == "negative_control":
                verifier.negatives(data)
            else:
                getattr(verifier, stem)(data)
        except ValueError as exc:
            print("REJECT", stem, path, str(exc))
        else:
            raise RuntimeError("unnoticed mismatch: " + stem + " " + path)
    print(f"All {len(CHANGES)} deliberate changes were rejected.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--results", type=Path, default=ROOT / "results")
    run(parser.parse_args().results)
