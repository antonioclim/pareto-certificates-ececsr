# Supplementary calculations and proofs

Use the complete source distribution and the environment described in the [reproduction guide](../REPRODUCE.md). Run the following command from the root directory.

```sh
python -B research/check_research.py
```

The command runs eleven calculations in separate processes, two at a time. It compares every JSON field with the corresponding file in [`research/reference/`](reference/). The comparison ignores the order of object keys and insignificant white space. It checks numeric types and array order and rejects missing fields, duplicate keys and non-finite numbers. A discrepancy gives a non-zero exit status. To inspect an individual result, run its script directly. For example, `python -B research/diagnostics.py` prints the diagnostic results. Neither command modifies the references.

The calculations use the [current records](../results/), the [earlier records](../historical/v1.1.0/results/) and the [source modules](../src/). Both scalar projections produce the same digest for the ordered results. The script compares it with [`price/reference.json`](../price/reference.json). Run `python -B price/check_profile.py` separately to regenerate the scalar implementation results. The historical medians are observations from the earlier experiments. The calculations here do not measure those times again.

| Question | Script | Principal recorded evidence |
|---|---|---|
| Which weights support a point? | [`finite.py`](finite.py), [`domains.py`](domains.py) | Small finite images, partial information and counterexamples |
| Do the selected decisions remain optimal? | [`intervals.py`](intervals.py) | Both endpoint traces and best competing decisions |
| Which claims survive enumeration? | [`diagnostics.py`](diagnostics.py) | Frontiers, multiple preimages, isolated weights, ratios and perturbations |
| Where does numerical representation matter? | [`scope.py`](scope.py) | Rounded totals, criterion order, conservative display and overflow |
| How much must prices change? | [`price_gap.py`](price_gap.py), [`domains.py`](domains.py) | Affine costs, benchmark mixtures and eligibility |
| How do mean thresholds affect dominance? | [`mean_coding.py`](mean_coding.py) | Bid table, enlarged catalogue and price adjustments |
| Is the threshold attainable after applying the cap again? | [`projection.py`](projection.py), [`slope.py`](slope.py), [`lattice.py`](lattice.py) | Direct real projections, right derivatives and integer price vectors |
| How many rivals can be necessary? | [`penalties.py`](penalties.py) | One and two penalty multipliers, primal and dual comparisons |

## 1. Support and strict separation

All objectives are minimised. For a fixed feasible image $y$, let $(a,b)=z-y$ for each rival $z$. At weights $(t,1-t)$ the rival costs at least as much exactly when

$$
b+(a-b)t\ge 0.
$$

Intersect these half-intervals with $[0,1]$. A negative constant empties the intersection. If a partial list already gives an empty intersection, adding rivals cannot restore support. A non-empty partial interval is the full interval if and only if both endpoints pass a global test, because every omitted inequality is affine. Each of eight possible differences was retained, hidden or absent, giving 6,561 cases. The midpoint of the partial interval passed the global test despite incomplete bounds in 81 cases and failed despite non-empty full support in 216.

At a global minimum, any first weight in $(0,1)$ certifies Pareto efficiency, including in the event of a tie. An endpoint weight alone guarantees only weak efficiency. A dominated point can tie along the coordinate with positive weight. Empty linear support is also consistent with efficiency. In a finite separation procedure, a violated cut is new whenever the master problem satisfies its existing cuts. This bounds the number of global calls by the number of distinct rival differences plus one. The small test starts at $1/2$ and explores maximising endpoints and intersections of the affine lower envelope, branching on ties among minimising rivals. Its observed maximum of two calls concerns that rule on the $3\times4$ grid, with 24,576 candidate and subset pairs.

**Strict image comparison.** Let $r$ be strictly below every image in every coordinate and set
$B(z)=\max_i (z_i-r_i)/(y_i-r_i)$. Then $B(y)=1$. If $y$ is efficient, each distinct rival has at least one worse coordinate. For a finite, non-empty set of distinct rival images this gives

$$
\delta=\min_{z\ne y}(B(z)-1)>0,\qquad
\Delta=\max_{z\ne y}\left|\sum_i(z_i-y_i)\right|.
$$

Adding $\rho\sum_i z_i$ leaves a gap of at least $\delta-\rho\Delta$. Take $0<\rho<\delta/\Delta$ when $\Delta>0$ and any positive $\rho$ otherwise. Rescaling the base score requires the same rescaling of its gap. The tests cover the two-dimensional grid and 1,024 positions on the three-dimensional binary grid. A second decision with the same image necessarily ties, whatever the augmentation.

## 2. Intervals, competitors and observed calls

Scalar optimisation determined the 12 knapsack targets and nine assignment targets by design. `intervals.py` regenerates each instance, checks the digest and tests the recorded decisions directly. The knapsack solver uses exact integer profits. To exclude a decision, the solver fixes every possible common prefix in turn, reverses the next bit and optimises the remaining suffix by dynamic programming. Every alternative has exactly one first different bit. Assignment costs are lifted from their binary64 entries to a common power-of-two denominator before summation. A competing permutation omits at least one selected edge. Forbidding each such edge in turn therefore suffices. For each assignment problem, the script checks a primal matching, feasible dual potentials and equality of costs. For smaller instances, enumeration checks 30 unrestricted solutions, 2,765 exclusions and 30 intervals.

At the verified anchor $t=3/5$, the best alternative costs at least as much. Starting separately from 0 and 1, globally minimise the scalar cost. If the target loses, replace the current endpoint by the zero $-b/(a-b)$ of the winning rival's difference. That cut excludes the old endpoint and retains the anchor. Each update moves strictly towards the anchor without discarding any supporting weight. Finitely many differences give finitely many possible updates. Once the target attains the minimum, the current bound is exact.

| Model | Instances | Recorded separation calls | Additional endpoint optimisations |
|---|---:|---:|---:|
| Knapsack | 12 | 40 | 104 |
| Assignment | 9 | 30 | 85 |
| Total | 21 | 70 | 189 |

The 189 endpoint optimisations exclude the separate alternative searches and the replay of the 70 calls. All 21 intervals have positive width. The recovered weights lie strictly inside them. Each recovered pair and each stored generating pair gives a unique optimum when the entries are interpreted exactly and normalised. The nominal pair $(3/5,2/5)$ gives 20 unique optima. The 200-item instance at seed 3 has interval $[86/153,3/5]$. At its right endpoint two decisions tie, whereas the stored generating pair gives a gap of $5/9007199254740992$.

The original timing records give weights, iteration counts and medians over seven repetitions. They do not identify the original selected decisions. The full decision checks apply to the reconstructed runs. Repeated seeds also share prefixes of random streams across sizes in all nine adjacent knapsack comparisons and all six assignment comparisons. These runs cannot estimate a population frequency of support.

### Enumeration and numerical limits

The three 14-item instances contain 24,576 feasible decisions in total. Counting within each instance gives 20,940 distinct images, 22 efficient images and 24 efficient decisions. Eleven efficient images, representing 13 decisions, lack linear support. At seed 5 the two repeated efficient images are $(-514,-407)$ and $(-509,-413)$. Each has two preimages. The augmented comparison separates all 22 efficient images strictly from distinct rivals.

All 44 calls in the frontier traces are checked against the enumerated images. Twelve also occur in the six selected refusal traces. The 70 calls above and the 44 frontier calls therefore account for 114 trace positions. The [primary verifier](../scripts/verify_witnesses.py) checks 82 of them, including the 12 refusal calls.

For the three images $(0,2m),(n,m),(2n,0)$ the middle point requires exactly $t=m/(m+n)$. The historical grid of 4,999 weights misses $1/3$ at $(m,n)=(1,2)$. Among the 255 coprime pairs with $1\le m,n\le20$, 33 recorded pairs support the middle point after exact normalisation. Swapping the criteria changes the numerical proposal outcome for 14 of 127 unordered unequal pairs. These counts depend on the numerical environment.

The known upper bound of 40 on the denominator gives a reconstruction test. Distinct reduced fractions with denominators at most 40 are separated by at least $1/(40\cdot39)$, by the integer cross-product bound (equal denominators give a larger separation). Absolute error below $1/3120$ therefore singles out the intended fraction. Rechecking it globally succeeds in all 255 cases. Doubling the images and adding $(0,4m-1)$ preserves efficiency of the middle image while destroying support in all 255. A separate construction in `scope.py` uses known ratios to form proportional dyadic inputs. It tests representation only.

In the separate two-by-two assignment example in `scope.py`, the exact aggregate difference is $-2^{-50}$ per coordinate. Both rounded totals equal 10. Certifying the rounded image cannot establish a claim about the unrounded sums. The same script checks that the displayed radius is conservative when rounding the gap early would overstate the radius by $2^{-54}$. It also checks that the exact gap is preserved outside the binary64 display range.

### Ratio and stability checks

For $D(x)>0$ on the tested domain, $r=N(x^*)/D(x^*)$ is minimal precisely when $N(x)-rD(x)\ge0$ everywhere and $x^*$ is feasible. The residual vanishes at $x^*$. Enumeration of 511 positive-denominator selections gives $-19/6$ at item 10 alone. The next distinct ratio is $-5/2$. Here each aggregate ratio is a denominator-weighted average of the individual ratios and each singleton is feasible.

For a fixed domain and fixed non-negative weights summing to one, changing each objective entry by at most $\varepsilon$ moves each weighted cost by at most $\varepsilon$. A strict decision gap $\gamma$ consequently remains positive for $\varepsilon<\gamma/2$. Fixed additive penalty terms cancel from the perturbation bound. In the 2,078-decision example the nominal gap is $31/5$. Raising the selected image and lowering its nearest rival by $\varepsilon$ in every coordinate gives exactly $\gamma-2\varepsilon$, including a tie at $31/10$. This is a guarantee for strict scalar optimality. Losing that property need not destroy Pareto efficiency. The separate 1,000-trial replay uses the stored binary weights and rounds products and sums outwards conditional on the already rounded perturbed entries.

## 3. Fixed eligibility and the effect of coding

The target bid has price $p$ in euros and duration $d$ in days. Write $(s_j,t_j)$ for catalogue entries. At a finite rate $v\ge0$ its cost is $p+vd$. Ties qualify. For a fixed eligible catalogue containing the target, the smallest target-only discount is

$$
g=\min_{v\ge0}\max_j\{p-s_j+v(d-t_j)\}
  =p-\min_{\lambda}\sum_j\lambda_j s_j,
$$

where the second minimum is over non-negative weights summing to one with mean duration at most $d$. This follows by linear programming duality, including the target in both lists. A mixture is a comparison benchmark. It imposes no operational assumption about splitting an award. At a vertex, at most two weights are positive. Compare every pure bid meeting the deadline and every pair straddling it. Independently, the primal minimum is attained at zero or at a crossing of cost lines. On the final ray the maximum includes zero and cannot keep decreasing. `price_gap.py` compares both methods over all 4,095 non-empty subsets of the 12-point grid.

The ten-lot requirement leaves A, B, D and E. For D, the comparison uses $3/4$ of A and $1/4$ of B, giving €11,500. At €1,500 per day, the minimum discount required on D alone is €2,500. With all prices adjustable independently by at most $e$, a pairwise cost difference improves by at most $2e$. Lowering D and raising all rivals attains the bound. The fixed-list minimum is €1,250. A zero gap alone allows a dominated bid to tie at a zero daily rate.

In the full-domain model each penalised active constraint has zero target residual and a non-negative multiplier. It adds a mean residual inequality to the dual. A slack constraint at the target has zero complementary multiplier. An eligible rival with non-positive residual becomes no easier to beat under a positive multiplier. Consequently the eligible-only discount is at most the full-domain penalised discount, which in turn is at most the full-domain discount with zero penalties. Both inequalities are strict in 110 of 2,952 constructed catalogues. For D the three amounts are €2,500, €6,000 and €6,000. The full-domain variant includes C, which fails the capacity screen.

### Mean coding

Code each coordinate Low below the catalogue mean and High otherwise. Minimise both codes. Initial means are €12,750 and four days. Before coding, the efficient bids are A, B and D. After coding, A, B and E are efficient and represent only two distinct codes. Coding equality as Low makes all four efficient.

Add an eligible H with six days and price $u\ge15000$ without a cap. A dominates H, so the raw frontier and the minimum cost gap for D are unchanged. Recomputing means gives $(51000+u)/5$ and $4.4$. Both B and D now have Low duration. D has a Low price exactly when $u>19000$. The corresponding condition for B is $u>29000$. Thus D dominates B in codes exactly on $(19000,29000]$. Holding the original thresholds fixed leaves the old codes unchanged.

Among the original four bids, D is efficient after coding precisely when its price is Low and B’s is High. The amount needed to cross the fixed threshold has infimum €1,250, unattained because equality is High. With recomputation, let $h=np-\sum_j s_j$ including the target. For a positive-price High–High target assume at least one Low-duration rival and that all such rivals have High price. Keep durations and membership fixed. Becoming Low in price is necessary. A target-only reduction of $e$ decreases $h$ by $(n-1)e$. Simultaneous changes decrease it by at most $2(n-1)e$, achieved by lowering the target and raising every rival. Both directions keep Low-duration rivals High in price. Since at least one rival has positive price, non-negativity does not bind near either threshold. The two infima are therefore $h/(n-1)$ and $h/[2(n-1)]$, both open. For D these are €5,000/3 and €2,500/3. The first feasible cent amounts are €1,666.67 and €833.34. Direct integer enumeration gives 864 comparisons over 108 small catalogues.

## 4. Reapplying an inclusive price cap

Retain every bid passing the fixed eligibility tests, including any initially above the cap $C$. Require $C\ge p$ for the target. Prices remain non-negative and may change independently by at most $e$. Admission is reassessed at the adjusted prices. Moving the target down and each rival up weakly improves every retained comparison and can only remove rivals. It is enough to consider $0\le e\le p/2$, since $e=p/2$ works at zero rate. At the favourable changes a rival survives precisely when $s_j+e\le C$.

For target D in the original eligible catalogue the infimum is

$$
R(C)=\min\{1250,\max(0,C-16000)\},\qquad C\ge14000.
$$

At ceilings below €16,000, B is absent and D can win at a sufficiently high rate. When B remains, the A–B comparison requires €1,250. Removing B requires a change strictly exceeding $C-16000$. Hence the infimum is unattained on $[16000,17250)$, with a zero infimum at the left endpoint. Adding F (€9,000, five days) moves the upper endpoint to €17,625. Adding G (€15,000, three days) to the original catalogue gives two intervals, $[15000,15750)$ and $[16750,17250)$. With G, a radius of €750 is attained at a cap of €16,500 and unattained at €16,750. These are counterfactual cost comparisons.

### Why the scalar profile needs only a sorted list

Use $d$ for the target duration, $s_j$ for rival prices and $t_j$ for rival durations. Equal-duration rivals impose the base level $b=\max(\{0\}\cup\{(p-s_k)/2\mid t_k=d\})$. Slower rivals impose the smallest admissible rate

$$
v(e)=\max\left(\{0\}\cup\left\{(p-2e-s_k)/(t_k-d)\mid t_k>d\right\}\right).
$$

Either calculation may include rivals outside the cap because $s_k+e>C\ge p$ makes their bound non-positive. Each faster rival still admitted requires $v(e)\le(s_j+2e-p)/(d-t_j)$. Comparing first with zero and then with each lower bound gives

$$
m_j=\min\left(\{0\}\cup\left\{(s_k-s_j)/(t_k-t_j)\mid t_k>d\right\}\right),
\qquad h_j=\max(0,(p-s_j-(d-t_j)m_j)/2).
$$

The requirement is $e\ge h_j$ or $e>C-s_j$. When $m_j<0$ the binding slower rival is cheaper than the faster one. Its price and that of the faster rival interpolate at duration $d$ to $s_j+(d-t_j)m_j$. Thus

$$
R(C)=\max\left(\{b\}\cup\{\min(h_j,(C-s_j)_+)\mid t_j<d\}\right).
$$

Sort the pairs $(s_j,h_j)$ by increasing price, breaking ties by decreasing height. Retain only strict new heights above the base and previous records. If $a$ is the preceding record height, the next rise is $[s_j+a,s_j+h_j)$ intersected with $[p,\infty)$. At its left endpoint the faster rival still qualifies and strictly blocks the target with a slower rival. A single rival cannot give this strict obstruction. At the cap its price is $C-R\ge p-2R$. Strictly below the cap it would still obstruct for a positive interval to the right of $R$, contradicting the infimum. Thus, among lower-bound witnesses based on a convex mixture with mean duration at most $d$, exactly two rivals are necessary and sufficient at each open boundary.

To minimise a secant slope from a point strictly to the left of the slower bids, keep their lower convex chain in the duration–price plane. A point above a chord cannot improve on both endpoint slopes. Each successive secant slope is a weighted mean of the preceding slope and the next edge slope. As the edge slopes increase, the secant slopes cannot fall again once they have stopped decreasing. Binary search gives the minimum in $O(\log n)$ operations. Query from $(t_j,s_j)$ for each faster rival and from $(d,p-2R)$ for the rate. With sorting and a linear scan, the construction uses $O(n\log n)$ operations and $O(n)$ storage. There are at most $2f+1$ pieces for $f$ faster rivals. A cap query requires two binary searches.

### Independent checks of scalar thresholds

**Direct projection.** `projection.py` enumerates every final admission list. Adjusted prices must lie in their allowed intervals. An admitted rival must cost at least as much as the adjusted target and have price at most $C$. Exclusion requires a price strictly greater than $C$. Fourier–Motzkin elimination combines lower and upper bounds, preserving strictness if either contributing bound is strict. The best feasible branch determines the infimum. Any closed branch at the same value establishes attainment. Back substitution constructs prices and a rate at that value or, for an open branch, at a positive increment above it. The increment illustrates feasibility. Non-attainment requires an open lower bound on every branch with the best infimum.

`slope.py` retains the cap as a free variable and shares the elementary elimination routine. Each projected branch has a lower boundary equal to a maximum of affine functions. Its right derivative is the largest slope at an active line. The minimum over branches uses the smallest of these right derivatives among branches attaining the best boundary value, irrespective of strictness. Attainment is checked separately. The ordered results agree for all 52,080 queries. Of the 81 open boundaries, 52 are zero and 29 positive. Direct projection examines 374,883 masks. The free-cap projection uses 48,372 masks across 6,720 profiles. Enumeration is exponential in the number of rivals.

**Discrete prices.** For initial prices on a lattice of step $u>0$, feasibility at a multiple of $u$ can be tested using the extreme changes, truncating the target price at zero if needed. The least feasible multiple is $u\lceil R/u\rceil$ at a closed threshold and $u(1+\lfloor R/u\rfloor)$ at an open threshold. `lattice.py` checks the formula against direct enumeration of complete integer price vectors, accepting minima at zero or a non-negative crossing. It compares the package's continuous result and checks its rate on the adjusted integer bids. The 8,505 cases require 37,809 vectors up to the first success. Rounding upwards alone fails seven times.

## 5. Active penalties, certificate size and work

Suppose that $q$ active constraints have price-independent residuals that vanish at the target. Put $m=q+1$, $z_j=(t_j-d,b_j)$ with residual vector $b_j$ and $w=(v,\mu)\ge0$. Hard exclusions have already been applied. The cap itself remains a filter.

Sort the distinct rival prices $M_1<\cdots<M_L$. For each price prefix solve

$$
H_k=\min_{e,w\ge0}\{e\mid 2e+z_j^\top w\ge p-s_j
                        \text{ for every } s_j\le M_k\}.
$$

With $H_0=0$ the heights are non-decreasing. At radius $e$ precisely the prefix with $s_j\le C-e$ remains. Feasibility is therefore equivalent to $e\ge H_k$ or $e>C-M_k$ for every $k$. Taking the largest lower bound gives

$$
R(C)=\max\bigl(\{0\}\cup\{\min(H_k,(C-M_k)_+)\mid 1\le k\le L\}\bigr).
$$

Keep only strict increases in height. A retained group rises on $[M_k+H_{k-1},M_k+H_k)$, where its predecessor has the same height as the last retained group. At the threshold the group remains eligible and its height is still too large. Immediately above it the group drops out. Elsewhere the relevant height is attained. This gives right derivative one exactly at unattained infima and zero otherwise. Intersect all intervals with $C\ge p$.

**Lower and upper witnesses.** At a positive increase, linear programming duality gives a probability mixture on the prefix with $\sum_j\lambda_j z_j\le0$ and height $(p-\sum_j\lambda_j s_j)/2$. Indeed, rescale the dual weights to total mass at most one. A positive maximum forces mass one. At a vertex with $a$ positive entries the mass equation needs at least $a-1$ further independent active constraints. Thus $a\le m+1=q+2$. A strict increase forces the mixture to use the newest price group. At a positive attained threshold it certifies a tight lower bound. On a rise it gives a strict obstruction at the boundary. An upper witness uses the optimal multipliers for the surviving prefix, dropping bids at equality only for the open limiting list. A minimum of zero needs no lower-bound witness.

**Sharpness.** For $m\ge2$, take a target with price 10 and duration 2. Give the $m$ rivals at price 7 the coordinate unit vectors as their difference vectors. Add one rival at $M=8+m$ with every entry equal to $-1$. Each cheap weight is bounded by the expensive weight. The cheapest feasible average is 8 with all $m+1$ weights equal. Omitting any cheap rival forces expensive weight at least $1/m$ and average at least $8+1/m$. Without the expensive rival no mixture qualifies. Thus $R(C)=\min(1,(C-M)_+)$. At $C=M+1-1/(2m)$ every shorter mixture fails to give the strict obstruction. At $C=M+1$ none reaches the attained bound. Both cases require $q+2$ rivals. At $C=M$ the zero boundary is open and two rivals suffice in this construction.

**Computational cost.** Sorting costs $O(n\log n)$, followed by one linear programme per price group. A scan keeps at most $2L+1$ pieces. Stored optimal multipliers and mixtures allow binary search in $O(\log L)$ plus the cost of returning the witness. Verifying a witness against all bids costs $O(nm)$ arithmetic operations. These bounds exclude bit complexity. The faster scalar construction in [the price module](../price/README.md) uses time ordering and a lower convex chain. Its preprocessing bound does not carry over to general $q$.

`penalties.py` compares exact dual vertices with direct elimination over every final admission list. On an admitted branch the adjusted rival price must lie between $\max(0,s_j-e,p-e-z_j^\top w)$ and $\min(C,s_j+e)$. On exclusion $e>C-s_j$ suffices. A third calculation enumerates primal bases on prefixes and checks upper and lower witnesses. It reuses the first calculation's dual mixtures. The cap probes include dual breakpoints, intermediate values and perturbations of $10^{-40}$ in the sharpness examples. The direct elimination uses no dual mixture in solving a given case.

| Active penalties | Catalogues | Prefix programmes | Cap comparisons | Admission masks | Open | Cases requiring q + 2 rivals |
|---|---:|---:|---:|---:|---:|---:|
| 1 | 102 | 320 | 726 | 13,767 | 21 | 7 |
| 2 | 102 | 315 | 600 | 11,223 | 19 | 7 |

The final column counts comparisons for which no lower-bound mixture with fewer rivals suffices. Seven comparisons require three rivals when $q=1$ and seven require four when $q=2$. Each row uses six constructed catalogues and 96 seeded catalogues with at most five rivals. The counts describe these test sets. The general size bound follows from the vertex argument and its sharpness construction.
