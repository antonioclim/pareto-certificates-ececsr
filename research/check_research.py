# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Antonio Clim

"""Reproduce the supplementary calculations and compare all reported fields."""
from concurrent.futures import ThreadPoolExecutor
import os
import subprocess
import sys

from records import HERE, ROOT, canonical, decode, require


STUDIES = (
    "projection", "scope", "slope", "intervals", "domains", "diagnostics",
    "finite", "penalties", "price_gap", "lattice", "mean_coding",
)
REFERENCE = HERE / "reference"


def compare(name, expected, actual):
    """Match JSON types as well as values. For example, true cannot replace 1."""
    require(canonical(expected) == canonical(actual),
            f"{name} differs from reference/{name}.json")


def reproduce(name):
    env = os.environ.copy()
    env.pop("PYTHONPATH", None)
    env.pop("PYTHONOPTIMIZE", None)
    env["PYTHONUTF8"] = "1"
    result = subprocess.run(
        [sys.executable, "-B", str(HERE / (name + ".py"))],
        cwd=ROOT, env=env, stdout=subprocess.PIPE, check=True,
    )
    return decode(result.stdout)


def main():
    if not __debug__:
        raise SystemExit("Run without -O or PYTHONOPTIMIZE.")
    expected_files = {name + ".json" for name in STUDIES}
    require({p.name for p in REFERENCE.glob("*.json")} == expected_files,
            "Unexpected or missing research references")
    references = {
        name: decode((REFERENCE / (name + ".json")).read_bytes())
        for name in STUDIES
    }
    observed = {}
    print("Recomputing the supplementary results", flush=True)
    with ThreadPoolExecutor(max_workers=2) as pool:
        jobs = {name: pool.submit(reproduce, name) for name in STUDIES}
        for name, task in jobs.items():
            observed[name] = task.result()
            compare(name, references[name], observed[name])
            print(f"PASS {name}", flush=True)

    grid = observed["projection"]["grid"]
    other = decode((ROOT / "price" / "reference.json").read_bytes())["grid"]
    digest = grid["ordered_case_sha256"]
    require(digest == observed["slope"]["ordered_case_sha256"] == other["ordered_case_sha256"],
            "Scalar price grids disagree")
    print(f"Common ordered SHA-256 for {grid['counts']['cases']} cap cases  {digest}")
    sample = observed["intervals"]["summary"]
    fronts = observed["diagnostics"]["totals_by_instance"]
    counts = [item["counts"] for item in observed["penalties"]]
    print(f"{sample['cases']} support intervals, {sample['calls']} recorded calls, "
          f"{sample['endpoint_solves']} separate endpoint optimisations")
    print(f"{fronts['nondominated']} efficient images, {fronts['ND_preimages']} efficient decisions")
    print(f"{sum(c['comparisons'] for c in counts)} penalty comparisons over "
          f"{sum(c['branches'] for c in counts)} admission masks")
    print(f"PASS all {len(STUDIES)} supplementary calculations")


if __name__ == "__main__":
    main()
