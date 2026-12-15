# Reproducible Pareto-Efficiency Certificates for Finite Multi-Criteria Economic Decision Models

**Antonio Clim** · Version **1.2.0**

[![DOI 10.5281/zenodo.25233881](https://zenodo.org/badge/DOI/10.5281/zenodo.25233881.svg)](https://doi.org/10.5281/zenodo.25233881)

How much would prices have to change for a particular bid to win or tie? A buyer screens bids for capacity and price, then minimises the sum of the quoted price and the cost of delivery time at a common non-negative daily rate. Each quoted price can move independently by up to the same amount. The buyer reapplies the price ceiling after these changes. The calculation measures sensitivity to joint price changes in a synthetic catalogue.

## Why an extra cent matters

For bid D in the catalogue with G, a ceiling of €16,500 gives a minimum adjustment of €750. Raising the ceiling to €16,750 leaves the infimum at €750 but makes it unattainable. At exactly €750, rival B still meets the new ceiling. Together, B and A rule out every non-negative daily rate for D. An extra cent allows B to cross the ceiling. The smallest feasible adjustment on a cent grid is then €750.01 at a rate of €2,500 per day.

From the root of a clean copy of the full distribution, check the file inventory and verify the two examples with Python 3.11 or later. These commands use only the standard library.

~~~sh
python -I -B verify.py
python -B -S src/pareto_certificates/price_verify.py price/examples/plusG_16500_trusted.json price/examples/plusG_16500_proof.json
python -B -S src/pareto_certificates/price_verify.py price/examples/plusG_16750_trusted.json price/examples/plusG_16750_proof.json
~~~

Both records give `"infimum": "750"`. The value of `attained` changes from `true` to `false` and `minimum_on_grid` changes from `"750"` to `"75001/100"`. The supplied catalogues illustrate the file format. To assess a new claim, obtain an independent copy of the ordered catalogue from its custodian.

- Open the [interactive price explorer](figures/price_explorer.html) locally and select the catalogue with G.
- Use the [price guide](price/README.md) to construct a profile, inspect the binding rivals or verify a certificate.
- Follow the [reproduction guide](REPRODUCE.md) to run the experiments, tests and figure comparisons. The [evidence map](MANIFEST.md) connects the calculations to the corresponding sections of the article.
- Consult the [supplementary proofs](research/README.md) and [validation report](VALIDATION_REPORT.md) for the assumptions, counterexamples and limits of the checks.

## Interpreting a search

The [numerical search](src/pareto_certificates/search.py) always returns `certified=False` and `claim=None`. The search status determines which checks to make next.

| Result | Interpretation and next check |
|---|---|
| `proposed=True` and `reason=candidate_by_separation` | `conditional_claim` records what would follow under the oracle assumptions. Verify feasibility, data and a global minimum at the proposed weights. A strict claim based on a gap also needs a verified comparison excluding the selected decision. |
| `reason=finite_witness_refusal` | The returned inequalities rule out linear support when the penalty multipliers are zero. Check the original costs and domain membership of each rival. The candidate may still be efficient. |
| Repeated cut, exhausted budget, unconfirmed margin or solver failure | The result is inconclusive. An incomplete pool can omit a binding competitor. |
| Failure of a strict test at given weights | Another choice of weights may yield a positive gap. |

## Three ways to verify a claim

1. Given the complete set of feasible two-criterion images, `certify_explicit_support(Y, i0)` constructs the closed supporting interval exactly, checks a rational choice against every row and returns a scoped claim or at most two rival indices. A zero-weight tie can yield weak efficiency for a dominated decision. The optional `include_dominator=True` requests an explicit dominating row when one exists.
2. For a given comparison table and fixed parameters, `check_linear_certificate` and `check_chebyshev_certificate` use the exact rational values of binary64 inputs. Each constraint with a positive multiplier must bind at the feasible candidate. The linear gap excludes the selected decision. The Chebyshev gap excludes every decision with the selected image. Both depend on the comparison domain supplied by the caller.
3. For the fixed implicit models, [the independent verifier](scripts/verify_witnesses.py) records a verified decision, regenerated domain and exact normalised weights. The [assignment duals](evidence/verified.json) can be checked without an optimiser. Knapsack verification recomputes an optimum.

## Citation, provenance and rights

To reproduce the calculations, download [version 1.2.0 from Zenodo](https://doi.org/10.5281/zenodo.25233881) or export [Git tag `v1.2.0`](https://github.com/antonioclim/pareto-certificates-ececsr/tree/v1.2.0). If you use `main`, record the full commit hash.

See [CITATION.md](CITATION.md) and [CITATION.cff](CITATION.cff) for citation details, the [release notes](RELEASE_NOTES.md) for changes and [RIGHTS.md](RIGHTS.md) for the scope of the MIT and CC BY 4.0 licences.

The [Zenodo deposit for version 1.1.0](https://doi.org/10.5281/zenodo.21039178) and the [GitHub release for version 1.1.0](https://github.com/antonioclim/pareto-certificates-ececsr/releases/tag/v1.1.0) are earlier distributions. Their downloadable archives differ in checksums and citation metadata. The [provenance record](metadata/provenance.json) distinguishes the two archives and records their corresponding commits. The historical records here serve only as comparators. The terms of the earlier distributions remain unchanged. The [earlier preprint](https://doi.org/10.21203/rs.3.rs-10071871/v1) has a separate identifier.
