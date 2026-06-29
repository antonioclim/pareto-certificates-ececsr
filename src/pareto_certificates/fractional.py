# SPDX-License-Identifier: LicenseRef-Proprietary-Research-Reproducibility-1.0
# Copyright (c) 2026 Antonio Clim. All rights reserved.
# See LICENSE.txt for permitted scholarly reproducibility use.

"""Candidate-relative parametric certificate for fractional objectives (Proposition 2)."""
from __future__ import annotations

from typing import Callable

import numpy as np


def parametric_certificate(N: Callable, D: Callable, alternatives, x0) -> dict:
    """Check that x0's ratio N/D is unimprovable over the alternatives.

    Equivalent (Proposition 2) to x0 minimising P = N - r0*D with P(x0) = 0.
    Requires D > 0 on all alternatives.
    """
    d0 = float(D(x0))
    if d0 <= 0:
        raise ValueError("parametric certificate requires positive denominators")
    r0 = float(N(x0)) / d0
    worst = 0.0
    for x in alternatives:
        dx = float(D(x))
        if dx <= 0:
            raise ValueError("parametric certificate requires positive denominators")
        worst = min(worst, float(N(x)) - r0 * dx)
    return dict(r0=r0, certified=bool(worst >= -1e-12), min_parametric_value=worst)
