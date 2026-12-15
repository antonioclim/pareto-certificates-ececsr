# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Antonio Clim

"""Read assignment duals and the three supplementary records.

NumPy regenerates the data. All checks use independent arithmetic without a
solver or package import. Canonical content checks cover every field outside
timing magnitudes. Mathematical checks below address the named claims only.
"""
from pathlib import Path
import argparse
from fractions import Fraction as Q
import hashlib
import json
from collections import Counter
import math
import numpy as np
import sys
sys.dont_write_bytecode = True
from record_io import read, read_logs, check_evidence, compare_proofs

ROOT = Path(__file__).resolve().parents[1]

def require(ok, reason):
    if not ok:
        raise ValueError(reason)

def dual_check(report, experiments):
    """Check all nine primal/dual pairs by comparisons only."""
    items = report["assignment"]
    require(len(items) == len(experiments) == 9, "missing assignment")
    count = 0
    for pos,(saved,case) in enumerate(zip(items,experiments)):
        n, seed = [10,20,40][pos//3], 101+pos%3
        rng = np.random.default_rng(seed)
        a,b = [rng.uniform(1,50,(n,n)).tolist() for _ in range(2)]
        require(case["proposed"] is True and case["certified"] is False
                and case["claim"] is None and case["conditional_claim"] == "pareto_efficient"
                and case["reason"] == "candidate_by_separation"
                and case["scope"] == "conditional_on_global_oracle",
                "assignment search status")
        proof = saved["certificate"]
        require(proof["scope"] == "regenerated_feasible_domain"
                and proof["method"] == "exact_assignment_duality"
                and saved["n"] == n and saved["generator_seed"] == seed,
                "assignment proof status or instance")
        x = proof["x0"]
        require(x == case["x0"] and all(type(j) is int for j in x)
                and sorted(x) == list(range(n)), "assignment permutation")
        domain = dict(model="assignment",size=n,generator_seed=seed,
                      V="zero-based column permutation x, minimise the two sums of C[i,x[i]]")
        raw = json.dumps(dict(domain=domain,data=[a,b]),sort_keys=True,separators=(",",":"))
        domain["sha256"] = hashlib.sha256(raw.encode("ascii")).hexdigest()
        require(domain == case["domain"] == proof["domain"], "domain mismatch")
        t,u = map(Q,case["lam"])
        require(t>0 and u>0 and proof["certified"] is True and proof["verified_global"] is True
                and proof["claim"]=="pareto_efficient" and proof["multipliers"]=="zero",
                "claims or weights")
        w,z = map(Q, proof["exact_weights"])
        require((w,z)==(t/(t+u),u/(t+u)), "weights mismatch")
        dual=proof["dual"]
        rows,cols=([Q(y) for y in dual[k]] for k in ("rows","columns"))
        require(len(rows)==len(cols)==n and dual["checked_inequalities"]==n*n, "dual shape")
        va,vb = [sum(Q(C[i][j]) for i,j in enumerate(x)) for C in (a,b)]
        require(list(map(Q,proof["exact_objectives"])) == [va,vb], "objective values")
        require(w*va+z*vb == Q(proof["exact_minimum"]) == Q(dual["value"]) ==
                sum(rows)+sum(cols), "primal/dual gap")
        for i in range(n):
            for j in range(n):
                slack=w*Q(a[i][j])+z*Q(b[i][j])-rows[i]-cols[j]
                require(slack>=0 and (x[i]!=j or slack==0), "dual inequality")
                count+=1
    return count

def procurement(r):
    bids=dict(A=(10,5,10), B=(16,1,11), C=(8,4,8), D=(14,4,11), E=(11,6,11))
    require(r["V"]=={k:dict(price=x,days=y,lots=c,g=10-c) for k,(x,y,c) in bids.items()},"catalogue")
    eligible={k:(x,y) for k,(x,y,c) in bids.items() if c>=10}
    require(r["K0"] == list(eligible), "capacity filter")
    def front(D):
        return [k for k,(x,y) in D.items() if not any((a<=x and b<=y and (a<x or b<y)) for a,b in D.values())]
    c=r["coding_and_capacity"]
    coded={k:[int(4*x>=51),int(y>=4)] for k,(x,y) in eligible.items()}
    require(c["coded_bids"]==coded and c["original_front"]==front(eligible) and
            c["coded_front"]==front(coded) and c["mean_thresholds"]==["12750","4"] and
            c["C_capacity_10_original_scales"]["front"]==front({k:v[:2] for k,v in bids.items()}),
            "classification or eligibility")
    for mult in ("0","3/4","7/8","1"):
        e=r["A_domain_comparison"]["V_mu_"+mult]
        scores={k:Q(x+y,2)+Q(mult)*(10-n) for k,(x,y,n) in bids.items()}
        require(e["scores"]=={k:str(v) for k,v in scores.items()} and
                Q(e["gap"])==min(v-scores['A'] for k,v in scores.items() if k!='A'),"A gap")
    z=r["D_purchasing_rules"]["geometric_benchmark"]
    a,b=map(Q,(z["A_share"],z["B_share"]))
    require(z["admissible_award"] is False and a+b==1 and a*5+b==z["days"]==4
            and a*10000+b*16000==z["price_EUR"]==11500,"segment at four days")
    new=r["strictly_increasing_scale"]
    require(new["days_to_score"]=={"1":1,"4":2,"5":5,"6":6} and
            new["price_in_thousands_plus_1.5_times_score"]==dict(A="35/2",B="35/2",D="17",E="20")
            and new["efficient_bids"]==front(eligible) and new["unique_minimum"]=="D","delay scores")
    b=r["B_on_K0"]
    require(Q(b["verified_on_K0"]["gap_days"])==min(y-1 for k,(x,y) in eligible.items() if k!='B')
            and b["certified"] is False and b["search_claim"] is None,"B gap or claim")
    cert = r["D_on_K0"]
    require(cert["r"] == [9,0] and cert["w"] == ["4/9","5/9"]
            and cert["delta"] == "5/9" and cert["Delta0"] == 3 and cert["rho"] == "5/54",
            "D reference, weights or augmentation")
    scores={k:max(4*(x-9),5*y)*Q(1,9)+Q(5,54)*(x-9+y) for k,(x,y) in eligible.items()}
    require(min(v-scores["D"] for k,v in scores.items() if k!="D")==Q(r["D_on_K0"]["gap"])==Q(5,18),"D gap")
    require({k:str(v) for k,v in scores.items()} == cert["scores"], "D scalar scores")
    rule=r["D_purchasing_rules"]
    q=Q(16000-10000,5-1)
    excess=14000+4*q-min(x*1000+y*q for x,y in eligible.values())
    require(Q(rule["minimising_v_EUR_per_day"])==q and excess==Q(rule["minimum_D_excess_EUR"])==2500,"D excess")
    thresholds=sorted([0]+[x*1000 for x,y in eligible.values()])
    expected=[]
    for lo,hi in zip(thresholds,thresholds[1:]+[None]):
        within={k:y for k,(x,y) in eligible.items() if x*1000<=lo}
        winners=[k for k,y in within.items() if y==min(within.values())]
        expected.append(dict(from_EUR_inclusive=lo,to_EUR_exclusive=hi,fastest=winners))
    require(rule["hard_budget_minimise_days"]==expected,"budget cutoffs")

def diagnostics(r):
    tri=r["three_objectives"]
    search=tri["search"]
    require(tri["image"] == [[0,0,0],[-1,0,0],[0,-1,0],[0,0,-1]]
            and tri["candidate"] == 0 and tri["analytical_master_margin"] == "-1/3"
            and search["certified"] is False and search["proposed"] is False
            and search["claim"] is None and search["conditional_claim"] is None
            and search["scope"] == "inconclusive"
            and search["reason"] == "unconfirmed_negative_master_margin",
            "three-objective diagnostic status")
    s=r["singleton_family"]
    pool={(m,n) for m in range(1,21) for n in range(1,21) if math.gcd(m,n)==1}
    reasons=Counter()
    matches=Counter()
    for row in s["cases"]:
        m,n=row["m"],row["n"]
        require((m,n) in pool and Q(row["t_exact"])==Q(m,m+n),"incorrect singleton")
        pool.remove((m,n))
        raw=row["raw_pair"]
        require(len(raw)==2 and all(type(v) is float and math.isfinite(v) and v>=0 for v in raw),
                "invalid proposed pair")
        a,b=map(Q,raw)
        require(a+b>0 and abs(a+b-1)<=Q(1,10**10) and a/(a+b)==Q(row["last_t"]),
                "weight normalisation")
        if a*n==b*m:
            q=m+n
            matches["dyadic" if q & (q-1)==0 else "non_dyadic"]+=1
        reason="candidate_by_separation" if Q(row["last_t"])==Q(m,m+n) else "repeated_violated_cut"
        require(reason==row["reason"],"incorrect singleton outcome")
        reasons[reason]+=1
    require(not pool and s["numerical_counts"]==reasons and s["distinct_supports"]==s["exact_confirmations"]==255,"coverage")
    require(matches=={"dyadic":19,"non_dyadic":14},"singleton matches in reference environment")
    third=s["one_third"]["trace"]
    a,b=map(Q,third[2]["weights"])
    require(len(third)==3 and min(2*a-b,b-2*a)==Q(third[2]["residual_exact"])==-Q(1,2**53)
            and a+b==1+Q(1,2**54), "third call before normalisation")
    require(len(r["rounding_cases"])==2,"rounding sample")
    for test,delta,endpoint in zip(r["rounding_cases"],[Q(-1,2**50),Q(-1,2)],[1,0]):
        a,b=test["image"][:2]
        search=test["numerical_search"]
        result=test["complete_image_support"]
        require(search["certified"] is False and search["claim"] is None and search["proposed"] is True,
                "numerical promotion")
        require((sum(map(Q,b))-sum(map(Q,a)))/2==delta==Q(test["equal_weight_gap"]) and
                test["equal_weight_verdict"]=="notCertifiedByThisCertificate" and
                result["interval_exact"]==[str(endpoint)]*2 and result["claim"]=="weak_pareto",
                "incorrect comparison or scope")

def small_catalogue(run):
    """Enumerate the feasible 14-bit decisions with exact integer values and masses."""
    seed = run["seed"]
    rng = np.random.default_rng(seed)
    v1, v2 = [rng.integers(10,100,14).tolist() for _ in range(2)]
    mass = rng.integers(5,50,14).tolist()
    limit = sum(mass)//2
    # A prefix with excess mass cannot yield a feasible decision, since all masses are positive.
    partial = [(0,0,0,())]
    for a,b,w in zip(v1,v2,mass):
        partial = [(x-c*a,y-c*b,z+c*w,bits+(c,))
                   for x,y,z,bits in partial for c in (0,1) if z+c*w <= limit]
    choices = {bits:(x,y) for x,y,_,bits in partial}
    values = sorted(set(choices.values()))
    require(len(choices)==run["feasible"] and len(values)==run["distinct_images"],
            "small-domain sizes")
    ref = [min(z)-1 for z in zip(*values)]
    require(ref == run["reference"], "small-domain ideal reference")
    # Sorted first coordinate, then second. A new minimum of the second is nondominated.
    front = []
    for x,y in values:
        if not front or y < front[-1][1]:
            front.append((x,y))
    require(front == [tuple(row["point"]) for row in run["rows"]]
            and len(front)==run["nondominated"],"frontier membership")
    return choices, values, ref


def check_small_row(row, choices, values, ref):
    """Check all empirical support traces and the augmented gap over distinct images."""
    p = tuple(row["point"])
    require(choices[tuple(row["x0"])] == p, "candidate preimage")
    x0,y0 = p
    a,b = x0-ref[0], y0-ref[1]
    require(min(a,b)>0, "reference must be strictly utopian")
    den = a+b
    gaps = [(max(b*(x-ref[0]),a*(y-ref[1]))-a*b, x+y-x0-y0)
            for x,y in values if (x,y) != p]
    delta = Q(min(d for d,_ in gaps),den)
    delta0 = max(abs(z) for _,z in gaps)
    rho = delta/(2*delta0) if delta0 else Q(1)
    # A common integer denominator keeps comparisons exact without allocating one
    # Fraction per competitor.
    scale = math.lcm(den,rho.denominator)
    factor, aug = scale//den, int(scale*rho)
    gap = Q(min(factor*d+aug*z for d,z in gaps),scale)
    require(delta > 0 and gap > 0 and row["chebyshev"] == dict(
        weights=[str(Q(b,den)),str(Q(a,den))], base_gap=str(delta), Delta0=delta0,
        rho=str(rho), augmented_gap=str(gap)), "small-domain Chebyshev gaps")
    trace = row["search"]["trace"]
    require(len(trace) == row["search"]["separation_calls"],"separator count")
    for item in trace:
        u,v = map(Q,item["lam"])
        require(u>=0 and v>=0 and u+v>0, "separator weights")
        w = u/(u+v)
        j,k = w.numerator, w.denominator-w.numerator
        x,y = choices[tuple(item["x"])]
        best = min(j*r+k*s for r,s in values)
        require(item["image"]==[x,y] and item["t_exact"]==str(w)
                and j*x+k*y==best and item["minimum_exact"]==str(Q(best,j+k)),
                "small-domain separator optimum")


def fronts(f,main):
    require(len(main)==len(f["instances"])==3,"missing instances")
    total=Counter()
    for run,ref in zip(f["instances"],main):
        require(run["domain"]==ref["domain"],"front domain")
        choices, values, reference = small_catalogue(run)
        bounds={tuple(v["point"]):v for v in ref["support_bounds"]}
        selected={tuple(v["point"]):v for v in ref["linear_runs"]}
        for row in run["rows"]:
            check_small_row(row, choices, values, reference)
            p=tuple(row["point"])
            v=bounds.pop(p)
            t=row["search"]
            require(all(v[k]==row[k] for k in ("supported","lower","upper")) and
                    row["explicit"]["certified"] is v["supported"] and
                    t["proposed"] is v["supported"] and t["certified"] is False
                    and t["claim"] is None, "front classification")
            require(row["in_primary_linear_sample"] is (p in selected),"sampling flag")
            if p in selected:
                old=selected.pop(p)
                require([(e["x"],e["f"],e["lam"]) for e in old["trace"]] ==
                        [(e["x"],e["image"],e["lam"]) for e in t["trace"]],"overlap")
                total["overlapping_calls"]+=len(t["trace"])
                total["primary_refusals"]+=1
            total["nondominated"]+=1
            total["exact_calls"]+=len(t["trace"])
            if v["supported"]:
                total["supported"]+=1
                e=row["explicit"]
                a,b=map(Q,e["lam_exact"])
                require(a+b==1 and min(a,b)>0 and a==(Q(row["lower"])+Q(row["upper"]))/2
                        and Q(e["gap_exact"])>0, "midpoint or strict support")
                total["weak_proposals" if t["conditional_claim"]=="weak_pareto" else "strong_proposals"]+=1
            else:
                total["refusals"]+=1
            for key in ["base","augmented"]:
                total[key+"_strict"]+=int(Q(row["chebyshev"][key+"_gap"])>0)
        require(not bounds and not selected,"missing points or primary traces")
    total["extra_refusals"]=total["refusals"]-total["primary_refusals"]
    require(total==f["summary"] and total["nondominated"]==22 and total["base_strict"]==total["augmented_strict"]==22,
            "front totals")

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--results",type=Path,default=ROOT/"results")
    parser.add_argument("--proof",type=Path,default=ROOT/"evidence/verified.json")
    args=parser.parse_args()
    evidence=read(args.proof)
    logs, hashes=read_logs(args.results)
    check_evidence(evidence,hashes)
    reference=read(ROOT/"evidence/verified.json")
    _, stored=read_logs(ROOT/"results")
    check_evidence(reference,stored)
    compare_proofs(reference,evidence)
    count=dual_check(evidence,logs["assignment_supported"])
    print("Stored dual inequalities verified without solving:",count)
    procurement(logs["procurement"])
    diagnostics(logs["diagnostics"])
    fronts(logs["fronts"],logs["negative_control"])
    print("Checked procurement arithmetic, singleton classifications, rounding cases and overlap of frontier records.")
    print("Verified 22 efficient images, 22 augmented gaps and 44 separator optima in the small frontiers.")

if __name__=="__main__":
    main()
