# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Antonio Clim

"""Print reference digests for eight independently validated experiment logs.

Use only on a trusted generation of the eight reference logs. Never call this
script to approve the results under test. Normal replay only reads existing pins.
"""
import json
import sys
sys.dont_write_bytecode = True
from record_io import ROOT, reference

if __name__ == "__main__":
    print(json.dumps(reference(ROOT / "results"), sort_keys=True, indent=2))
