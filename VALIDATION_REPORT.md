# Validation report - ECECSR reproducibility kit v1.1.0

Archive directory: `pareto-certificates-ececsr-reproducibility-kit-v1.1.0`

## Repairs and finalisation applied

1. Finalised the kit identity as version `1.1.0`.
2. Finalised metadata and removed phase-specific wording from public-facing files.
3. Replaced the earlier geometry figure with the ECECSR audit-workflow Figure 1.
4. Added `scripts/validate_reproduction.py` for deterministic reproduction comparison.
5. Added `.github/workflows/reproduce.yml` for optional GitHub Actions reproduction.
6. Added `.zenodo.json`, Zenodo form values and release notes for public deposition.
7. Regenerated `MANIFEST.md` and `SHA256SUMS.txt` after all edits.

## Validation commands executed in Phase 4

```bash
python -m pytest tests -q
python experiments/run_all.py
python figures/make_fig1.py
python scripts/validate_reproduction.py
python scripts/check_integrity.py
```

## Expected test result

```text
8 passed
```

## Data and privacy audit

The kit contains synthetic instances only. No personal data, institutional data, survey data, clinical data, third-party dataset or copyrighted third-party figure is included.

## DOI status

The final manuscript, cover letter and author statements use the immutable Zenodo version DOI https://doi.org/10.5281/zenodo.21037654 and the GitHub release URL https://github.com/antonioclim/pareto-certificates-ececsr/releases/tag/v1.1.0.
