# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Antonio Clim

"""Candidate-relative parametric certificate for one ratio."""
from __future__ import annotations

from fractions import Fraction
from typing import Callable

import numpy as np

from .core import _check_unmasked, _scalar, _display
from .support import _rational


def _decision_key(x):
    """Compare shape and exact coordinates without promoting integers to floats."""
    _check_unmasked(x, "decision")
    values = np.asarray(x, dtype=object)

    def key(v):
        if isinstance(v, (bool, np.bool_)):
            return bool, bool(v)
        # A display conversion can lose terminal NULs or substitute an enum
        # name. Slice the base value, bypassing overridden conversions.
        if isinstance(v, str):
            return str, str.__getitem__(v, slice(None))
        if isinstance(v, bytes):
            return bytes, bytes.__getitem__(v, slice(None))
        return Fraction, _rational(v)

    return values.shape, tuple(key(v) for v in values.flat)


def parametric_certificate(N: Callable, D: Callable, alternatives, x0) -> dict:
    """Check the sign of N - r0*D exactly for supplied binary64 values.

    The candidate must occur in the supplied feasible set. Decisions are
    scalars or rectangular arrays of finite numbers (integers, Fractions or
    binary floats), Booleans, strings or bytes. Membership requires the same
    shape and exact coordinates. Boolean and textual labels are distinct
    from numbers. The caller supplies deterministic objective functions
    and is responsible for completeness. Keys refer to the supplied
    values. Use ordinary Python strings or object arrays if trailing
    NULs matter: fixed-width NumPy text arrays may already have lost
    those distinctions. If display conversion fails, consult the
    exact strings and display_status.
    """
    def pair(x):
        n = Fraction(_scalar(N(x), "numerator"))
        d = Fraction(_scalar(D(x), "denominator"))
        if d <= 0:
            raise ValueError("parametric certificate requires positive denominators")
        return n, d

    candidate = _decision_key(x0)
    n0, d0 = pair(x0)
    r0 = n0 / d0
    worst = Fraction(0)
    found = False
    for x in alternatives:
        current = _decision_key(x)
        n, d = pair(x)
        if current == candidate:
            if (n, d) != (n0, d0):
                raise ValueError("candidate values are inconsistent")
            found = True
        worst = min(worst, n - r0 * d)
    if not found:
        raise ValueError("candidate missing from supplied domain")
    result = {}
    result.update(r0=_display(r0, "r0", result), certified=worst >= 0,
                  min_parametric_value=_display(worst, "min_parametric_value", result),
                  r0_exact=str(r0), min_parametric_value_exact=str(worst))
    return result
