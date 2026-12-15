# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Antonio Clim

"""Exact price caps for one target, a finite catalogue and one nonnegative daily rate.

Construct the profile once with build_profile. Query it at any inclusive cap at
or above the target's price. Use issue on a complete JSON catalogue to obtain
a portable certificate and price_verify.py to validate one independently.
"""
from bisect import bisect_right
from fractions import Fraction
from hashlib import sha256
from math import ceil, floor, gcd
import sys
from typing import NamedTuple

if __package__:
    from . import price_verify as exchange
else:  # standalone standard-library use
    import price_verify as exchange


def _exact(value):
    """Forbid booleans, floats and fixed-width integers hidden inside Fraction."""
    if type(value) is int:
        value = Fraction(value)
    if (type(value) is not Fraction or type(value.numerator) is not int
            or type(value.denominator) is not int or value.denominator <= 0
            or value.numerator < 0 or gcd(value.numerator, value.denominator) != 1):
        raise ValueError("use nonnegative integers or fractions with native integer components")
    return value


class Threshold(NamedTuple):
    """Rival positions in lower refer to the supplied capacity-eligible catalogue."""

    infimum: Fraction
    attained: bool
    rate: Fraction
    lower: tuple[int, ...]

    def minimum_on_grid(self, step):
        """For prices initially on this lattice and a continuous daily rate."""
        u = _exact(step)
        if not u or type(self.attained) is not bool:
            raise ValueError("positive price step and a Boolean boundary flag required")
        units = _exact(self.infimum) / u
        return u * (ceil(units) if self.attained else floor(units) + 1)


class _Rise(NamedTuple):
    price: Fraction
    height: Fraction
    lower: tuple[int, ...]


def _lower_hull(slower):
    """Return the lower convex chain of (days, price, position) triples."""
    hull = []
    for t, s, j in sorted(slower):
        if hull and hull[-1][0] == t:
            continue  # the cheapest bid at that duration was processed first
        while len(hull) >= 2:
            (a, b, _), (x, y, _) = hull[-2:]
            if (y - b) * (t - x) < (s - y) * (x - a):
                break
            hull.pop()
        hull.append((t, s, j))
    return tuple(hull)


def _slope(hull, days, price):
    """Find the smallest negative secant slope from a point left of the hull."""
    if not hull:
        return Fraction(0), None
    lo, hi = 0, len(hull) - 1
    while lo < hi:
        mid = (lo + hi) // 2
        x, y, _ = hull[mid]
        u, v, _ = hull[mid + 1]
        if (y - price) * (u - days) <= (v - price) * (x - days):
            hi = mid
        else:
            lo = mid + 1
    x, y, k = hull[lo]
    if y >= price:
        return Fraction(0), None
    return (y - price) / (x - days), k


class PriceProfile(NamedTuple):
    """Immutable profile returned by build_profile. Construction costs O(n log n)."""

    price: Fraction
    days: Fraction
    floor: Fraction
    floor_rivals: tuple[int, ...]
    starts: tuple[Fraction, ...]
    rises: tuple[_Rise, ...]
    hull: tuple[tuple[Fraction, Fraction, int], ...]

    def unattained_intervals(self):
        """List half-open cap intervals [left, right), clipped to the eligible domain."""
        return tuple((max(self.price, start), rise.price + rise.height)
                     for start, rise in zip(self.starts, self.rises)
                     if rise.price + rise.height > self.price)

    def query(self, cap):
        """Return the infimum, attainment, limiting rate and lower bound in O(log n)."""
        c = _exact(cap)
        if c < self.price:
            raise ValueError("the target must be initially eligible")
        k = bisect_right(self.starts, c) - 1
        if k < 0:
            r, attained, ids = self.floor, True, self.floor_rivals
        else:
            s, h, ids = self.rises[k]
            r = min(c - s, h)
            attained = c >= s + h
        v = -_slope(self.hull, self.days, self.price - 2 * r)[0]
        return Threshold(r, attained, v, ids)


def build_profile(bids, target):
    """Use ordered (price, days) rows after capacity screening, before any cap.

    Target is a zero-based integer position. Preserve distinct bids even when
    their (price, days) coordinates coincide. Every scalar must be a nonnegative
    Python int or Fraction with Python integer components.
    """
    if (type(bids) not in (tuple, list) or type(target) is not int
            or not 0 <= target < len(bids)):
        raise ValueError("ordered bids and a valid target position required")
    if any(type(row) not in (tuple, list) or len(row) != 2 for row in bids):
        raise ValueError("each bid must be a price and duration pair")
    p, d = map(_exact, bids[target])
    faster, slower = [], []
    base, lower = Fraction(0), ()
    for j, row in enumerate(bids):
        if j == target:
            continue
        s, t = map(_exact, row)
        if t < d:
            faster.append((s, t, j))
        elif t > d:
            slower.append((t, s, j))
        elif p - s > 2 * base:
            base, lower = (p - s) / 2, (j,)

    hull = _lower_hull(slower)
    heights = []
    for s, t, j in faster:
        m, k = _slope(hull, t, s)
        h = (p - s - (d - t) * m) / 2
        if h > base:
            heights.append((s, -h, (j,) if k is None else (j, k)))

    # At equal prices keep only the largest height. A cheaper faster bid
    # already reaching that height dominates the entire contribution.
    prev = base
    starts, rises = [], []
    for s, negative, ids in sorted(heights):
        if -negative > prev:
            starts.append(s + prev)
            rises.append(_Rise(s, -negative, ids))
            prev = -negative
    return PriceProfile(p, d, base, lower, tuple(starts), tuple(rises), hull)


def _record(context, names, step, threshold):
    """Serialise a generated threshold. Acceptance requires a separate verifier."""
    r, attained, v, lower = threshold
    if type(lower) is not tuple or any(type(j) is not int or not 0 <= j < len(names)
                                      for j in lower):
        raise ValueError("invalid lower-bound positions")
    claim = {"infimum": str(_exact(r)), "attained": attained, "rate": str(_exact(v)),
             "lower": [names[j] for j in lower],
             "minimum_on_grid": str(threshold.minimum_on_grid(step))}
    return exchange.encode({"schema": exchange.CERTIFICATE, "input": context,
                            "sha256": sha256(exchange.encode(context)).hexdigest(),
                            "proof": claim})


def issue(catalogue_bytes):
    """Generate and cross-check a portable record. Return canonical JSON bytes."""
    context, target, rows, cap, step = exchange.parse_catalogue(catalogue_bytes)
    names = tuple(rows)
    profile = build_profile(tuple(rows.values()), names.index(target))
    proof = _record(context, names, step, profile.query(cap))
    exchange.verify(catalogue_bytes, proof)
    return proof


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit("Usage: price_profile.py CATALOGUE.json")
    try:
        proof = issue(exchange.read_bytes(sys.argv[1]))
    except (ValueError, TypeError, ArithmeticError, RecursionError, OSError) as exc:
        sys.exit("Rejected: " + str(exc))
    sys.stdout.buffer.write(proof)
