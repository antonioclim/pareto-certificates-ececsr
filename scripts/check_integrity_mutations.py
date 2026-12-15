# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Antonio Clim

"""Independent negative controls for the source inventory, all eight logs and evidence.

Every change is made to an in-memory object or a disposable copy. The same
baseline must pass before and after the adversarial examples.
"""
from __future__ import annotations

import copy
from pathlib import Path
import shutil
import sys
import tempfile

sys.dont_write_bytecode = True
from check_integrity import verify as check_tree
from record_io import ROOT, NAMES, read_logs, read, canonical, check_evidence, compare_proofs, sha, require
import check_exports as reader


def run(tmp):
    rejected = []

    def reject(label, function, *args):
        try:
            function(*args)
        except ValueError:
            rejected.append(label)
        else:
            raise RuntimeError("unexpected acceptance: " + label)

    tree = tmp / "source"
    tree.mkdir()
    (tree / "one").write_bytes(b"one")
    (tree / "two").write_bytes(b"two")
    first = (sha(b"one") + "  one\n").encode()
    full = first + (sha(b"two") + "  two\n").encode()
    m = tree / "SHA256SUMS.txt"
    m.write_bytes(full)
    trusted = sha(full)
    check_tree(tree, trusted)
    for label, content in (
            ("empty manifest", b""), ("partial manifest", first),
            ("duplicate entry", full + first), ("duplicate case", full + first.replace(b"one", b"ONE")),
            ("non-canonical path", full + first.replace(b"one", b"path/../one")),
            ("manifest self-reference", full + first.replace(b"one", b"SHA256SUMS.txt"))):
        m.write_bytes(content)
        reject(label, check_tree, tree)
    m.write_bytes(full)
    extra = tree / ".extra"
    extra.write_bytes(b"unlisted")
    reject("unlisted hidden file", check_tree, tree)
    extra.unlink()
    extra.mkdir()
    reject("unlisted directory", check_tree, tree)
    extra.rmdir()
    (tree / "two").write_bytes(b"changed")
    reject("altered file", check_tree, tree)
    m.write_bytes(first)
    reject("omitted altered file", check_tree, tree)
    m.write_bytes(first + (sha(b"changed") + "  two\n").encode())
    check_tree(tree)
    reject("untrusted replacement manifest", check_tree, tree, trusted)
    m.write_bytes(full)
    (tree / "two").write_bytes(b"two")
    check_tree(tree, trusted)

    logs = tmp / "results"
    shutil.copytree(ROOT / "results", logs)
    original, hashes = read_logs(logs)
    evidence = read(ROOT / "evidence/verified.json")
    check_evidence(evidence, hashes)
    compare_proofs(evidence, copy.deepcopy(evidence))
    reader.dual_check(evidence, original["assignment_supported"])
    reader.procurement(original["procurement"])
    reader.diagnostics(original["diagnostics"])
    reader.fronts(original["fronts"], original["negative_control"])
    for name in sorted(NAMES):
        source = logs / name
        raw = source.read_bytes()
        source.write_bytes(b"{}")
        reject("empty " + name, read_logs, logs)
        source.unlink()
        reject("missing " + name, read_logs, logs)
        source.write_bytes(raw)

    extra = logs / "unexpected.json"
    extra.write_bytes(b"{}")
    reject("ninth log", read_logs, logs)
    extra.unlink()

    source = logs / "fractional.json"
    raw = source.read_bytes()
    source.write_bytes(b'{"certified":false,' + raw.lstrip()[1:])
    reject("duplicate status", read_logs, logs)
    source.write_bytes(b'{"n":1e9999}')
    reject("non-finite exponent", read, source)
    source.write_bytes(b'{"n":NaN}')
    reject("non-finite literal", read, source)
    source.write_bytes(raw)

    def triple(doc):
        reader.fronts(doc, original["negative_control"])

    mutations = (
        ("wrong decision count type", "fractional", ["feasible_decisions"], 511.0, None),
        ("false run flag", "stability", ["failed"], False, None),
        ("eligible set", "procurement", ["K0"], ["C"], reader.procurement),
        ("augmentation", "procurement", ["D_on_K0", "rho"], "0", reader.procurement),
        ("cost threshold", "procurement", ["D_purchasing_rules", "minimum_D_excess_EUR"], "2501", reader.procurement),
        ("gap magnitude", "fronts", ["instances", 0, "rows", 0, "chebyshev", "augmented_gap"], "99999", triple),
        ("zero gap", "fronts", ["instances", 0, "rows", 0, "chebyshev", "augmented_gap"], "0", triple),
        ("false minimum", "fronts", ["instances", 0, "rows", 0, "search", "trace", 0, "minimum_exact"], "99999", triple),
        ("diagnostic status", "diagnostics", ["three_objectives", "search", "certified"], True, reader.diagnostics),
        ("promoted proposal", "assignment_supported", [0, "certified"], True, None),
    )
    for label, stem, keys, wrong, semantic in mutations:
        source = logs / (stem + ".json")
        raw = source.read_bytes()
        doc = copy.deepcopy(original[stem])
        row = doc
        for key in keys[:-1]:
            row = row[key]
        old = row[keys[-1]]
        require(type(old) is not type(wrong) or old != wrong, "unchanged mutation: " + label)
        row[keys[-1]] = wrong
        source.write_bytes(canonical(doc))
        reject(label, read_logs, logs)
        if semantic:
            reject("arithmetic: " + label, semantic, doc)
        if stem == "assignment_supported":
            replacement = copy.deepcopy(evidence)
            replacement["sha256"][source.name] = sha(source.read_bytes())
            reject("arithmetic: promoted proposal with replacement hash", reader.dual_check, replacement, doc)
        source.write_bytes(raw)

    source = logs / "knapsack_supported.json"
    raw = source.read_bytes()
    sample = copy.deepcopy(original["knapsack_supported"])
    sample[0].update(repeats_ms=[1] * 7, median_ms=1)
    source.write_bytes(canonical(sample))
    read_logs(logs)  # Consistent numerical timings may change.
    for value in (True, 2):
        sample[0]["median_ms"] = value
        source.write_bytes(canonical(sample))
        reject("invalid median " + str(value), read_logs, logs)
    source.write_bytes(raw)

    for label, key, wrong in (
            ("empty digests", "sha256", {}), ("missing digests", "sha256", dict(list(hashes.items())[:-1])),
            ("spurious digest", "sha256", dict(hashes, extra="0" * 64)),
            ("wrong digest", "sha256", {**hashes, "diagnostics.json": "0"*64}),
            ("wrong kit version", "kit_version", "0.0"), ("wrong environment", "numpy", "0.0")):
        reject(label, check_evidence, {**evidence, key:wrong}, hashes)
    altered = copy.deepcopy(evidence)
    altered["summary"]["verified_global"] = 21.0
    reject("float proof count", compare_proofs, evidence, altered)
    stored, fresh_hashes = read_logs(logs)
    check_evidence(evidence, fresh_hashes)
    require(fresh_hashes == hashes and canonical(stored) == canonical(original), "baseline not restored")
    print(f"Passed {len(rejected)} additional rejection checks on inventory, content and arithmetic.")
    return rejected


if __name__ == "__main__":
    with tempfile.TemporaryDirectory(prefix="record_controls_") as folder:
        run(Path(folder))
