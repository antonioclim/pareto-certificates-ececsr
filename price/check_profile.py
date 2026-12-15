# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Antonio Clim

"""Reproduce the price-profile evidence, using only the Python standard library."""
from collections import Counter
import copy
from fractions import Fraction as Q
import hashlib
from itertools import combinations_with_replacement, product
import json
from pathlib import Path
from random import Random
import sys

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(ROOT / "src" / "pareto_certificates"))
sys.path.insert(0, str(HERE))

from price_profile import Threshold, _record, build_profile, issue
from price_verify import CATALOGUE, RULE, decode, encode, verify
from single_cap import single_cap

ORDERED_DIGEST = "192ec213f97e65722ecf4ed20d9676c8263516e65416813682259d93d381206d"
EXAMPLES = (("ABCDE", 16000), ("ABCDE", 16500), ("ABCDE", 17250),
            ("plusF", 20000), ("plusG", 16500), ("plusG", 16750),
            ("plusH15", 20000), ("plusH20", 20000))


def require(ok, label):
    if not ok:
        raise ArithmeticError(label)


def context(rows, i, cap, name, tick="1/100"):
    return dict(schema=CATALOGUE, catalogue=name, rule=RULE, currency="EUR",
                duration="day", capacity_unit="lot", demand=10, tick=tick,
                cap=str(cap), target=rows[i][0],
                rows=[dict(id=k, price=str(s), days=str(t), capacity=b) for k, s, t, b in rows])


def _digest(obj):
    return hashlib.sha256(encode(obj)).hexdigest()


def base_rows():
    raw = decode((ROOT / "results" / "procurement.json").read_bytes())["V"]
    catalogue = [(k, 1000 * o["price"], o["days"], o["lots"]) for k, o in sorted(raw.items())]
    require(encode(catalogue) == encode([("A", 10000, 5, 10), ("B", 16000, 1, 11),
                                         ("C", 8000, 4, 8), ("D", 14000, 4, 11),
                                         ("E", 11000, 6, 11)]), "five original bids")
    return catalogue


def variants():
    base = base_rows()
    return {"ABCDE": base, "plusF": base + [("F", 9000, 5, 10)],
            "plusG": base + [("G", 15000, 3, 10)], "plusH15": base + [("H", 15000, 6, 10)],
            "plusH20": base + [("H", 20000, 6, 10)]}


def scenarios():
    records = []
    baseline = {}
    files = set()
    for name, rows in variants().items():
        bids = [(s, t) for _, s, t, b in rows if b >= 10]
        profile = build_profile(bids, 2)
        expected = {"plusG": ((15000, 15750), (16750, 17250)), "plusF": ((16000, 17625),)}
        intervals = expected.get(name, ((16000, 17250),))
        require(profile.unattained_intervals() == intervals, name)
        for c in (14000, 15999, 16000, 16500, 16750, 17250, 17625, 20000):
            x = context(rows, 3, c, name)
            raw = encode(x)
            proof = issue(raw)
            got = verify(raw, proof)
            claim = decode(proof)["proof"]
            records.append(dict(catalogue=name, cap=c, **claim))
            if name == "ABCDE":
                baseline[c] = got
            if name.startswith("plusH"):
                for k in ("infimum", "attained", "rate", "minimum_on_grid"):
                    require(got[k] == baseline[c][k], ("dominated bid", k))
            if (name, c) in EXAMPLES:
                for suffix, data in [("trusted", raw), ("proof", proof)]:
                    path = HERE / "examples" / f"{name}_{c}_{suffix}.json"
                    files.add(path.name)
                    require(encode(decode(path.read_bytes())) == data, path.name)
    require(files == {p.name for p in (HERE / "examples").iterdir()}, "example inventory")
    require([g["minimum_on_grid"] for g in baseline.values()] ==
            ["0", "0", "1/100", "50001/100", "75001/100", "1250", "1250", "1250"],
            "discrete base costs")
    return records


def grid():
    """Compare two constructions on multisets. Verify each exchange separately."""
    points = tuple(product((0, Q(1, 3), Q(5, 4), 2), (0, Q(1, 2), Q(5, 3))))
    caps = (0, Q(1, 3), Q(1, 2), Q(5, 4), Q(3, 2), 2, Q(49, 24), Q(9, 4), Q(5, 2), 3)
    sig = hashlib.sha256()
    counts = Counter()
    for n in range(1, 5):
        names = tuple(f"R{j}" for j in range(n))
        for bids in combinations_with_replacement(points, n):
            labelled = [(names[j], s, t, 10) for j, (s, t) in enumerate(bids)]
            numeric_rows = [[str(s), str(t)] for s, t in bids]
            for i, (p, _) in enumerate(bids):
                profile = build_profile(bids, i)
                counts["profiles"] += 1
                for c in caps:
                    if c < p:
                        continue
                    data = context(labelled, i, c, "grid", "1/12")
                    trusted = encode(data)
                    a = profile.query(c)
                    b = Threshold(*single_cap(bids, i, c))
                    proof_a = _record(data, names, Q(1, 12), a)
                    proof_b = _record(data, names, Q(1, 12), b)
                    got = verify(trusted, proof_a)
                    other = verify(trusted, proof_b)
                    require(got == other and a[:3] == b[:3], ("grid", bids, i, c))
                    counts["different_witnesses"] += int(a.lower != b.lower)
                    counts["cases"] += 1
                    counts["records_verified"] += 2
                    counts["attained" if a.attained else "unattained"] += 1
                    counts[f"rivals_{len(a.lower)}"] += 1
                    require(a.attained or len(a.lower) == 2, "strict obstruction")
                    row = [numeric_rows, i, str(c), got["infimum"], got["attained"]]
                    sig.update(encode(row) + b"\n")
    require(counts["cases"] == 52080 and sig.hexdigest() == ORDERED_DIGEST, "projection digest")
    return dict(counts=counts, tick="1/12", ordered_case_sha256=sig.hexdigest())


def mutations():
    """Challenge the trust boundary, the numeric representation and the proof."""
    catalogues = variants()
    x = context(catalogues["ABCDE"], 3, 16500, "ABCDE")
    cert = decode(issue(encode(x)))
    refused = {}

    def reject(k, raw, reason, reference=x):
        try:
            verify(encode(reference), raw)
        except ValueError as exc:
            require(str(exc) == reason, (k, str(exc), reason))
            refused[k] = reason
        else:
            raise ArithmeticError("accepted " + k)

    # A legitimate change to the trusted catalogue can invalidate prior arithmetic.
    full = context(catalogues["ABCDE"], 3, 20000, "ABCDE")
    wrong = decode(issue(encode(full)))
    changed = context(catalogues["plusF"], 3, 20000, "plusF")
    wrong.update(input=changed, sha256=_digest(changed))
    reject("F_legitimate_new_context_old_maths", encode(wrong), "global-rate", changed)

    for k, path, value, reason in [
        ("cap", ["input", "cap"], "16501", "external-context"),
        ("order", ["input", "rows"], x["rows"][::-1], "external-context"),
        ("change_unneeded_rival", ["input", "rows", 4, "price"], "11999", "external-context"),
        ("drop_excluded", ["input", "rows"], x["rows"][:2] + x["rows"][3:], "external-context"),
        ("drop_rival", ["input", "rows"], x["rows"][:-1], "external-context"),
        ("capacity", ["input", "rows", 2, "capacity"], 10, "external-context"),
        ("catalogue", ["input", "catalogue"], "another", "external-context"),
        ("quantum", ["input", "tick"], "1", "external-context"),
        ("wrong_target", ["input", "target"], "E", "external-context"),
        ("scale", ["input", "rows", 0, "price"], "10", "external-context"),
        ("same_id", ["input", "rows", 4, "id"], "A", "duplicate-id"),
        ("empty_id", ["input", "target"], "", "id"),
        ("unsupported_currency", ["input", "currency"], "kEUR", "units"),
        ("fixed_list", ["input", "rule"], "fixed", "rule"),
        ("off_grid", ["input", "rows", 1, "price"], "1/3", "off-grid"),
        ("wrong_version", ["schema"], "price-certificate-2", "scheme"),
        ("off_catalogue", ["input", "target"], "C", "target-ineligible"),
        ("demand_bool", ["input", "demand"], True, "integer"),
        ("radius_float", ["proof", "infimum"], 500.0, "rational-type"),
        ("rate_bool", ["proof", "rate"], False, "rational-type"),
        ("irreducible_required", ["proof", "infimum"], "1000/2", "noncanonical-rational"),
        ("negative", ["proof", "rate"], "-1", "rational-type"),
        ("flag_int", ["proof", "attained"], 0, "boundary"),
        ("status", ["proof", "attained"], True, "global-rate"),
        ("rate", ["proof", "rate"], "0", "global-rate"),
        ("lattice", ["proof", "minimum_on_grid"], "500", "lattice"),
        ("empty", ["proof", "lower"], [], "absent-witness"),
        ("repeat", ["proof", "lower"], ["A", "A"], "witness-id"),
        ("self", ["proof", "lower"], ["D"], "witness-id"),
        ("inactive", ["proof", "lower"], ["C"], "witness-id"),
        ("order_witness", ["proof", "lower"], ["A", "B"], "order"),
        ("extra", ["proof", "other"], "x", "keys"),
        ("hash", ["sha256"], "0" * 64, "internal-digest"),
        ("single_slow", ["proof", "lower"], ["A"], "too-slow"),
        ("single_fast", ["proof", "lower"], ["B"], "lower-bound"),
        ("noncanonical_rate", ["proof", "rate"], "03000", "noncanonical-rational"),
        ("underclaim", ["proof", "infimum"], "499", "open-witness"),
        ("overclaim", ["proof", "infimum"], "501", "witness-ineligible"),
        ("extra_rival", ["proof", "lower"], ["B", "A", "E"], "witness-shape"),
        ("trailing_nul", ["input", "target"], "D\0", "id"),
        ("tick_zero", ["input", "tick"], "0", "domain"),
        ("capacity_fraction", ["input", "rows", 0, "capacity"], 10.0, "integer"),
        ("rows_missing", ["input", "rows"], [], "rows"),
    ]:
        z = copy.deepcopy(cert)
        item = z
        for t in path[:-1]:
            item = item[t]
        item[path[-1]] = value
        if path[0] == "input":
            z["sha256"] = _digest(z["input"])
        reject(k, encode(z), reason)
        if k == "change_unneeded_rival":
            # The old mathematics remains correct for this new catalogue. A
            # verifier using only the supplied hash would miss the substitution.
            verify(encode(z["input"]), encode(z))

    reject("duplicate_key", b'{"sha256":"also",' + encode(cert)[1:], "duplicate-key")
    reject("nested_duplicate", encode(cert).replace(b'"rate":', b'"rate":"0","rate":'),
           "duplicate-key")
    reject("nonfinite", encode(cert).replace(b'"rate":"3000"', b'"rate":NaN'), "constant")
    z = copy.deepcopy(cert)
    del z["proof"]["rate"]
    reject("missing_rate", encode(z), "keys")
    z = copy.deepcopy(cert)
    z["input"]["cap"] = "16501"
    reject("unrehashed", encode(z), "internal-digest")
    for title, rows, cap, rate, expected in [
            ("int8", [(4, 2), (1, 1), (3, 60)], 6, "1/58", "3/2"),
            ("int64", [(2, 3), (1, 1)], 3, str(2**62), "1/2")]:
        inp = context([("X" + str(i), u, v, 10) for i, (u, v) in enumerate(rows)], 0, cap, title)
        proof = issue(encode(inp))
        require(verify(encode(inp), proof)["infimum"] == expected, title)
        record = decode(proof)
        record["proof"] = dict(infimum="0", attained=True, lower=[], rate=rate, minimum_on_grid="0")
        reject("machine_" + title, encode(record), "global-rate", inp)
    require(verify(json.dumps(x).encode(), json.dumps(cert, indent=3).encode())
            == verify(encode(x), encode(cert)), "whitespace")
    return refused


def _subsets(bids, i, cap):
    """Enumerate admission lists and evaluate the fixed-list loss at every crossing."""
    p, d = bids[i]
    rivals = bids[:i] + bids[i + 1:]
    best = None
    for mask in product((False, True), repeat=len(rivals)):
        lines = [(p - s, d - t) for (s, t), keep in zip(rivals, mask) if keep] + [(0, 0)]
        out = [s for (s, _), keep in zip(rivals, mask) if not keep]
        rates = [Q(0)]
        for k, (b, a) in enumerate(lines):
            for y, x in lines[:k]:
                if a != x:
                    v = Q(y - b, a - x)
                    if v >= 0:
                        rates.append(v)
        fixed = min(max(b + a * v for b, a in lines) for v in rates) / 2
        cut = cap - min(out) if out else Q(-1)
        key = (max(fixed, cut), fixed <= cut)
        if best is None or key < best:
            best = key
    return best[0], not best[1]


def _check_exchange(bids, i, cap, result):
    names = tuple(f"R{j}" for j in range(len(bids)))
    labelled = [(names[j], s, t, 10) for j, (s, t) in enumerate(bids)]
    # The stress fixtures have denominators in {1, 2, 3, 4}.
    data = context(labelled, i, cap, "stress", "1/12")
    proof = _record(data, names, Q(1, 12), result)
    verify(encode(data), proof)


def stress():
    rng = Random(316217)
    counts = Counter()

    def sample(k):
        return Q(rng.randrange(k), rng.randrange(1, 5))

    for n, number in [(3, 100), (4, 100), (5, 100), (7, 40), (14, 30), (25, 20), (70, 10)]:
        for _ in range(number):
            bids = tuple((sample(31), sample(13)) for _ in range(n))
            i = rng.randrange(n)
            p, _ = bids[i]
            profile = build_profile(bids, i)
            caps = {p, p + 10, p + sample(41)}
            for lo, rise in zip(profile.starts, profile.rises):
                for x in (lo, rise.price + rise.height):
                    for z in (-1, 0, 1):
                        val = x + Q(z, 10**33)
                        if val >= p:
                            caps.add(val)
            counts["catalogues"] += 1
            scaled = tuple((s * 100 + 11, t * 24 + 5) for s, t in bids)
            scaled_profile = build_profile(scaled, i)
            for c in sorted(caps):
                rec = profile.query(c)
                r, ok, v, ids = rec
                _check_exchange(bids, i, c, rec)
                require(rec[:3] == single_cap(bids, i, c)[:3], "single-cap sweep")
                counts["joint_comparisons"] += 1
                if n <= 5:
                    require((r, ok) == _subsets(bids, i, c), "subset enumeration")
                    counts["subset_checks"] += 1
                require(ok or len(ids) == 2, "missing pair")
                counts["unattained"] += int(not ok)
                new = scaled_profile.query(c * 100 + 11)
                require((r * 100, ok, v * Q(100, 24)) == new[:3], "scaling")
                _check_exchange(scaled, i, c * 100 + 11, new)
                counts["rescalings"] += 1
    return counts


def sharpness():
    """Instances that attain the bound of two pieces per faster rival plus one."""
    report = []
    for f in (1, 2, 7, 31, 100, 257):
        points = [(10, 1), (2, 2)]
        for k in reversed(range(f)):
            u = Q(k + 1, f + 1)
            points.append((11 + u, (1 - u) / 2))
        profile = build_profile(points, 0)
        intervals = profile.unattained_intervals()
        require(profile.floor == 0 and len(intervals) == f, "sharpness count")
        previous = Q(10)
        names = tuple(f"R{j}" for j in range(len(points)))
        step = Q(1, f + 1)
        labelled = [(names[j], s, t, 10) for j, (s, t) in enumerate(points)]
        for k, (start, end) in enumerate(intervals, 1):
            u = Q(k, f + 1)
            height = 4 - (9 + u) / (3 + u)
            require(previous < start < end and end == 11 + u + height, "nonempty segments")
            previous = end
            for c, expected in [(start, False), ((start + end) / 2, False), (end, True)]:
                result = profile.query(c)
                require(result.attained == expected, "sharpness boundary")
                raw = context(labelled, 0, c, "sharpness", str(step))
                verify(encode(raw), _record(raw, names, step, result))
        report.append(dict(faster=f, pieces=2 * f + 1, probes=3 * f))
    return report


def main():
    if len(sys.argv) != 1:
        sys.exit("Usage: python -B price/check_profile.py")
    target = decode((HERE / "reference.json").read_bytes())
    # Compare canonical encodings, preserving JSON scalar types.
    measured = dict(scenarios=scenarios(), rejected=mutations(), grid=grid(),
                    stress=stress(), sharpness=sharpness())
    require(encode(measured) == encode(target), "price profile reference differs")
    print("Price profiles:", json.dumps(measured["grid"]["counts"], sort_keys=True))
    print("PASS price profiles, independent exchange checks and", len(measured["rejected"]),
          "rejected modifications")


if __name__ == "__main__":
    main()
