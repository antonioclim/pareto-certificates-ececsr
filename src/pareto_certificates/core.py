# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Antonio Clim

"""Verification on an explicit finite domain.

The supplied data model is a finite binary64 array of real values. The checks
compare scalarisations exactly as rationals of those values. Floats in the
result are display values. This cannot verify completeness of the supplied
domain, transcription of the original data or their physical accuracy.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from fractions import Fraction
from math import lcm, nextafter
from typing import Sequence

import numpy as np

Array = np.ndarray
_BAD = (ValueError, TypeError, ArithmeticError, IndexError)


@dataclass(frozen=True)
class CertificateResult:
    """Linear gaps exclude one decision. Chebyshev gaps exclude one image.

    gap_exact is None for an empty comparison set. When conversion to
    binary64 fails, display_status identifies omitted display values.
    For a strict linear gap,
    stability holds for objective perturbations strictly below the radius,
    holding the constraints and weights fixed. Exact fractions are strings
    in data, including for a gap too small to display in binary64.
    """
    verdict: str
    value_at_candidate: float | None = None
    gap: float | None = None
    stability_radius: float | None = None
    message: str = ""
    data: dict = field(default_factory=dict)


def _check_unmasked(x, name, *, numeric=False):
    """Inspect original components before coercion can erase type or mask.

    NumPy treats timedelta64 as an integer in some operations. Converting
    nanosecond-resolution temporal arrays to object can yield plain integers.
    """
    if np.ma.is_masked(x):
        raise ValueError(f"{name} contains masked data")
    if isinstance(x, (np.datetime64, np.timedelta64)) or (
            isinstance(x, np.ndarray) and x.dtype.kind in "mM"):
        raise ValueError(f"{name} contains temporal data")
    if numeric and (isinstance(x, (bool, np.bool_)) or (
            isinstance(x, np.ndarray) and x.dtype.kind == "b")):
        raise ValueError(f"{name} contains Boolean data")
    if isinstance(x, np.ndarray):
        if x.dtype.hasobject:
            for item in x.flat:
                _check_unmasked(item, name, numeric=numeric)
    elif isinstance(x, Sequence) and not isinstance(x, (str, bytes, bytearray)):
        for item in x:
            _check_unmasked(item, name, numeric=numeric)


def _array(x, ndim, name):
    """Fail closed on non-real, non-finite or silently narrowed input."""
    _check_unmasked(x, name, numeric=True)
    a = np.asarray(x)
    if a.ndim != ndim or a.dtype.kind not in 'iuf' or a.dtype.itemsize > 8:
        raise ValueError(f"{name} must be a real numeric array of rank {ndim}")
    b = a.astype(float, copy=False)
    if not np.all(np.isfinite(b)):
        raise ValueError(f"{name} must be finite")
    if a.dtype.kind in 'iu':
        if np.any(a > 2**53) or (a.dtype.kind == 'i' and np.any(a < -(2**53))):
            raise ValueError(f"{name} contains integers outside the safe binary64 range")
    elif not isinstance(x, (np.ndarray, np.generic, float)):
        # In a mixed sequence NumPy may already have converted an integer.
        for v in np.asarray(x, dtype=object).flat:
            if isinstance(v, np.ndarray) and v.ndim == 0:
                v = v.item()
            if isinstance(v, (int, np.integer)) and abs(int(v)) > 2**53:
                raise ValueError(f"{name} contains integers outside the safe binary64 range")
    return b


def _scalar(v, name):
    return float(_array(v, 0, name))


def _tolerance(tol):
    t = _scalar(tol, "tolerance")
    if t < 0:
        raise ValueError("tolerance must be non-negative")
    return t


def _matrix(Y):
    y = _array(Y, 2, "objective values")
    if not all(y.shape):
        raise ValueError("at least one row and one objective are required")
    return y


def _integer(i):
    return (isinstance(i, (int, np.integer)) and
            not isinstance(i, (bool, np.bool_, np.timedelta64, np.datetime64)))


def _index(i, n):
    if (not _integer(i)
            or not 0 <= i < n):
        raise ValueError("index outside its domain or not an integer")
    return int(i)


def _vector(x, n, name):
    a = _array(x, 1, name)
    if len(a) != n:
        raise ValueError(f"{name} must contain {n} entries")
    return a


def _dyadic(a):
    """Represent a binary64 array as Python integers over a common 2**k."""
    pairs = [v.as_integer_ratio() for v in a.ravel().tolist()]
    d = max(q for _, q in pairs)
    nums = np.array([n * (d // q) for n, q in pairs], dtype=object)
    return nums.reshape(a.shape), d


def _display(value, name, data):
    """Record a missing display value without changing the exact verdict."""
    if value is None:
        return None
    try:
        converted = float(value)
    except OverflowError:
        data.setdefault("display_status", {})[name] = "overflow"
        return None
    if not converted and value:
        data.setdefault("display_status", {})[name] = "underflow"
        return None
    return converted


def _radius(gap, data=None):
    """Round the displayed lower bound towards zero, never upwards."""
    if gap is None or gap < 0:
        return None
    if data is None:
        data = {}
    bound = gap / 2
    r = _display(bound, "stability_radius", data)
    if r is None:
        return None
    floor = nextafter(r, 0.) if Fraction(r) > bound else r
    if not floor and bound:
        data.setdefault("display_status", {})["stability_radius"] = "underflow"
        return None
    return floor


def _result(scores, denominator, i, efficient, data, linear):
    s0 = scores[i]
    best = min((v for j, v in enumerate(scores) if j != i), default=None)
    value = Fraction(s0, denominator)
    gap = None if best is None else Fraction(best - s0, denominator)
    data.update(value_exact=str(value), gap_exact=None if gap is None else str(gap))
    if gap is not None and gap < 0:
        verdict, msg = "notCertifiedByThisCertificate", "lower scalarised value found"
    else:
        strong = efficient or gap is None or gap > 0
        verdict = "certifiedParetoEfficient" if strong else "certifiedWeakPareto"
        msg = "verified on the supplied domain"
    return CertificateResult(verdict, _display(value, "value_at_candidate", data),
                             _display(gap, "gap", data),
                             _radius(gap, data) if linear else None, msg, data)


def dominates(fx: Array, fy: Array, weak: bool = False, tol: float = 0.) -> bool:
    """Under minimisation. A positive diagnostic tolerance is approximate."""
    x = _array(fx, 1, "fx")
    y = _vector(fy, len(x), "fy")
    if not len(x):
        raise ValueError("empty objective vector")
    t = _tolerance(tol)
    with np.errstate(over="raise"):
        if weak:
            return bool(np.all(x < y - t))
        return bool(np.all(x <= y + t) and np.any(x < y - t))


def pareto_status(values: Array, f0: Array, tol: float = 0.):
    """Direct weak and ordinary efficiency diagnostics against given rows."""
    y = _matrix(values)
    f = _vector(f0, y.shape[1], "candidate")
    t = _tolerance(tol)
    with np.errstate(over="raise"):
        better = y < f - t
        w = np.flatnonzero(better.all(axis=1)).tolist()
        e = np.flatnonzero((y <= f + t).all(axis=1) & better.any(axis=1)).tolist()
    return not w, not e, w, e


def active_constraints(g0: Array, tol: float = 0.) -> list[int]:
    """Positive tolerance is diagnostic only. Certificates require exact zero."""
    return np.flatnonzero(np.abs(_array(g0, 1, "g0")) <= _tolerance(tol)).tolist()


def check_linear_certificate(
    F_vals: Array,
    G_vals: Array | None,
    idx0: int,
    lam: Sequence[float],
    mu: Sequence[float] | None = None,
    active: Sequence[int] | None = None,
    tol: float = 1e-10,
) -> CertificateResult:
    """Verify linear support on all rows, with the candidate feasible for all G.

    An omitted G declares that each row is feasible. A supplied active list
    may select any distinct exactly active indices. The only tolerance is for
    the sum of input weights (capped at 1e-8). Normalise lambda exactly before
    use and retain the supplied multipliers. No negative gap is accepted.
    """
    try:
        f = _matrix(F_vals)
        i = _index(idx0, len(f))
        weights = _vector(lam, f.shape[1], "lambda")
        if np.any(weights < 0):
            raise ValueError("negative weight")
        a, d = _dyadic(weights)
        total = sum(a)
        if total <= 0 or abs(Fraction(total, d) - 1) > min(_tolerance(tol), 1e-8):
            raise ValueError("lambda must sum to one")
        g = np.empty((len(f), 0)) if G_vals is None else _array(G_vals, 2, "G")
        if len(g) != len(f) or np.any(g[i] > 0):
            raise ValueError("misaligned constraints or infeasible candidate")
        if active is None:
            indices = active_constraints(g[i])
        else:
            _check_unmasked(active, "active indices")
            indices = [_index(j, g.shape[1]) for j in active]
        if len(indices) != len(set(indices)) or np.any(g[i, indices] != 0):
            raise ValueError("active indices must be distinct and exactly active")
        mult = np.zeros(len(indices)) if mu is None else _vector(mu, len(indices), "mu")
        if np.any(mult < 0):
            raise ValueError("negative multiplier")
        objectives, den = _dyadic(f)
        scores, den = objectives @ a, den * total
        if indices:
            constraints, cden = _dyadic(g[:, indices])
            m, mden = _dyadic(mult)
            common = lcm(den, cden * mden)
            scores = scores * (common // den) + (constraints @ m) * (common // (cden * mden))
            den = common
        data = {"active": indices, "min_weight": float(Fraction(min(a), total)),
                "lambda_exact": [str(Fraction(v, total)) for v in a], "mu": mult.tolist()}
        return _result(scores, den, i, bool(min(a) > 0), data, linear=True)
    except _BAD as exc:
        return CertificateResult("invalidInput", message=str(exc))


def nondominated_indices(Y: Array, tol: float = 0.) -> list[int]:
    """All nondominated row indices, including ties. Defaults to exact comparisons."""
    y = _matrix(Y)
    t = _tolerance(tol)
    if not t and y.shape[1] == 2:
        # Process equal first coordinates as a group to keep duplicate minima.
        order = np.lexsort((y[:, 1], y[:, 0]))
        x, z = y[order].T
        starts = np.r_[0, np.flatnonzero(x[1:] != x[:-1]) + 1]
        minima = z[starts]
        front = minima < np.r_[np.inf, np.minimum.accumulate(minima)[:-1]]
        counts = np.diff(np.r_[starts, len(y)])
        keep = np.repeat(front, counts) & (z == np.repeat(minima, counts))
        return sorted(order[keep].tolist())
    return [i for i, row in enumerate(y) if pareto_status(y, row, t)[1]]


def _image(Y, idx0):
    y = _matrix(Y)
    i = _index(idx0, len(y))
    u, inv = np.unique(y, axis=0, return_inverse=True)
    return u, int(inv.ravel()[i])


def _base(y, r, w):
    both, d = _dyadic(np.vstack((y, r)))
    shifted = both[:-1] - both[-1]
    weights, wd = _dyadic(w)
    return (shifted * weights).max(axis=1), wd * d, shifted.sum(axis=1), d


def chebyshev_certificate(Y: Array, idx0: int, eta: float = 1.0, tol: float = 1e-12):
    """Construct an augmented Chebyshev proposal on distinct binary64 images.

    Compute bounds exactly for the rounded weights. A singleton has delta =
    +infinity, Delta0 = 0 and permits any positive rho. A nonpositive base gap
    yields rho = 0 (construction failed). Use chebyshev_certificate_exact
    for an exact construction. Only the checker issues a verdict.
    The legacy tolerance is validated for compatibility and never relaxes signs.
    """
    y, i = _image(Y, idx0)
    _tolerance(tol)
    eta = _scalar(eta, "eta")
    with np.errstate(over="raise", divide="raise", invalid="raise"):
        r = y.min(axis=0) - eta
        if not np.all(r < y.min(axis=0)):
            raise ValueError("reference is not strictly utopian")
        inv = 1. / (y[i] - r)
        w = inv / inv.sum()
        if not np.all(w > 0):
            raise ValueError("weight underflow")
    if len(y) == 1:
        return r, w, 1., float("inf"), 0., float("inf")
    b, bd, s, sd = _base(y, r, w)
    delta = Fraction(min(v - b[i] for j, v in enumerate(b) if j != i), bd)
    bound_sum = Fraction(max(abs(v - s[i]) for v in s), sd)
    if delta <= 0:
        return r, w, 0., float(delta), float(bound_sum), 0.
    if not bound_sum:
        return r, w, 1., float(delta), 0., float("inf")
    limit = delta / bound_sum
    rho = float(limit / 2)
    if not (0 < rho < limit):
        raise ValueError("no representable interior proposal at this scale")
    return r, w, rho, float(delta), float(bound_sum), float(limit)


def _chebyshev_parameters(y, r, w, rho):
    r = _vector(r, y.shape[1], "r")
    w = _vector(w, y.shape[1], "w")
    rho = _scalar(rho, "rho")
    if np.any(w <= 0) or rho <= 0 or not np.all(r < y.min(axis=0)):
        raise ValueError("require strict utopian r, w > 0 and rho > 0")
    return r, w, rho


def chebyshev_value(Y: Array, r: Array, w: Array, rho: float) -> Array:
    """Approximate values for display. The checker uses exact comparisons."""
    y = _matrix(Y)
    r, w, rho = _chebyshev_parameters(y, r, w, rho)
    with np.errstate(over="raise", invalid="raise"):
        return np.max(w * (y - r), axis=1) + rho * (y - r).sum(axis=1)


def check_chebyshev_certificate(
    Y: Array,
    idx0: int,
    r: Array,
    w: Array,
    rho: float,
    tol: float = 1e-12,
) -> CertificateResult:
    """Check all distinct images, with no relaxation of the exact gap sign."""
    try:
        y, i = _image(Y, idx0)
        _tolerance(tol)
        r, w, rho = _chebyshev_parameters(y, r, w, rho)
        b, bd, s, sd = _base(y, r, w)
        rn, rd = rho.as_integer_ratio()
        den = lcm(bd, sd * rd)
        scores = b * (den // bd) + s * (rn * (den // (sd * rd)))
        return _result(scores, den, i, True, {"distinct_images": len(y)}, linear=False)
    except _BAD as exc:
        return CertificateResult("invalidInput", message=str(exc))


def _fraction_image(Y, idx0):
    """Deduplicate binary64 images before converting them to exact rationals."""
    rows, i = _image(Y, idx0)
    return [tuple(map(Fraction, row)) for row in rows.tolist()], i


def chebyshev_certificate_exact(Y: Array, idx0: int, eta=1):
    """Construct exact parameters on the distinct binary64 objective images.

    Return (reference, normalised weights, rho, delta, Delta0, upper bound)
    using Fraction entries. None represents an absent rival or an unbounded
    upper limit. A dominated image returns zero rho. Check proposals with
    check_chebyshev_certificate_exact, without conversion to floating point.
    """
    from .support import _rational

    rows, i = _fraction_image(Y, idx0)
    offset = _rational(eta)
    if offset <= 0:
        raise ValueError("eta must be positive")
    ref = tuple(min(column) - offset for column in zip(*rows))
    target = rows[i]
    inv = [1 / (f - r) for f, r in zip(target, ref)]
    scale = sum(inv)
    weights = tuple(w / scale for w in inv)
    if len(rows) == 1:
        return ref, weights, Fraction(1), None, Fraction(0), None

    def margin(row):
        return max((f - r) / (b - r) for f, r, b in zip(row, ref, target)) - 1

    gap = min(margin(row) for j, row in enumerate(rows) if j != i) / scale
    total = sum(target)
    spread = max(abs(sum(row) - total) for row in rows)
    if gap <= 0:
        return ref, weights, Fraction(0), gap, spread, Fraction(0)
    limit = gap / spread if spread else None
    rho = limit / 2 if limit is not None else Fraction(1)
    return ref, weights, rho, gap, spread, limit


def check_chebyshev_certificate_exact(Y: Array, idx0: int, r, w, rho) -> CertificateResult:
    """Check rational parameters directly, independent of how they were chosen."""
    from .support import _rational

    try:
        rows, i = _fraction_image(Y, idx0)

        def parameters(values, name):
            _check_unmasked(values, name, numeric=True)
            a = np.asarray(values, dtype=object)
            if a.shape != (len(rows[i]),):
                raise ValueError(f"{name} must match the objective dimension")
            return tuple(map(_rational, a))

        reference, weights = parameters(r, "r"), parameters(w, "w")
        penalty = _rational(rho)
        if penalty <= 0 or min(weights) <= 0:
            raise ValueError("weights and augmentation must be positive")
        scores = []
        for row in rows:
            differences = [f - z for f, z in zip(row, reference)]
            if min(differences) <= 0:
                raise ValueError("reference must be strictly utopian")
            base = max(a * b for a, b in zip(weights, differences))
            scores.append(base + penalty * sum(differences))
        return _result(scores, 1, i, True, {"distinct_images": len(rows)}, linear=False)
    except _BAD as exc:
        return CertificateResult("invalidInput", message=str(exc))
