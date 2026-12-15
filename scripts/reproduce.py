# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Antonio Clim

"""Verify the archive first. Regenerate results in a new directory outside the source.

The default working directory is temporary. To retain outputs use --output
with a new path. Supply --manifest-sha256 to bind the extracted source tree
to an independently obtained digest of SHA256SUMS.txt.
"""
from __future__ import annotations

import argparse
import ast
import hashlib
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import tomllib

sys.dont_write_bytecode = True
from check_integrity import verify as check_tree

ROOT = Path(__file__).resolve().parents[1]


def release_version(version):
    """Match the four version declarations without importing the code under test."""
    metadata = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))
    citation = (ROOT / "CITATION.cff").read_text(encoding="utf-8")
    fields = re.findall(r"^version: [\"']?([\w.+-]+)[\"']?\s*$", citation, re.MULTILINE)
    source = (ROOT / "src/pareto_certificates/__init__.py").read_text(encoding="utf-8")
    nodes = ast.parse(source).body
    versions = [ast.literal_eval(node.value) for node in nodes if isinstance(node, ast.Assign)
                and any(isinstance(t, ast.Name) and t.id == "__version__" for t in node.targets)]
    if not (metadata["project"]["version"] == version and fields == versions == [version]):
        raise ValueError("version mismatch across provenance, project, citation and API")


def outside(path):
    if path.resolve().is_relative_to(ROOT):
        raise ValueError("Output must be outside the unmodified, extracted kit.")
    return path


def run(folder, manifest, preflight):
    from record_io import VERSION, read, read_logs, check_evidence, compare_proofs
    release_version(VERSION)
    results, figures = folder / "results", folder / "figures"
    env = dict(os.environ, PARETO_CERT_RESULTS_DIR=str(results),
               PARETO_CERT_FIGURE_DIR=str(figures), PYTHONDONTWRITEBYTECODE="1",
               MPLCONFIGDIR=str(folder / "matplotlib"), MPLBACKEND="Agg", PYTHONUTF8="1")
    for key in ("PYTHONOPTIMIZE", "PYTHONPATH"):
        env.pop(key, None)

    def call(*args):
        print("Running", *args, flush=True)
        subprocess.run([sys.executable, "-B", *args], env=env, cwd=ROOT, check=True)

    def compare(record, proof_file):
        proof = read(proof_file)
        _, hashes = read_logs(record)
        check_evidence(proof, hashes)
        compare_proofs(reference, proof)

    print("Working directory:", folder, flush=True)
    reference = read(ROOT / "evidence/verified.json")
    _, hashes = read_logs(ROOT / "results")
    check_evidence(reference, hashes)
    call("scripts/validate_reproduction.py", "--results", ROOT / "results")
    call("scripts/check_exports.py")
    # Recompute the evidence from the stored inputs before producing any new log.
    call("scripts/verify_witnesses.py", "--results", ROOT / "results",
         "--out", folder / "archived_evidence.json")
    compare(ROOT / "results", folder / "archived_evidence.json")
    check_tree(ROOT, manifest)
    print("Preflight passed for", VERSION, "with eight archived logs.", flush=True)
    if preflight:
        return

    call("scripts/run_tests.py")
    call("scripts/check_endpoints.py")
    call("experiments/run_all.py")
    call("scripts/validate_reproduction.py", "--results", results)
    call("scripts/verify_witnesses.py", "--results", results, "--out", folder / "evidence.json")
    call("scripts/check_exports.py", "--results", results, "--proof", folder / "evidence.json")
    compare(results, folder / "evidence.json")
    print("Stored and regenerated proof records agree apart from input digests.", flush=True)
    call("scripts/check_mutations.py", "--results", results)
    call("scripts/check_integrity_mutations.py")
    call("price/check_profile.py")
    call("research/check_research.py")
    # Keep a separate numerical milestone for machines with a different renderer.
    print("Scientific checks passed. Checking four figure files next.", flush=True)
    call("figures/make_figures.py")
    names = {"Fig1.png", "Fig1.svg", "Fig2.png", "Fig2.svg"}
    entries = list(figures.iterdir())
    if ({p.name for p in entries} != names or figures.is_symlink()
            or any(not p.is_file() or p.is_symlink() for p in entries)):
        raise ValueError("unexpected figure output inventory")
    for name in sorted(names):
        data = (figures / name).read_bytes()
        if data != (ROOT / "figures" / name).read_bytes():
            raise ValueError(f"Figure differs: {name}. Check the fonts, renderer and library versions.")
        print(name, hashlib.sha256(data).hexdigest())
    # Detect accidental edits by subsequent scripts both to source files and replay results.
    compare(results, folder / "evidence.json")
    check_tree(ROOT, manifest)
    print("PASS: computation, evidence, negative controls, supplementary checks, figures and integrity.")


def main():
    if not __debug__:
        sys.exit("Enable assertions by omitting -O.")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, help="retain outputs in a new external directory")
    parser.add_argument("--manifest-sha256", help="trusted hash of SHA256SUMS.txt")
    parser.add_argument("--preflight-only", action="store_true", help="check the archive without full regeneration")
    args = parser.parse_args()
    digest, count = check_tree(ROOT, args.manifest_sha256)
    print(f"Checked {count} files. Manifest SHA-256 {digest}", flush=True)
    if args.output is None:
        parent = outside(Path(tempfile.gettempdir()))
        with tempfile.TemporaryDirectory(prefix="pareto_", dir=parent) as tmp:
            run(Path(tmp), digest, args.preflight_only)
    else:
        folder = outside(args.output.expanduser().resolve())
        folder.mkdir(exist_ok=False)
        run(folder, digest, args.preflight_only)


if __name__ == "__main__":
    try:
        main()
    except (ValueError, KeyError, OSError, TypeError, ArithmeticError, subprocess.CalledProcessError) as error:
        sys.exit(f"Verification failed: {error}")
