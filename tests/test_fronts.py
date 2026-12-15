# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Antonio Clim

"""Regression tests for the complete small frontiers."""
from fractions import Fraction as Q
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "src"), str(ROOT / "experiments")]

from exp_fronts import bounds, evaluate, margins


def test_all_fronts():
    data = evaluate()
    json.dumps(data, allow_nan=False)
    assert data["summary"] == dict(nondominated=22, supported=11, refusals=11,
                                   primary_refusals=6, extra_refusals=5, exact_calls=44,
                                   overlapping_calls=12, base_strict=22, augmented_strict=22,
                                   weak_proposals=5, strong_proposals=6)
    expected = [(3, 7375, 7, 4, 3, 14), (4, 7793, 10, 5, 5, 21), (5, 5772, 5, 2, 3, 9)]
    for inst, counts in zip(data["instances"], expected, strict=True):
        assert inst["feasible"] == 8192
        assert tuple(inst[k] for k in ("seed", "distinct_images", "nondominated", "supported",
                                       "refusals", "exact_calls")) == counts
        rows = inst["rows"]
        assert [r["point"] for r in rows if r["in_primary_linear_sample"]] == sorted(
            r["point"] for r in rows if not r["supported"])[:2]
        for r in rows:
            assert r["search"]["proposed"] == r["explicit"]["certified"]
            assert r["search"]["certified"] is False
            assert r["direct_dominators"] == 0
            assert len(r["search"]["trace"]) == r["search"]["separation_calls"]
    first = next(r for r in data["instances"][0]["rows"] if r["point"] == [-494, -416])
    assert first["chebyshev"] == dict(weights=["71/98", "27/98"], base_gap="351/98",
                                      Delta0=910, rho="27/13720", augmented_gap="9801/2744")
    # Full-image bounds may be tighter than the pair found by separation.
    assert first["explicit"]["bounds_exact"] == ["59/80", "13/31"]
    trace = first["search"]["trace"]
    assert bounds([s["image"] for s in trace], first["point"]) == (Q(59, 80), Q(21, 34))


def test_equal_coordinate_sums_need_no_augmentation_bound():
    pts = [(0, 2), (1, 1), (2, 0)]
    result = margins(pts, pts[1], (-1, -1))
    assert result["Delta0"] == 0 and result["rho"] == "1"
    assert result["base_gap"] == result["augmented_gap"] == "1/2"


def test_reject_dominated_margin():
    try:
        margins([(0, 1), (1, 1)], (1, 1), (-1, -1))
    except ValueError as exc:
        assert "non-strict comparison" in str(exc)
    else:
        raise AssertionError("dominated image acquired a strict certificate")
