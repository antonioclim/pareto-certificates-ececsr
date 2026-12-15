# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Antonio Clim

"""Companion code for Reproducible Pareto-Efficiency Certificates for Finite Multi-Criteria Economic Decision Models.

The package proposes weights and verifies supplied certificates. Small finite frontiers are enumerated only for diagnostic experiments.
"""
from .core import (CertificateResult, dominates, pareto_status, active_constraints,
                   check_linear_certificate, chebyshev_certificate, check_chebyshev_certificate)
from .search import certificate_search
from .support import certify_explicit_support
from .fractional import parametric_certificate

__version__ = "1.2.0"
