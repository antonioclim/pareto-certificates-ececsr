# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Antonio Clim

"""Read the kit's JSON records without implicit type coercion or duplicate fields."""
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent


def require(condition, context):
    if not condition:
        raise ArithmeticError(context)


def unique_pairs(items):
    result = {}
    for key, value in items:
        if key in result:
            raise ValueError(f"duplicate JSON field {key!r}")
        result[key] = value
    return result


def invalid(name):
    raise ValueError(f"invalid JSON number {name!r}")


def decode(raw):
    data = json.loads(raw.decode("utf-8"), object_pairs_hook=unique_pairs, parse_constant=invalid)
    # This also rejects numbers parsed as infinities, e.g. 1e500.
    json.dumps(data, allow_nan=False)
    return data


def read(name, old=False):
    base = ROOT / "historical" / "v1.1.0" if old else ROOT
    return decode((base / "results" / (name + ".json")).read_bytes())


def canonical(data):
    return json.dumps(data, allow_nan=False, sort_keys=True, separators=(",", ":"), ensure_ascii=True)
