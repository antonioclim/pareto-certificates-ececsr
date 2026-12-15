# Price caps and independently checkable certificates

In this synthetic example the buyer requires at least ten lots. The buyer applies an inclusive ceiling to each adjusted price, then minimises the sum of the adjusted price and delivery time valued at a common non-negative daily rate. A tie qualifies. All prices must remain non-negative. Each may move independently within the same bound. Allowing rivals’ quotes to change measures sensitivity to price movements. It gives the target supplier no control over those quotes.

## Check the example with G

Run these commands from the [root of the full distribution](../README.md). All three commands require only the Python standard library. The standalone verifier has no dependency on the generator or the other modules.

```sh
python -B -S src/pareto_certificates/price_verify.py price/examples/plusG_16500_trusted.json price/examples/plusG_16500_proof.json
python -B -S src/pareto_certificates/price_verify.py price/examples/plusG_16750_trusted.json price/examples/plusG_16750_proof.json
python -B -S price/check_profile.py
```

| Price ceiling | Infimum | Attained | Minimum on the cent grid | Rate per day | Lower-bound bids |
|---:|---:|:---:|---:|---:|---|
| €16,500 | €750 | Yes | €750.00 | €2,500 | G and A |
| €16,750 | €750 | No | €750.01 | €2,500 | B and A |

The second record reports the grid minimum as `"75001/100"`. At the larger ceiling, B remains eligible at a change of exactly €750. B and A together rule out every non-negative tariff at that budget. An extra cent allows B to cross the ceiling. At an unattained boundary, the reported rate is a limiting witness from the right and works at the stated grid minimum.

For a new certificate, the following command writes compact JSON to standard output. Save it outside the source directory to preserve the file inventory.

```sh
python -B -S src/pareto_certificates/price_profile.py price/examples/plusG_16750_trusted.json
```

The example files ending in `_trusted.json` are fixtures. For an independent check, obtain the first input separately from the custodian of the catalogue. The verifier compares the entire context, including row order, against this input. It also checks the SHA-256 digest of the submitted context. The digest cannot authenticate the custodian or establish that a shared source contained every relevant bid. To check that the verifier rejects a mismatched catalogue, run the following command separately. It should report `Rejected: external-context` and return a non-zero exit status.

```sh
python -B -S src/pareto_certificates/price_verify.py price/examples/plusG_16500_trusted.json price/examples/plusG_16750_proof.json
```

## Query the profile

Start a session with `python -B` in the root directory. The example uses the ordered list after the capacity test. The complete exchange also includes C, which offers only eight lots.

```python
import sys
sys.dont_write_bytecode = True
sys.path.insert(0, "src/pareto_certificates")
from price_profile import build_profile
from fractions import Fraction

bids = [(10000, 5), (16000, 1), (14000, 4), (11000, 6), (15000, 3)]
profile = build_profile(bids, 2)
print(profile.unattained_intervals())
answer = profile.query(16750)
print(answer)
print(answer.minimum_on_grid(Fraction(1, 100)))
```

The zero-based index of D is 2. The infimum is unattainable on two half-open intervals, $[15000,15750)$ and $[16750,17250)$. For the query at €16,750, witness positions `(1, 0)` identify B and A.

Keep all capacity-eligible rivals, including those above the initial ceiling. Supply a list or tuple of ordered pairs. Use non-negative Python integers or reduced `Fraction` objects with Python integer components for every price, duration and cap. The target must be initially eligible. Calling `minimum_on_grid` directly presupposes that the original prices are multiples of the positive step. The JSON path checks that assumption.

The profile builds a lower convex chain of the slower rivals and uses secant slopes to find the binding slower rival for each faster one. Sorting by price and discarding heights already reached leaves increasing plateau levels. A binary search locates the last rise that has started at the given ceiling. A second search determines the rate. For one target, preprocessing costs O(n log n) comparisons and arithmetic operations and O(n) storage. A scalar query costs O(log n). Enumerating all intervals or reading a complete exchange is a separate operation. These bounds exclude the bit cost of exact arithmetic.

## Format and checks

* A `bid-catalogue-1` object records the catalogue ID, target ID, rule, currency, duration unit, capacity unit, demand, tick, cap and ordered rows. Each row has an ID, price, days and capacity. The rule and units must match the examples. Labels begin with an ASCII letter and contain only ASCII letters, digits, dot, underscore or hyphen. The limit is 64 characters. Row IDs are unique, including those of excluded rows. Equal observations with distinct IDs are permitted.
* A `price-certificate-1` object carries the complete input, its digest and a proof. The digest uses compact ASCII JSON generated by Python with sorted object keys, no optional spaces and unchanged array order. The proof records the infimum, Boolean attainment flag, rate, at most two ordered rival IDs and minimum grid change. Each file must be a UTF-8 JSON object of at most 4,000,000 bytes. Extra, missing or duplicate properties are rejected.
* Demand and capacity are integers between zero and one trillion, with strictly positive demand. All other numerical fields are non-negative reduced rational strings such as `"750"` or `"1/100"`. The respective length limits for input and proof numbers are 256 and 4,096 characters. The tick is positive. Only prices are constrained to the lattice. The ceiling and daily rate may lie off it.
* A single rival must be at least as fast as the target. For a pair, one bid must be strictly faster and the other strictly slower, in that order. Their interpolated price at the target duration must undercut the target by at least twice the radius. For an unattained boundary the gap is strict and the fast bid reaches the ceiling. If the minimum is zero, no lower-bound witness is required.
* The verifier scans all admitted rivals at the reported rate. At an attained boundary it retains rivals exactly on the ceiling. At an unattained boundary it checks the limiting list after dropping equality. Finally it reapplies the inclusive ceiling at the discrete amount and checks the rate again. For a radius $r$ and price step $u$ the minimum adjustment is $u\lceil r/u\rceil$ if the infimum is attained and $u(1+\lfloor r/u\rfloor)$ otherwise. The arithmetic checks of a supplied record take linear work in the number of bids. A zero-rate tie can include a dominated bid.

## Reproduction and interpretation

[`check_profile.py`](check_profile.py) reads the five original offers from [`results/procurement.json`](../results/procurement.json), converts thousands of euros to euros and checks them against the stated catalogue. The four variants separately add F (€9,000, five days), G (€15,000, three days), H (€15,000, six days) or H (€20,000, six days). Each addition provides ten lots. The reference file [`reference.json`](reference.json) contains 40 cases, eight of which also have complete file pairs.

The experiment constructs 6,720 target profiles on multisets of one to four bids and evaluates 52,080 eligible queries. The possible prices are 0, 1/3, 5/4 and 2. The possible durations are 0, 1/2 and 5/3. Ten caps are tested subject to initial eligibility. The step is 1/12. The second algorithm in [`single_cap.py`](single_cap.py) finds the last infeasible price slack when zero fails and minimises an upper envelope for just one ceiling. Both constructions pass through the same independent verifier, resulting in 104,160 record checks. There are 81 unattained thresholds and 3,100 instances in which the admissible lower witnesses differ. These counts describe the particular finite grid.

The ordered digest covers the rows, target position, cap, infimum and attainment flag in enumeration order. An independent calculation in [`research/projection.py`](../research/projection.py) produces the same digest. The control also tests 51 rejected changes, 400 additional seeded catalogues, 1,269 joint comparisons, 956 subset enumerations, changes of units and examples attaining 2f + 1 pieces for up to 257 faster rivals. A successful run ends with `PASS price profiles, independent exchange checks and 51 rejected modifications`. All comparisons use exact arithmetic. The [mathematical argument](../research/README.md) establishes the general result. The finite grid and stress tests cover the cases specified here.
