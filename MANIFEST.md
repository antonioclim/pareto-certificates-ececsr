# Contents and evidence map

This map links the article to the data, implementations, tests and mathematical arguments in version 1.2.0. Begin with the [worked example](README.md) or go directly to the [reproduction guide](REPRODUCE.md). The [release notes](RELEASE_NOTES.md), [citation guidance](CITATION.md) and [rights statement](RIGHTS.md) describe this distribution.

## From the article to the calculations

| Sections | Question or result | Inputs and independent checks |
|---|---|---|
| 1–3 | Price screening, common rate, attainment and the cent grid | [Price guide](price/README.md), [eight catalogue and proof pairs](price/examples/), [profile generator](src/pareto_certificates/price_profile.py) and [standalone verifier](src/pareto_certificates/price_verify.py) |
| 1–3 | Computation for one cap or a full profile | [Single-cap calculation](price/single_cap.py), [reference cases](price/reference.json) and [profile checks](price/check_profile.py). The [projection](research/projection.py) and [slope](research/slope.py) calculations also compare the ordered grid results. |
| 4–5 | Support, endpoints, fixed parameters and numerical proposals | [Python module](src/pareto_certificates/), [unit tests](tests/), [integer endpoint enumeration](scripts/check_endpoints.py) and [interval calculations](research/intervals.py) |
| 4–5 | Computational experiments | [Experiment runner](experiments/run_all.py), [procurement script](scripts/procurement.py), eight records below and [separate proof file](evidence/verified.json) |
| 6–7 | Scope of the results, counterexamples and limits on inference | [Validation report](VALIDATION_REPORT.md), [supplementary calculations](research/README.md) and their [reference outputs](research/reference/). The reported cases are synthetic. |

## Eight fixed experiment logs

All eight files in [results](results/) are required. The [primary verifier](scripts/verify_witnesses.py) checks the first five mathematically. The [export reader](scripts/check_exports.py) checks the assignment duals and the three supplementary records.

| File | Subject and scope |
|---|---|
| [knapsack_supported.json](results/knapsack_supported.json) | Twelve candidate decisions, separation traces and the tie at the nominal weights for size 200, seed 3 |
| [assignment_supported.json](results/assignment_supported.json) | Nine candidate permutations and their separation traces. The separate proof file supplies exact potentials. |
| [negative_control.json](results/negative_control.json) | Six selected linear refusals, their witnesses and eleven Chebyshev checks |
| [stability.json](results/stability.json) | Exact gap, perturbation bound and 1,000 trials |
| [fractional.json](results/fractional.json) | Minimum ratio and residual over 511 qualifying decisions |
| [fronts.json](results/fronts.json) | Twenty-two non-dominated images, exact intervals, 44 separation calls and the gaps for the base and augmented criteria |
| [diagnostics.json](results/diagnostics.json) | Two rounding counterexamples, 255 singleton supports and one three-criterion example |
| [procurement.json](results/procurement.json) | Original bids, capacity filter, pricing and delivery rules, score transformations and supporting comparisons |

The primary domain fingerprint is computed from a compact JSON object containing the domain and data. Its keys are sorted and the fingerprint itself is omitted. The ordered arrays are `[C1, C2]` for assignment and `[v1, v2, w, cap]` for knapsack. The proof checker regenerates them. Assignment seed labels 1, 2 and 3 correspond to generator seeds 101, 102 and 103.

## Reproduction and integrity

| File or directory | Purpose |
|---|---|
| [verify.py](verify.py) | Standalone check of the distribution against its SHA-256 manifest using only the Python standard library |
| [scripts/reproduce.py](scripts/reproduce.py) | Entry point for source checks, regeneration and final comparisons. [REPRODUCE.md](REPRODUCE.md) gives the commands. |
| [scripts/record_io.py](scripts/record_io.py) and [reference_records.json](scripts/reference_records.json) | Strict reading and one canonical content digest per current log. The digests omit timing magnitudes after their internal checks. |
| [scripts/seal_records.py](scripts/seal_records.py) | Maintainer tool for preparing a future reference from trusted inputs. Replay never calls it. |
| [evidence/verified.json](evidence/verified.json) | Eight raw input digests, independent mathematical evidence for the primary records and summary counts |
| [scripts/validate_reproduction.py](scripts/validate_reproduction.py) | Current and historical comparisons, with explicit handling of timing samples and changes in search status |
| [scripts/check_mutations.py](scripts/check_mutations.py) and [check_integrity_mutations.py](scripts/check_integrity_mutations.py) | Negative controls that alter primary records, inventories, data types, evidence and supplementary claims |
| [research/check_research.py](research/check_research.py) | Recomputes eleven supplementary records and reconciles the ordered price grid across implementations |
| [figures/make_figures.py](figures/make_figures.py) | Regenerates Figure 1 on support and Figure 2 on price thresholds in PNG and SVG |
| [figures/price_explorer.html](figures/price_explorer.html) and [test_explorer.cjs](figures/test_explorer.cjs) | Standalone illustration and separate offline Node.js checks using DOM stubs |
| [historical/v1.1.0](historical/v1.1.0/) | Five historical logs and the original environment snapshot for comparison only. The earlier figure files remain in the original archives. See [provenance](metadata/provenance.json). |
| [metadata](metadata/) | Version, provenance, reference environment and identifiers for earlier material |
| [SHA256SUMS.txt](SHA256SUMS.txt) | SHA-256 digests for every supplied file except the checksum list itself. An independently trusted digest is needed to detect replacement of the list and its contents together. |
