# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Antonio Clim

"""Finite two-criterion illustration of the endpoint argument in Section 4.

This independent, integer-only comparison makes no call to the package.
For each possible target in {0,1,2,3}^2, consider every subset of rivals.
Every bound on t has denominator at most 6 (absolute difference of
coordinate differences). Multiplication by lcm(1,...,6) gives integer
bounds, including in the singleton case. No approximation grid is used.
"""
from collections import Counter
import itertools
import json
from math import lcm

def check():
    unit=lcm(*range(1,7))
    points=list(itertools.product(range(4),repeat=2))
    counts=Counter()
    for x,y in points:
        # State fields are lower bound, upper bound and dominance flag.
        states=[(0,unit,False)]
        for u,v in points:
            if (u,v)==(x,y):
                continue
            dominates=u<=x and v<=y
            a,b=u-x,v-y
            # The rival imposes b + (a-b)t >= 0.
            left,right=0,unit
            if a>b:
                left=(-unit*b)//(a-b)
            elif a<b:
                right=(-unit*b)//(a-b)
            elif b<0:
                left=unit+1
            added=[(max(lo,left),min(hi,right),flag or dominates) for lo,hi,flag in states]
            states.extend(added)
        for lo,hi,dom in states:
            if lo>hi:
                counts["empty_dominated" if dom else "empty_efficient"]+=1
                continue
            interior=lo<unit and hi>0
            if interior==dom:
                raise ArithmeticError((x,y,lo,hi,dom))
            counts["interior_efficient" if interior else
                   "zero_only_dominated" if hi==0 else "one_only_dominated"]+=1
    if sum(counts.values())!=16*2**15:
        raise ArithmeticError("incomplete lattice")
    return dict(sets=2**16-1,candidate_positions=sum(counts.values()),**counts)

if __name__=="__main__":
    print("Endpoint audit:",json.dumps(check(),sort_keys=True))
