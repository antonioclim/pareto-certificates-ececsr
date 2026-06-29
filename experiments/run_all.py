# SPDX-License-Identifier: LicenseRef-Proprietary-Research-Reproducibility-1.0
# Copyright (c) 2026 Antonio Clim. All rights reserved.
# See LICENSE.txt for permitted scholarly reproducibility use.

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
]:
    print(f"\n=== {script} ===")
    subprocess.run([sys.executable, str(HERE / script)], check=True)
