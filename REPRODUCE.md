# Reproducibility protocol

This file records the terminal-only protocol used to validate version 1.1.0 of the ECECSR reproducibility kit. The protocol uses no Jupyter notebooks and no Spyder project files.

## Environment used for validation

- Python: 3.13.5
- NumPy: 2.3.5
- SciPy: 1.17.0
- pytest: 9.0.2
- Matplotlib: 3.10.8

## Commands

```bash
python -m pytest tests -q
python experiments/run_all.py
python figures/make_fig1.py
python scripts/validate_reproduction.py
python scripts/check_integrity.py
```

By default, the experiment scripts write fresh outputs to `reproduced_results/` and the figure script writes fresh outputs to `reproduced_figures/`. The archived manuscript reference files in `results/` and `figures/` are therefore not modified by ordinary reproduction.

To redirect generated experiment outputs:

```bash
PARETO_CERT_RESULTS_DIR=/path/to/output python experiments/run_all.py
```

To redirect generated figure outputs:

```bash
PARETO_CERT_FIGURE_DIR=/path/to/output python figures/make_fig1.py
```

## Expected test result

```text
8 passed
```

## Expected generated experiment files

```text
reproduced_results/assignment_supported.json
reproduced_results/fractional.json
reproduced_results/knapsack_supported.json
reproduced_results/negative_control.json
reproduced_results/stability.json
```

`validate_reproduction.py` compares deterministic fields with the archived reference outputs and ignores wall-clock timing fields.

## Expected generated figure files

```text
reproduced_figures/Fig1.eps
reproduced_figures/Fig1.png
```

## Data status

All instances are synthetic. The archive contains no personal data, no survey data, no institutional data and no external datasets.
