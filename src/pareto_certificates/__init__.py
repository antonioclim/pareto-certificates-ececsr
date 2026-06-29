# SPDX-License-Identifier: LicenseRef-Proprietary-Research-Reproducibility-1.0
# Copyright (c) 2026 Antonio Clim. All rights reserved.
# See LICENSE.txt for permitted scholarly reproducibility use.

"""Companion code for Reproducible Pareto-Efficiency Certificates for Finite Multi-Criteria Economic Decision Models.

The package verifies and searches certificate objects. It is not a multi-objective optimiser and it does not compute frontiers.
"""
from .core import (CertificateResult, dominates, pareto_status, active_constraints,
                   check_linear_certificate, chebyshev_certificate, check_chebyshev_certificate)
from .search import certificate_search
from .fractional import parametric_certificate

__version__ = "1.1.0"
