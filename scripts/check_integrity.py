#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Antonio Clim

"""Verify the exact extracted inventory. Supply the trusted manifest digest if available."""
from __future__ import annotations

import argparse
import hashlib
from pathlib import Path
import re
import sys
import unicodedata

ROOT = Path(__file__).resolve().parents[1]
NAME = "SHA256SUMS.txt"


def verify(root, expected_sha256=None):
    """Match ordinary files and directories bijectively to the manifest and its parents."""
    source = root / NAME
    if not source.is_file() or source.is_symlink():
        raise ValueError("missing or linked manifest")
    raw = source.read_bytes()
    signature = hashlib.sha256(raw).hexdigest()
    if expected_sha256 is not None and signature != expected_sha256:
        raise ValueError("manifest hash differs from supplied digest")
    if not raw or not raw.endswith(b"\n") or b"\r" in raw:
        raise ValueError("expected a non-empty LF-terminated manifest")
    names = {}
    seen = {NAME.casefold()}
    for line in raw.decode("utf-8").split("\n")[:-1]:
        fields = re.fullmatch(r"([0-9a-f]{64})  ([^\x00-\x1f\x7f]+)", line)
        if not fields:
            raise ValueError("invalid manifest record")
        digest, key = fields.groups()
        spelling = unicodedata.normalize("NFC", key.casefold())
        if (spelling in seen or "\\" in key or ":" in key
                or any(not part or part in {".", ".."} or part.strip() != part or part.endswith(".")
                       for part in key.split("/"))):
            raise ValueError("duplicate or invalid relative path: " + key)
        names[key] = digest
        seen.add(spelling)
    folders = {parent.as_posix() for key in names for parent in Path(key).parents
               if parent.as_posix() != "."}
    remaining = set(names)

    def visit(folder):
        for path in folder.iterdir():
            key = path.relative_to(root).as_posix()
            if path.is_symlink():
                raise ValueError("linked entry: " + key)
            if path.is_dir():
                if key not in folders:
                    raise ValueError("unexpected directory: " + key)
                visit(path)
            elif not path.is_file():
                raise ValueError("non-file entry: " + key)
            elif key != NAME:
                if key not in remaining:
                    raise ValueError("unlisted file: " + key)
                remaining.remove(key)
                if hashlib.sha256(path.read_bytes()).hexdigest() != names[key]:
                    raise ValueError("mismatch: " + key)

    visit(root)
    if remaining:
        raise ValueError("missing: " + str(sorted(remaining)))
    if source.read_bytes() != raw:
        raise ValueError("manifest changed during check")
    return signature, len(names)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--manifest-sha256", help="trusted SHA-256 of SHA256SUMS.txt")
    args = parser.parse_args()
    try:
        digest, count = verify(ROOT, args.manifest_sha256)
    except (ValueError, OSError) as exc:
        sys.exit(f"Integrity check failed: {exc}")
    print(f"Integrity check passed for {count} files. Manifest SHA-256 {digest}")


if __name__ == "__main__":
    main()
