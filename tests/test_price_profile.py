# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Antonio Clim

"""The interface tests are deliberately much shorter than the full price experiment."""
from fractions import Fraction as Q
import hashlib
from pathlib import Path
import subprocess
import sys

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from pareto_certificates.price_profile import build_profile, issue, _record, Threshold
from pareto_certificates.price_verify import decode, encode, verify

BASE = [(10000, 5), (16000, 1), (14000, 4), (11000, 6)]
CASES = ROOT / "price" / "examples"


def _reject(call, *args):
    try:
        call(*args)
    except ValueError:
        return
    raise AssertionError("an invalid price input was accepted")


def test_profile_zero_at_an_unattained_endpoint():
    profile = build_profile(BASE, 2)
    assert profile.unattained_intervals() == ((16000, 17250),)
    assert profile.query(15999) == (0, True, 4000, ())
    opened = profile.query(16000)
    assert opened == (0, False, 4000, (1, 0))
    assert opened.minimum_on_grid(Q(1, 100)) == Q(1, 100)
    assert profile.query(16500).minimum_on_grid(Q(1, 100)) == Q(50001, 100)
    assert profile.query(17250) == (1250, True, 1500, (1, 0))


def test_profile_same_value_opposite_attainment():
    profile = build_profile(BASE + [(15000, 3)], 2)
    assert profile.unattained_intervals() == ((15000, 15750), (16750, 17250))
    before = profile.query(16500)
    after = profile.query(16750)
    assert before == (750, True, 2500, (4, 0))
    assert after == (750, False, 2500, (1, 0))
    assert before.minimum_on_grid(Q(1, 100)) == 750
    assert after.minimum_on_grid(Q(1, 100)) == Q(75001, 100)


def test_profile_equal_duration_singleton_and_zero_tariff():
    profile = build_profile([(10, 4), (5, 4)], 0)
    assert profile.unattained_intervals() == ()
    assert profile.query(10) == (Q(5, 2), True, 0, (1,))
    assert profile.query(10).minimum_on_grid(1) == 3
    assert build_profile([(0, 0)], 0).query(0) == (0, True, 0, ())
    # The target loses on time, but the equal-price tie at rate zero qualifies.
    assert build_profile([(1, 2), (1, 1)], 0).query(1) == (0, True, 0, ())


def test_profile_arithmetic_and_input_contract():
    for rows in ([], [1, 2], [{3, 5}], [(1,)], [(1, 2, 3)], [(-1, 0)],
                 [(0, -1)], [(1.0, 1)], [(True, 1)], [(2, False)],
                 [(np.int8(1), 2)], [(0, np.float64(1.0))], [(Q(-1, 3), 0)]):
        _reject(build_profile, rows, 0)
    for index in (-1, 4, True, Q(1), 1.0):
        _reject(build_profile, BASE, index)
    profile = build_profile(BASE, 2)
    for cap in (13999, 15000.0, True, "17000", np.int64(17000)):
        _reject(profile.query, cap)
    for step in (0, -1, 0.01, False):
        _reject(profile.query(16500).minimum_on_grid, step)
    _reject(issue, '{"not":"bytes"}')
    _reject(verify, b"{}", b"{}")


def test_profile_fixed_width_components_never_drive_exact_arithmetic():
    core = ((4, 2), (1, 1), (3, 60))
    assert build_profile(core, 0).query(6) == (Q(3, 2), True, 0, (1,))
    wrapped = tuple(tuple(Q(np.int8(a)) for a in b) for b in core)
    # Fraction implementations may instead widen native inputs automatically.
    if type(wrapped[0][0].numerator) is int:
        assert build_profile(wrapped, 0).query(6).infimum == Q(3, 2)
    else:
        _reject(build_profile, wrapped, 0)
        _reject(build_profile, [(1, 1), (2, wrapped[0][1])], 0)
    rate = Q(np.int64(2**62))
    if type(rate.numerator) is not int:
        _reject(_record, {}, ("X", "Y"), Q(1), Threshold(Q(0), True, rate, ()))
        _reject(build_profile(core, 0).query, rate)
    # A huge exact base price cannot blur the change at the right endpoint.
    offset, epsilon = 10**120, Q(1, 10**120)
    profile = build_profile([(s + offset, t) for s, t in BASE], 2)
    assert profile.query(offset + 17250 - epsilon)[:2] == (1250 - epsilon, False)
    assert profile.query(offset + 17250)[:2] == (1250, True)


def test_profile_different_rivals_can_be_valid():
    original = decode((CASES / "plusG_16750_trusted.json").read_bytes())
    original["rows"].append(dict(id="B2", days="1", price="16000", capacity=11))
    raw = encode(original)
    proof = issue(raw)
    record = decode(proof)
    assert record["proof"]["lower"] == ["B", "A"]
    record["proof"]["lower"] = ["B2", "A"]
    assert verify(raw, proof) == verify(raw, encode(record))
    record["proof"]["lower"] = ["B2", "B"]
    _reject(verify, raw, encode(record))


def test_profile_context_is_independently_pinned():
    raw = (CASES / "ABCDE_16500_trusted.json").read_bytes()
    record = decode(issue(raw))
    record["input"]["rows"][4]["price"] = "11999"
    changed = encode(record["input"])
    record["sha256"] = hashlib.sha256(changed).hexdigest()
    assert verify(changed, encode(record))["infimum"] == "500"
    _reject(verify, raw, encode(record))
    bad = b'{"demand":10,' + encode(decode(raw))[1:]
    _reject(issue, bad)
    _reject(verify, bad, issue(raw))


def test_profile_cli_uses_standard_library_only():
    code = ROOT / "src" / "pareto_certificates"
    args = [sys.executable, "-B", "-S"]
    case = CASES / "plusG_16750_trusted.json"
    proof = CASES / "plusG_16750_proof.json"
    produced = subprocess.check_output(args + [code / "price_profile.py", case])
    assert produced == encode(decode(proof.read_bytes()))
    report = subprocess.check_output(args + [code / "price_verify.py", case, proof])
    assert decode(report)["minimum_on_grid"] == "75001/100"
    failure = subprocess.run(args + [code / "price_verify.py",
                             CASES / "plusG_16500_trusted.json", proof],
                             stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    assert failure.returncode != 0 and b"external-context" in failure.stderr
