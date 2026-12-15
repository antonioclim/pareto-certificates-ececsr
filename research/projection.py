# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Antonio Clim

"""Fourier-Motzkin projection for an inclusive price cap reapplied after adjustments.

This independent enumeration uses only the standard library.
fm(bids, selected, cap) -> (Fraction threshold, bool attained)
Prices, times and cap are non-negative int or Fraction. Each bid is (price, days).
Exclude bids failing non-price eligibility before invoking. Retain all other bids,
including bids initially above the cap. The selected bid must initially qualify.
A tie at a finite nonnegative daily rate qualifies. All adjusted prices must be
nonnegative. Intervals for adjusted prices have continuous, real-valued domains.

This is an exponential reference computation, intended only for small finite instances.
"""
from collections import Counter
from fractions import Fraction as Q
from itertools import combinations_with_replacement, product
from math import lcm, gcd
import hashlib
import json


def require(ok, message):
    if not ok:
        raise ArithmeticError(message)


def project(rows):
    """Eliminate the leading variable over the reals.

    Row (a1, ..., am, b, strict) means a.x < b when strict, else a.x <= b.
    Pair each lower and upper bound with positive integer multipliers.
    Equality is feasible only when both of the paired bounds are closed.
    """
    up, low, out = [], [], set()
    for r in rows:
        if r[0] == 0:
            out.add(r[1:])
        elif r[0] > 0:
            up.append(r)
        else:
            low.append(r)
    for u in up:
        for l in low:
            a, b = -l[0], u[0]
            vals = tuple(a*x+b*y for x,y in zip(u[1:-1],l[1:-1]))
            out.add(vals + (u[-1] or l[-1],))
    return out


def bounds(rows, fixed):
    """Given the trailing variables, return the exact interval on the first."""
    lo, hi, open_lo, open_hi = None, None, False, False
    for r in rows:
        room = r[-2] - sum(a*x for a,x in zip(r[1:-2], fixed))
        c, strict = r[0], r[-1]
        if not c:
            require(room > 0 or room == 0 and not strict, ('infeasible constant',r))
        elif c < 0:
            q = Q(room, c)
            if lo is None or q > lo:
                lo, open_lo = q, strict
            elif q == lo:
                open_lo |= strict
        else:
            q = Q(room, c)
            if hi is None or q < hi:
                hi, open_hi = q, strict
            elif q == hi:
                open_hi |= strict
    if lo is not None and hi is not None:
        require(lo < hi or (lo == hi and not open_lo and not open_hi),
                ('empty interval',lo,hi,open_lo,open_hi))
    return lo, open_lo, hi, open_hi


def choose(rows, fixed):
    lo, is_open, hi, _ = bounds(rows, fixed)
    require(lo is not None, 'expected nonnegative variable')
    if not is_open:
        return lo
    return lo + 1 if hi is None else (lo+hi)/2


def native(x):
    return type(x) is int or (type(x) is Q and type(x.numerator) is int
                             and type(x.denominator) is int and x.denominator>0
                             and gcd(x.numerator,x.denominator)==1)


def model(bids, selected, cap):
    if (type(bids) not in (tuple,list)
            or any(type(row) not in (tuple,list) or len(row)!=2 for row in bids)):
        raise ValueError('ordered rows required')
    bids = tuple((p,d) for p,d in bids)
    if type(selected) is not int or not 0 <= selected < len(bids):
        raise ValueError('invalid selected position')
    values = (cap,) + tuple(x for pair in bids for x in pair)
    if any(not native(x) or x < 0 for x in values):
        raise ValueError('only nonnegative int and Fraction are accepted')
    if bids[selected][0] > cap:
        raise ValueError('selected bid must initially qualify')
    scale = lcm(*(x.denominator for x in values))
    # Multiply all prices, times, cap and e by a common denominator.
    # The rate v then remains in the original price/time units.
    c = int(cap*scale)
    p,d = (int(x*scale) for x in bids[selected])
    # Three variables: adjusted selected price z, rate v, radius e.
    core = {
        (-1, 0, 0, 0, False), (1, 0, 0, c, False),
        (1, 0,-1, p, False), (-1, 0,-1,-p, False),
        (0,-1, 0, 0, False), (0, 0,-1, 0, False)
    }
    # For rival j use (adjusted price y_j, z, v, e). No other row uses y_j.
    rivals = {}
    for j,(s,h) in enumerate(bids):
        if j == selected:
            continue
        s, h = int(s*scale), int(h*scale)
        base = {(-1,0,0, 0, 0,False), (1,0,0,-1,s,False), (-1,0,0,-1,-s,False)}
        outside = base | {(-1,0,0,0,-c,True)}
        inside = base | {(1,0,0,0,c,False), (-1,1,d-h,0,0,False)}
        rivals[j] = tuple((project(part),part) for part in (outside,inside))
    return scale, core, rivals


def branches(model_data):
    scale, core, rivals = model_data
    # Deliberately enumerate all masks, without exploiting price order.
    # Each branch is nonempty for sufficiently large e: choose v = 0,
    # zero for all retained prices and a price above the cap for the rest.
    for mask in product((False,True),repeat=len(rivals)):
        z_rows = core.copy()
        for j,active in zip(rivals,mask):
            z_rows.update(rivals[j][active][0])
        v_rows = project(z_rows)
        e_rows = project(v_rows)
        require(all(r[0] <= 0 for r in e_rows), 'unexpected upper bound on e')
        val,strict,_,_ = bounds(e_rows,())
        require(val is not None and val >= 0,'missing lower bound')
        yield val/scale, strict, mask, z_rows, v_rows


def fm(bids, selected, cap):
    threshold, is_open = min((q,s) for q,s,*_ in branches(model(bids, selected, cap)))
    return threshold, not is_open


def reconstruct(bids, selected, cap, step=Q(1,10000)):
    """Find a witness on a best branch at the threshold or just above it."""
    if not native(step) or step<=0:
        raise ValueError('positive exact step required for open boundaries')
    data = model(bids,selected,cap)
    # False sorts before True, hence a closed branch wins any boundary tie.
    best = min(branches(data),key=lambda branch:branch[:3])
    threshold, is_open, mask, z_rows, v_rows = best
    vscale,_,rivals = data
    sample = threshold + step if is_open else threshold
    e = sample*vscale
    v = choose(v_rows,[e])
    z = choose(z_rows,[v,e])
    prices = {selected:z/vscale}
    for j,inside in zip(rivals,mask):
        prices[j] = choose(rivals[j][inside][1],[z,v,e])/vscale
    valid = tuple(j for j in range(len(bids)) if prices[j] <= cap)
    require(selected in valid and v >= 0, 'selected bid or rate invalid')
    require(tuple(j in valid for j in rivals)==mask, 'wrong active set')
    for j,(p,d) in enumerate(bids):
        require(prices[j] >= 0 and abs(prices[j]-p) <= sample, 'wrong price')
        if j in valid:
            require(prices[selected]+v*bids[selected][1] <= prices[j]+v*d,
                    ('selected bid loses',bids,selected,cap,j))
    return threshold, not is_open, sample, v, tuple(prices[j] for j in range(len(bids))), valid


def examples():
    # EUR and days. C lacks capacity and is never admitted in these models.
    base = ((10000,5),(16000,1),(14000,4),(11000,6))
    with_f = base + ((9000,5),)
    with_g = base + ((15000,3),)
    with_twins = base + ((16000,1),(16000,2))
    cases = [
        ('ABDE-14',base,2,14000,0,True),
        ('ABDE-16',base,2,16000,0,False),
        ('ABDE-16.5',base,2,16500,500,False),
        ('ABDE-before-switch',base,2,17250-Q(1,10**18),1250-Q(1,10**18),False),
        ('ABDE-17.25',base,2,17250,1250,True),
        ('ABDE-30',base,2,30000,1250,True),
        ('ABDEF-16',with_f,2,16000,0,False),
        ('ABDEF-17.25',with_f,2,17250,1250,False),
        ('ABDEF-17.625',with_f,2,17625,1625,True),
        ('ABDEG-16.5',with_g,2,16500,750,True),
        ('ABDEG-16.75',with_g,2,16750,750,False),
        ('ABDEG-17.25',with_g,2,17250,1250,True),
        ('repeated-16',with_twins,2,16000,0,False),
        ('repeated-16.5',with_twins,2,16500,500,False),
        ('repeated-17.25',with_twins,2,17250,1250,True),
        ('one',((0,5),),0,0,0,True),
        ('zero-rate-tie',((0,9),(0,1),(0,1)),0,0,0,True),
        ('half-cent',((Q(101,100),2),(1,2)),0,5,Q(1,200),True),
        ('huge-time-price-ratio',((2,0),(0,Q(1,10**35))),0,2,0,True),
        ('large-offset',((10**25+1,1),(10**25,1)),0,10**25+1,Q(1,2),True)
    ]
    report = []
    for name,bids,i,cap,target,attained in cases:
        out = reconstruct(bids,i,cap)
        require(out[:2]==(target,attained),('failed example',name,out))
        require(out[:2]==fm(bids,i,cap),('API differs',name))
        inf,closed,e,v,x,positions=out
        statuses = list(branches(model(bids,i,cap)))
        nclosed = sum(q==inf and not s for q,s,*_ in statuses)
        nopen = sum(q==inf and s for q,s,*_ in statuses)
        require(closed == bool(nclosed) and nclosed+nopen>0,('closure mismatch',name))
        report.append({
            'id':name,'bids':[list(map(str,b)) for b in bids],
            'selected_index':i,'cap':str(cap),'infimum':str(inf),'attained':closed,
            'branches':len(statuses),'closed_branches_at_best_infimum':nclosed,
            'open_branches_at_best_infimum':nopen,
            'feasible_witness':{'radius':str(e),'adjusted_prices':list(map(str,x)),
                                'daily_rate':str(v),'eligible_indices':positions}
        })
    # Mutant: a closed outside region y >= cap would wrongly exclude ties at cap.
    data=model(base,2,16000)
    c,core,rivals=data
    changed={}
    for j,(out,inside) in rivals.items():
        relaxed={r[:-1]+(False,) for r in out[1]}
        changed[j]=((project(relaxed),relaxed),inside)
    r,s=min((r,s) for r,s,*_ in branches((c,core,changed)))
    require((r,not s)==(0,True), 'mutant must be exposed')
    return report


def grid():
    prices=(0,Q(1,3),Q(5,4),2)
    days=(0,Q(1,2),Q(5,3))
    caps=(0,Q(1,3),Q(1,2),Q(5,4),Q(3,2),2,Q(49,24),Q(9,4),Q(5,2),3)
    points=tuple(product(prices,days))
    counts=Counter()
    hist={str(c):Counter() for c in caps}
    h=hashlib.sha256()
    for n in range(1,5):
        for bids in combinations_with_replacement(points,n):
            counts['catalogues']+=1
            for i,(p,d) in enumerate(bids):
                counts['selected_positions']+=1
                last=None
                for c in caps:
                    if c<p:
                        continue
                    q,closed,e,v,x,active=reconstruct(bids,i,c)
                    counts['cases']+=1
                    counts['masks']+=1<<(n-1)
                    counts['witnesses_checked']+=1
                    counts['cases_with_duplicates']+=int(len(set(bids))<n)
                    counts['cases_with_initially_excluded_bids']+=int(any(s>c for s,_ in bids))
                    # Setting the selected price to zero and taking v=0 suffices.
                    require(0<=q<=p,('outside trivial bound',bids,i,c))
                    if last is not None:
                        a,z,at=last
                        require(0<=q-z<=c-a,('monotonicity/Lipschitz failure',bids,i,a,c,z,q))
                        counts['adjacent_caps_checked']+=1
                        if q==z and at!=closed:
                            counts['same_infimum_changed_attainment']+=1
                        # Witness transformations between two cap levels.
                        # If q=z, an attained upper threshold gives attainment below.
                        if q==z and closed:
                            require(at,('attainment below',bids,i,a,c,z,q))
                        # If q-z=c-a, an attained lower threshold gives attainment above.
                        if q-z==c-a and at:
                            require(closed,('attainment above',bids,i,a,c,z,q))
                    last=(c,q,closed)
                    tag=('zero' if q==0 else 'positive')+('_attained' if closed else '_unattained')
                    counts[tag]+=1
                    hist[str(c)][tag]+=1
                    row=[[[str(s),str(t)] for s,t in bids],i,str(c),str(q),closed]
                    h.update((json.dumps(row,separators=(',',':'))+'\n').encode('ascii'))
    require(counts['catalogues']==1819 and counts['selected_positions']==6720,'grid size')
    require(h.hexdigest()=='192ec213f97e65722ecf4ed20d9676c8263516e65416813682259d93d381206d',
            'changed grid values or attainment indicators')
    return {'price':list(map(str,prices)),'days':list(map(str,days)),
            'cap':list(map(str,caps)),'size':[1,2,3,4],'counts':counts,
            'by_cap':hist,'ordered_case_sha256':h.hexdigest()}


def invalid():
    cases=[
        ((),0,1), (((1,1),),-1,2), (((1,1),),False,1),
        (((1,1),),0,0), (((1,1),),0,-1), (((1.0,1),),0,2),
        (((0,False),),0,1), (((-1,1),),0,2), (((1,-2),),0,2)
    ]
    for args in cases:
        try:
            fm(*args)
        except ValueError:
            continue
        raise ArithmeticError(('invalid input accepted',args))
    return len(cases)


if __name__ == '__main__':
    out={'examples':examples(),'invalid_inputs_rejected':invalid(),'grid':grid(),
         'mutant_inclusive_exclusion':
         'Replacing y > cap with y >= cap falsely turns the unattained zero at ABDE-16 into a minimum.'}
    print(json.dumps(out,indent=2,sort_keys=True))
