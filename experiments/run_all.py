# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Antonio Clim

from _common import RESULTS
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
for script in [
    "exp_knapsack_supported.py",
    "exp_negative_control.py",
    "exp_assignment.py",
    "exp_stability.py",
    "exp_fractional.py",
    "exp_fronts.py",
    "exp_diagnostics.py",
]:
    print(f"\n=== {script} ===")
    subprocess.run([sys.executable, "-B", str(HERE / script)], check=True)

subprocess.run([sys.executable, "-B", str(HERE.parent / "scripts/procurement.py"),
                "--out", str(RESULTS / "procurement.json")], check=True)
