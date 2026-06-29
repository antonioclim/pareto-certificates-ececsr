#!/usr/bin/env python3
"""Verify SHA256 checksums recorded in SHA256SUMS.txt."""
from __future__ import annotations

import hashlib
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
CHECKSUMS = ROOT / "SHA256SUMS.txt"


def main() -> int:
    failures: list[str] = []
    for raw in CHECKSUMS.read_text(encoding="utf-8").splitlines():
        if not raw.strip():
            continue
        expected, path = raw.split(maxsplit=1)
        path = path.strip().lstrip("*")
        p = ROOT / path
        if not p.exists():
            failures.append(f"missing: {path}")
            continue
        observed = hashlib.sha256(p.read_bytes()).hexdigest()
        if observed != expected:
            failures.append(f"mismatch: {path}")
    if failures:
        print("Integrity check failed:")
        for item in failures:
            print(f"- {item}")
        return 1
    print("Integrity check passed.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
