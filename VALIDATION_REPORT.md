# Validation of version 1.2.0

These results concern finite synthetic examples in the [reference environment](metadata/environment_snapshot.json). The [reproduction guide](REPRODUCE.md) gives the commands and the [evidence map](MANIFEST.md) identifies the files used for each check. Their scope depends on the catalogue, comparison domain, objective coding and precision of the supplied values. A numerical proposal requires independent evidence before it can support a global claim.

## Price screening

| Question | Observed result |
|---|---|
| Do separate calculations agree on the radius and its attainment? | The profile and single-cap algorithms agreed on all 52,080 eligible queries across 6,720 target profiles. The independent verifier accepted both sets of records in 104,160 calls altogether. The ordered results also matched the projection and slope calculations. |
| Is the threshold always attained? | Of the 52,080 queries, 81 had an unattained continuous infimum. This infimum was zero in 52 cases and positive in 29. With G and a ceiling of €16,750, the continuous infimum is €750 and the minimum on the cent grid is €750.01. |
| Is a witness unique? | The two procedures supplied different admissible witnesses in 3,100 grid cases. The verifier checks the lower bound and the rate against an independently supplied ordered catalogue. |
| How are adverse changes tested? | The price checks rejected 51 deliberate modifications. The supplementary comparisons include 400 seeded catalogues and 956 subset enumerations. |
| Can a change of decision rule affect D? | In the original capacity-eligible catalogue, D’s least excess cost under a daily tariff is €2,500 at €1,500 per day. D is uniquely fastest for budgets from €14,000 inclusive to €16,000 exclusive. The weighted average of A and B at four days is a geometric benchmark outside the single-supplier choice set. Binary coding changes the efficient set. A strictly increasing delay score preserves that set and makes D supported. |

The catalogue pairs demonstrate the exchange format. For a new case, the verifier needs a trustworthy catalogue from the data custodian. A digest alone cannot establish completeness or identify the custodian. The required movements in rival quotes express sensitivity to joint price changes. They imply no authority to alter those quotes.

## Support and exact comparisons

| Question | Observed result |
|---|---|
| What did the primary calculations establish? | The independent verifier confirmed optimality at the recorded weights for 12 reconstructed knapsack decisions and nine reconstructed assignments. Their searches made 70 separation calls and added 49 cuts. Six selected refusals required 12 further calls. All 82 solutions returned by the separation oracle were optimal at their stored weights. Eleven complete-image Chebyshev checks passed. |
| Can the assignments be checked without an optimiser? | Nine final permutations have row and column potentials. The export reader checks 6,300 rational inequalities, selected equalities, domain digests, search status and objective agreement. |
| What do the small frontiers show? | There are 24 efficient decisions with 22 distinct efficient images. Eleven images have support and eleven lack it. The 44 separation calls include the 12 primary refusal calls. Together with the 70 calls for supported decisions, these account for 114 trace positions. Each returned scalar minimum was compared with the full image. Both the base and augmented rational gaps were positive for all 22 targets. |
| Can rounding conceal a better rival? | Two dominated candidates obtain numerical proposals. Exact equal-weight gaps are −2⁻⁵⁰ and −1/2. For both candidates, support remains only at an endpoint and establishes weak efficiency. |
| Does numerical search always recover singleton support? | It returned 33 proposals with 19 dyadic and 14 non-dyadic normalised first weights. Repeated cuts left 222 cases unresolved. Exact intervals confirm singleton support in all 255 cases. The three-criterion diagnostic has an analytically negative margin and an inconclusive numerical status. |
| What do the stability and ratio checks show? | The stability example gives a gap of 31/5 and a radius of 31/10. The candidate survived all 1,000 sampled perturbations. The minimum ratio over 511 qualifying decisions is −19/6 and the minimum parametric residual is zero. |

The original timing records do not identify the selected decisions. The independent checks therefore concern the reconstructed decisions. Reuse of random seeds across problem sizes also limits the interpretation of these cases. The [supplementary calculations](research/README.md) explain the selection, reconstruction and overlap between traces.

The raw final binary64 pair is retained in each of the 255 singleton cases. A ratio of binary fractions can have a denominator other than a power of two. For the target 1/3, the third raw residual is −2⁻⁵³. The exact sum of the two weights before normalisation is 1 + 2⁻⁵⁴.

The integer-only endpoint check covers all 524,288 combinations of target and feasible set in non-empty subsets of the four-by-four integer lattice. In 96,353 cases, support intersects the open unit interval and the target is efficient. For each endpoint, 74,273 targets have support only at that endpoint and are dominated. Among unsupported targets, 576 are efficient and 278,813 are dominated. The separate API tests cover 2,304 positions in all 511 non-empty subsets of the three-by-three lattice.

## Reproduction checks and limits

- The reference Python run passed 89 tests and eleven supplementary calculations. The primary mutation runner rejected 32 changes. A further 58 rejection checks cover inventory, types, evidence and arithmetic. Some checks exercise distinct readers using the same altered value.
- All 13,789 current non-timing values agreed exactly. The largest absolute difference across 383 shared historical values was about 1.24 × 10⁻¹⁴, within the historical tolerance of 10⁻¹². The comparator separately checks 63 historical status fields. For each of 27 timing series it validates seven non-negative measurements and the median. Actual times can vary across runs.
- The primary verifier shares NumPy data generation with the experiments. The verifier allows a discrepancy of at most 10⁻⁹ when comparing the restricted master objective with its exact optimum. An exact negative optimum gap always fails the relevant support test. Fixed-parameter checks cannot recover precision lost before conversion to binary64.
- Agreement with the canonical record fingerprints establishes consistency of the parsed data. Independent arithmetic checks address the specific claims above. These checks do not certify solver internals, execution history, untested domains or real-world data quality.
- The PNG and SVG files for both figures matched byte for byte in the reference run. Other renderers or library versions can produce different bytes. The separate Node.js check covered 1,500,003 cent-grid cases across three catalogues, 27 presets and simulated control events. These tests use substitutes for DOM elements. They do not assess browser layout, native keyboard handling or accessibility.
