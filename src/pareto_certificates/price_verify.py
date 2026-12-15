# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Antonio Clim

"""Independent check of a price adjustment certificate, using the standard library.

Run this file with a trusted catalogue and a proof file as its two arguments.
Only a separate source of the first file can establish its provenance.
The verifier neither constructs a profile nor calls an optimiser.
"""
from fractions import Fraction
from hashlib import sha256
import json
from math import ceil, floor
from pathlib import Path
import re
import sys

CATALOGUE = "bid-catalogue-1"
CERTIFICATE = "price-certificate-1"
RULE = "capacity-then-inclusive-recap.independent-symmetric-prices.nonnegative.continuous-rate.ties"
SIZE_LIMIT = 4_000_000


def _check(condition, reason):
    if not condition:
        raise ValueError(reason)


def _unique_pairs(pairs):
    out = {}
    for key, value in pairs:
        _check(key not in out, "duplicate-key")
        out[key] = value
    return out


def _invalid_constant(_):
    raise ValueError("constant")


def decode(raw):
    """Read exactly one UTF-8 JSON object, rejecting duplicate properties at all levels."""
    _check(type(raw) is bytes and 0 < len(raw) <= SIZE_LIMIT, "size-or-encoding")
    try:
        data = json.loads(raw.decode("utf-8"), object_pairs_hook=_unique_pairs,
                          parse_constant=_invalid_constant)
    except RecursionError as exc:
        raise ValueError("nesting") from exc
    _check(type(data) is dict, "keys")
    return data


def encode(data):
    """The exchange uses compact ASCII with sorted keys and unaltered array order."""
    return json.dumps(data, sort_keys=True, separators=(",", ":"), ensure_ascii=True,
                      allow_nan=False).encode("ascii")


def _fields(item, fields):
    _check(type(item) is dict and set(item) == set(fields.split()), "keys")


def _label(item):
    _check(type(item) is str and re.fullmatch(r"[A-Za-z][A-Za-z0-9._-]{0,63}", item), "id")
    return item


def _lots(item):
    _check(type(item) is int and 0 <= item <= 10**12, "integer")
    return item


def _amount(item, length=256):
    # Conversion from decimal digits forces arithmetic on Python integers.
    _check(type(item) is str and len(item) <= length and
           re.fullmatch(r"[0-9]+(?:/[1-9][0-9]*)?", item), "rational-type")
    value = Fraction(item)
    _check(str(value) == item, "noncanonical-rational")
    return value


def parse_catalogue(raw):
    """Return decoded context, target ID, capacity-eligible rows, price cap and price step."""
    data = decode(raw)
    _fields(data, "schema catalogue rule currency duration capacity_unit demand tick cap target rows")
    _check(data["schema"] == CATALOGUE and data["rule"] == RULE, "rule")
    _check((data["currency"], data["duration"], data["capacity_unit"]) == ("EUR", "day", "lot"),
           "units")
    _label(data["catalogue"])
    target = _label(data["target"])
    demand = _lots(data["demand"])
    step, cap = _amount(data["tick"]), _amount(data["cap"])
    _check(step > 0 and demand > 0, "domain")
    rows = data["rows"]
    _check(type(rows) is list and rows, "rows")
    eligible, seen = {}, set()
    for row in rows:
        _fields(row, "id price days capacity")
        key = _label(row["id"])
        _check(key not in seen, "duplicate-id")
        seen.add(key)
        price, days = _amount(row["price"]), _amount(row["days"])
        _check((price / step).denominator == 1, "off-grid")
        if _lots(row["capacity"]) >= demand:
            eligible[key] = price, days
    _check(target in eligible and eligible[target][0] <= cap, "target-ineligible")
    return data, target, eligible, cap, step


def _lower_bound(ids, rows, target, cap, r, attained):
    """Opposing bids rule out every smaller radius, including r itself if open."""
    p, d = rows[target]
    _check(type(ids) is list and len(ids) <= 2, "witness-shape")
    _check(all(_label(j) in rows and j != target for j in ids) and len(ids) == len(set(ids)),
           "witness-id")
    if not ids:
        _check(attained and r == 0, "absent-witness")
        return
    _check(all(rows[j][0] + r <= cap for j in ids), "witness-ineligible")
    s, t = rows[ids[0]]
    if len(ids) == 1:
        _check(t <= d, "too-slow")
        average = s
    else:
        u, w = rows[ids[1]]
        _check(t < d < w, "order")
        average = ((w - d) * s + (d - t) * u) / (w - t)
    _check(p - average >= 2 * r, "lower-bound")
    if not attained:
        # A strict average obstruction needs a fast bid at the cap.
        _check(len(ids) == 2 and p - average > 2 * r and s + r == cap, "open-witness")


def verify(trusted_bytes, proof_bytes):
    """Return checked quantities or raise ValueError. Both arguments must be bytes.

    A rate for an unattained infimum is a right-hand limiting witness. The same
    rate must support the target at the first admissible discrete adjustment.
    """
    trusted, target, rows, cap, step = parse_catalogue(trusted_bytes)
    record = decode(proof_bytes)
    _fields(record, "schema input sha256 proof")
    _check(record["schema"] == CERTIFICATE, "scheme")
    try:
        submitted = encode(record["input"])
    except RecursionError as exc:
        raise ValueError("nesting") from exc
    digest = sha256(submitted).hexdigest()
    _check(digest == record["sha256"], "internal-digest")
    # Canonical comparison distinguishes true from 1. An equal object already
    # passed the independent input checks above.
    if submitted != encode(trusted):
        parse_catalogue(submitted)
        raise ValueError("external-context")

    claim = record["proof"]
    _fields(claim, "infimum attained rate lower minimum_on_grid")
    r, v, m = (_amount(claim[k], 4096) for k in ("infimum", "rate", "minimum_on_grid"))
    attained = claim["attained"]
    p, d = rows[target]
    _check(type(attained) is bool and 2 * r <= p, "boundary")
    _lower_bound(claim["lower"], rows, target, cap, r, attained)

    # At the continuous boundary only the unattained case drops equality.
    score = p - r + v * d
    for j, (s, t) in rows.items():
        if j != target and (s + r < cap or (attained and s + r == cap)):
            _check(score <= s + r + v * t, "global-rate")

    _check(m == step * (ceil(r / step) if attained else floor(r / step) + 1), "lattice")
    # Explicitly reapply the inclusive cap at the discrete amount.
    score = max(0, p - m) + v * d
    for j, (s, t) in rows.items():
        if j != target and s + m <= cap:
            _check(score <= s + m + v * t, "lattice-global")
    return {"target": target, "infimum": str(r), "attained": attained, "rate": str(v),
            "minimum_on_grid": str(m), "capacity_eligible": len(rows), "input_digest": digest}


def read_bytes(path):
    with Path(path).open("rb") as stream:
        return stream.read(SIZE_LIMIT + 1)


if __name__ == "__main__":
    if len(sys.argv) != 3:
        sys.exit("Usage: price_verify.py TRUSTED.json PROOF.json")
    try:
        answer = verify(read_bytes(sys.argv[1]), read_bytes(sys.argv[2]))
    except (ValueError, TypeError, ArithmeticError, RecursionError, OSError) as exc:
        sys.exit("Rejected: " + str(exc))
    print(json.dumps(answer, sort_keys=True))
