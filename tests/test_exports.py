# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Antonio Clim

"""Probe the stored evidence, including changes outside the original five logs."""
import sys
from pathlib import Path
import numpy as np
ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT/"scripts"),str(ROOT/"src")]
import check_exports as reader
from pareto_certificates import check_linear_certificate, check_chebyshev_certificate

def test_changed_dual_with_same_objective():
    a=reader.read(ROOT/"evidence/verified.json")
    r=reader.read(ROOT/"results/assignment_supported.json")
    assert reader.dual_check(a,r)==6300
    dual=a["assignment"][0]["certificate"]["dual"]
    dual["rows"][0]=str(reader.Q(dual["rows"][0])+1)
    dual["rows"][1]=str(reader.Q(dual["rows"][1])-1)
    with np.testing.assert_raises(ValueError):
        reader.dual_check(a,r)

def test_false_procurement_gap():
    r=reader.read(ROOT/"results/procurement.json")
    reader.procurement(r)
    r["D_on_K0"]["gap"]="-1"
    with np.testing.assert_raises(ValueError):
        reader.procurement(r)

def test_promotion_of_an_unverified_proposal():
    data=reader.read(ROOT/"results/diagnostics.json")
    reader.diagnostics(data)
    data["rounding_cases"][0]["numerical_search"]["certified"]=True
    with np.testing.assert_raises(ValueError):
        reader.diagnostics(data)

def test_overcount_of_small_instance_calls():
    f=reader.read(ROOT/"results/fronts.json")
    n=reader.read(ROOT/"results/negative_control.json")
    reader.fronts(f,n)
    f["summary"]["overlapping_calls"]=0
    with np.testing.assert_raises(ValueError):
        reader.fronts(f,n)

def test_masked_data_cannot_supply_a_certificate():
    y=np.ma.array([[0,0],[1,1]],mask=[[0,0],[1,0]])
    assert check_linear_certificate(y,None,0,[.5,.5]).verdict=="invalidInput"
    assert check_chebyshev_certificate(y,0,[-1,-1],[1,1],.5).verdict=="invalidInput"

def test_wrong_binary_pair_cannot_support_claimed_ratio():
    data=reader.read(ROOT/"results/diagnostics.json")
    row=next(x for x in data["singleton_family"]["cases"] if x["t_exact"]=="1/5")
    assert row["last_t"]=="1/5" and row["raw_pair"]==[0.2,0.8]
    row["raw_pair"][0]=float(np.nextafter(.2,1.))
    with np.testing.assert_raises(ValueError):
        reader.diagnostics(data)

def test_benchmark_is_not_a_split_contract():
    r=reader.read(ROOT/"results/procurement.json")
    r["D_purchasing_rules"]["geometric_benchmark"]["admissible_award"]=True
    with np.testing.assert_raises(ValueError):
        reader.procurement(r)

def test_midpoint_cannot_be_an_endpoint_in_these_frontiers():
    f=reader.read(ROOT/"results/fronts.json")
    n=reader.read(ROOT/"results/negative_control.json")
    next(r for r in f["instances"][0]["rows"] if r["supported"])["explicit"]["lam_exact"]=["0","1"]
    with np.testing.assert_raises(ValueError):
        reader.fronts(f,n)
