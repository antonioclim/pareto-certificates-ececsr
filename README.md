# Reproducible Pareto-Efficiency Certificates for Finite Multi-Criteria Economic Decision Models: companion Python verification kit

This archive is the version 1.1.0 companion reproducibility kit for Antonio Clim's ECECSR-oriented manuscript **Reproducible Pareto-Efficiency Certificates for Finite Multi-Criteria Economic Decision Models**.

The kit reproduces the synthetic computational checks, certificate diagnostics and Figure 1 used by the manuscript. It is an audit and verification package. It is not a multi-objective optimiser, it does not compute full Pareto frontiers except in deliberately small diagnostic controls and it contains no real-world, personal, institutional or third-party research data.

## Version status

Version 1.1.0 is the final ECECSR reproducibility archive associated with the manuscript submission. The immutable Zenodo version DOI is https://doi.org/10.5281/zenodo.21037654. The source repository is https://github.com/antonioclim/pareto-certificates-ececsr and the versioned GitHub release is https://github.com/antonioclim/pareto-certificates-ececsr/releases/tag/v1.1.0.

## Licence and permitted use

This repository is not open-source software. It is released under the **Proprietary Research-Reproducibility Licence v1.0**. The code may be inspected and run locally solely for scholarly evaluation and reproduction of the results reported in the associated manuscript. Redistribution, modification, republication, sublicensing, commercial use, incorporation into other software, derivative works, model-training use and automated benchmark-mining use are not permitted without prior written permission from the copyright holder. See `LICENSE.txt` for the binding licence text.

## Contents

- `src/pareto_certificates/core.py` - linear certificate verification, Pareto diagnostics, strict-gap stability and augmented Chebyshev finite-image certificates.
- `src/pareto_certificates/search.py` - LP-based delayed constraint generation with weak and strict modes.
- `src/pareto_certificates/fractional.py` - candidate-relative Dinkelbach-style parametric certificate for ratio objectives.
- `src/pareto_certificates/instances.py` - synthetic bi-objective knapsack and assignment instances, exact separation oracles and small-instance enumeration utilities.
- `experiments/` - scripts that reproduce the computational diagnostics.
- `tests/` - property and metamorphic tests tied to the mathematical statements.
- `figures/` - source and archived output for Figure 1.
- `results/` - archived reference JSON outputs used by the manuscript.
- `.github/workflows/reproduce.yml` - optional GitHub Actions workflow for tests, reproduction and integrity checks.
- `reproduced_results/` - default location for fresh experiment outputs created by reproduction runs; this directory is intentionally not included in the release archive.
- `reproduced_figures/` - default location for freshly regenerated figure files; this directory is intentionally not included in the release archive.

## Installation

A recent Python 3.10+ environment is recommended. This release was validated under Python 3.13.5, NumPy 2.3.5, SciPy 1.17.0, pytest 9.0.2 and Matplotlib 3.10.8.

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
pip install -r requirements-figures.txt
```

On Windows PowerShell, activate the environment with:

```powershell
.venv\Scripts\Activate.ps1
```

## Validation

Run the tests and integrity check:

```bash
python -m pytest tests -q
python scripts/check_integrity.py
```

Reproduce the synthetic experiments without altering the archived reference results:

```bash
python experiments/run_all.py
python scripts/validate_reproduction.py
```

The fresh outputs will be written to `reproduced_results/`. To intentionally overwrite or redirect outputs, set `PARETO_CERT_RESULTS_DIR`.

Regenerate Figure 1 without altering the archived reference figure:

```bash
python figures/make_fig1.py
```

The fresh figure files will be written to `reproduced_figures/`. To intentionally overwrite or redirect figure outputs, set `PARETO_CERT_FIGURE_DIR`.

## Main technical components

1. verification of finite linear/Lagrangian certificates over declared verification domains;
2. distinction between weak and strict certificate modes;
3. augmented Chebyshev certification on full finite objective images;
4. stability-radius checks based on strict certificate gaps;
5. candidate-relative fractional-objective checks;
6. delayed constraint-generation certificate search on synthetic bi-objective knapsack and assignment instances;
7. reproducibility checks for JSON result files and Figure 1 generation.

## Citation

Please cite the exact versioned Zenodo record associated with this release:

Clim, A. (2026). *Reproducible Pareto-Efficiency Certificates for Finite Multi-Criteria Economic Decision Models: companion Python verification kit* (Version 1.1.0) [Computer software]. Zenodo. https://doi.org/10.5281/zenodo.21037654.

The source repository for the release is https://github.com/antonioclim/pareto-certificates-ececsr; the versioned GitHub release is https://github.com/antonioclim/pareto-certificates-ececsr/releases/tag/v1.1.0.

## Contact

Antonio Clim - `antonio.clim@csie.ase.ro` - ORCID `0000-0003-4745-0431`.
