# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Antonio Clim

"""Strict local readers for the eight fixed experiment logs and their evidence.

The content fingerprints bind the published synthetic examples. Reproduction
never writes them. Each log also has a raw SHA-256 digest in its evidence file.
Only seven-run timings are permitted to vary across replays.
"""
from __future__ import annotations

import hashlib
import json
import math
from pathlib import Path
import statistics

ROOT = Path(__file__).resolve().parents[1]
PINS = ROOT / "scripts/reference_records.json"
PRIMARY = ("assignment_supported", "fractional", "knapsack_supported", "negative_control", "stability")
FILES = PRIMARY + ("procurement", "fronts", "diagnostics")
NAMES = frozenset(stem + ".json" for stem in FILES)
TIMING_COUNTS = {"assignment_supported": 9, "knapsack_supported": 12, "negative_control": 6}


def require(ok, message):
    if not ok:
        raise ValueError(message)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def unique_keys(pairs):
    result = dict(pairs)
    require(len(pairs) == len(result), "duplicate JSON key")
    return result


def finite_number(token):
    value = float(token)
    require(math.isfinite(value), "non-finite JSON number")
    return value


def decode(raw):
    return json.loads(raw.decode("utf-8"), object_pairs_hook=unique_keys,
                      parse_float=finite_number, parse_constant=finite_number)


def read(path):
    require(path.is_file() and not path.is_symlink(), "expected ordinary file: " + str(path))
    return decode(path.read_bytes())


def canonical(value):
    """Distinguish JSON numbers parsed as int, float or bool in this Python runtime."""
    return json.dumps(value, sort_keys=True, ensure_ascii=True,
                      allow_nan=False, separators=(",", ":")).encode("ascii")


VERSION = read(ROOT / "metadata/provenance.json")["version"]
require(type(VERSION) is str and VERSION, "missing source version")


def inventory(folder, names=NAMES):
    require(folder.is_dir() and not folder.is_symlink(), "expected a results directory")
    entries = list(folder.iterdir())
    require(all(p.is_file() and not p.is_symlink() for p in entries), "invalid results entry")
    delta = {p.name for p in entries} ^ set(names)
    require(not delta, "unexpected or missing files: " + str(sorted(delta)))


def check_median(record):
    sample, middle = record.get("repeats_ms"), record.get("median_ms")

    def valid(value):
        return type(value) in (float, int) and math.isfinite(value) and value >= 0

    require(type(sample) is list and len(sample) == 7 and all(map(valid, sample)),
            "invalid timing record (seven non-negative measurements required)")
    require(valid(middle) and middle == statistics.median(sample), "inconsistent median")


def record_digest(stem, data):
    """Check all timing records before removing only their numerical magnitudes."""
    count = 0

    def project(item):
        nonlocal count
        if type(item) is list:
            return [project(x) for x in item]
        if type(item) is dict:
            if "kit_version" in item:
                require(item["kit_version"] == VERSION, "wrong kit version in " + stem)
            timed = "repeats_ms" in item or "median_ms" in item
            if timed:
                check_median(item)
                count += 1
            return {k: (None if k in ("median_ms", "repeats_ms") else project(v))
                    for k, v in item.items()}
        return item

    rows = data if type(data) is list else [data]
    require(rows and all(type(d) is dict and d.get("kit_version") == VERSION for d in rows),
            "missing data or wrong kit version in " + stem)
    digest = sha(canonical(project(data)))
    require(count == TIMING_COUNTS.get(stem, 0), "wrong number of timing records: " + stem)
    return digest


def reference(folder):
    """Maintainer operation on separately validated source logs. No file writes."""
    inventory(folder)
    return {"kit_version": VERSION, "content_sha256": {
        n: record_digest(n[:-5], read(folder / n)) for n in sorted(NAMES)}}


def read_logs(folder):
    """Return records and their raw hashes from a single read of each input."""
    inventory(folder)
    pins = read(PINS)
    require(type(pins) is dict and set(pins) == {"kit_version", "content_sha256"}
            and pins["kit_version"] == VERSION and type(pins["content_sha256"]) is dict
            and set(pins["content_sha256"]) == NAMES, "invalid reference inventory or version")
    records, hashes = {}, {}
    for stem in FILES:
        name = stem + ".json"
        raw = (folder / name).read_bytes()
        data = decode(raw)
        require(record_digest(stem, data) == pins["content_sha256"][name],
                "reference content mismatch: " + name)
        hashes[name] = sha(raw)
        records[stem] = data
    return records, hashes


def check_evidence(proof, hashes):
    """Verify every input digest, including all three supplementary records."""
    require(type(proof) is dict and proof.get("kit_version") == VERSION, "wrong proof version")
    require(type(proof.get("sha256")) is dict and set(proof["sha256"]) == NAMES
            and set(hashes) == NAMES and hashes == proof["sha256"], "expected all eight matching digests")
    snapshot = read(ROOT / "metadata/environment_snapshot.json")
    require(snapshot.get("kit") == VERSION and type(proof.get("numpy")) is str
            and proof["numpy"] == snapshot.get("numpy"), "environment record mismatch")


def compare_proofs(first, second):
    """Allow timing differences to affect digests only. Inputs must pass check_evidence first."""
    clean = lambda a: {k: v for k, v in a.items() if k != "sha256"}
    require(canonical(clean(first)) == canonical(clean(second)),
            "stored and recomputed proofs differ beyond raw input digests")
