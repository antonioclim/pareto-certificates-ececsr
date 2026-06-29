# Release notes for v1.1.0

Zenodo version DOI: https://doi.org/10.5281/zenodo.21037655
GitHub release URL: https://github.com/antonioclim/pareto-certificates-ececsr/releases/tag/v1.1.0

This release supports the ECECSR-oriented manuscript "Reproducible Pareto-Efficiency Certificates for Finite Multi-Criteria Economic Decision Models".

## Main changes from the repaired release candidate

- Finalised the version string as `1.1.0` across public metadata.
- Replaced the older unsupported-point figure with the ECECSR audit-workflow Figure 1.
- Added a deterministic figure-generation script for the workflow figure.
- Added `scripts/validate_reproduction.py` to compare generated outputs against archived reference outputs while ignoring wall-clock timing fields.
- Added `.github/workflows/reproduce.yml` for optional continuous reproduction on GitHub Actions.
- Added `.gitignore`, `.zenodo.json`, Zenodo form values and release-ready metadata.
- Regenerated `MANIFEST.md` and `SHA256SUMS.txt` after all edits.

## Validation commands

```bash
python -m pytest tests -q
python experiments/run_all.py
python figures/make_fig1.py
python scripts/validate_reproduction.py
python scripts/check_integrity.py
```

## DOI note

The DOI in the manuscript and cover letter is the immutable Zenodo version DOI for this release: https://doi.org/10.5281/zenodo.21037655.
