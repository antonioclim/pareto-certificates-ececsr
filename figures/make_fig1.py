# SPDX-License-Identifier: LicenseRef-Proprietary-Research-Reproducibility-1.0
# Copyright (c) 2026 Antonio Clim. All rights reserved.
# See LICENSE.txt for permitted scholarly reproducibility use.

"""Generate Figure 1 of the ECECSR manuscript.

The diagram is the candidate-audit workflow used in the article. It is a schematic
reproducibility figure rather than an empirical plot.
"""
from __future__ import annotations

import os
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch, FancyArrowPatch

FIXED_EPS_DATE = "%%CreationDate: 2026-06-29 00:00:00 UTC"


def add_box(ax, xy, wh, text, fontsize=12):
    x, y = xy
    w, h = wh
    patch = FancyBboxPatch(
        (x, y), w, h,
        boxstyle="round,pad=0.025,rounding_size=0.12",
        linewidth=1.6,
        edgecolor="black",
        facecolor="white",
    )
    ax.add_patch(patch)
    ax.text(x + w / 2, y + h / 2, text, ha="center", va="center", fontsize=fontsize)
    return patch


def add_arrow(ax, start, end):
    arrow = FancyArrowPatch(
        start, end,
        arrowstyle="-|>",
        mutation_scale=16,
        linewidth=1.5,
        color="black",
        shrinkA=2,
        shrinkB=2,
    )
    ax.add_patch(arrow)


def main() -> None:
    root = Path(__file__).resolve().parents[1]
    out_dir = Path(os.environ.get("PARETO_CERT_FIGURE_DIR", root / "reproduced_figures"))
    out_dir.mkdir(parents=True, exist_ok=True)

    fig, ax = plt.subplots(figsize=(10.8, 5.8), dpi=300)
    ax.set_xlim(0, 10.8)
    ax.set_ylim(0, 5.8)
    ax.axis("off")

    add_box(ax, (0.45, 3.35), (1.55, 0.85), "1. Selected\nalternative")
    add_box(ax, (2.35, 3.35), (1.75, 0.85), "2. Declared\nfinite model\nand domain")
    add_box(ax, (4.45, 3.35), (1.75, 0.85), "3. Linear or\nLagrangian\ncheck")
    add_box(ax, (6.7, 4.1), (1.55, 0.65), "4a. Positive\ncertificate")
    add_box(ax, (6.7, 2.6), (1.55, 0.75), "4b. Full-image\nChebyshev\ncheck")
    add_box(ax, (4.45, 1.8), (1.75, 0.75), "Family-relative\nrefusal\nrecorded")
    add_box(ax, (8.65, 3.15), (1.25, 0.9), "5. Audit\nrecord")
    add_box(ax, (8.65, 1.75), (1.25, 0.8), "Kit\nreplay\nfiles")

    add_arrow(ax, (2.0, 3.78), (2.35, 3.78))
    add_arrow(ax, (4.1, 3.78), (4.45, 3.78))
    add_arrow(ax, (6.2, 3.85), (6.7, 4.4))
    add_arrow(ax, (6.2, 3.55), (6.7, 2.98))
    add_arrow(ax, (5.32, 3.35), (5.32, 2.55))
    add_arrow(ax, (6.2, 2.15), (6.7, 2.9))
    add_arrow(ax, (8.25, 4.42), (8.65, 3.65))
    add_arrow(ax, (8.25, 2.98), (8.65, 3.55))
    add_arrow(ax, (9.28, 2.55), (9.28, 3.15))

    ax.text(
        0.55, 0.9,
        "The workflow verifies one selected alternative and stores the certificate family, domain and replay evidence.",
        fontsize=11,
        ha="left",
        va="center",
    )
    ax.text(
        0.55, 0.55,
        "A refusal by the linear family may trigger complete finite-image certification; it is not a domination verdict.",
        fontsize=11,
        ha="left",
        va="center",
    )

    fig.tight_layout(pad=0.1)
    fig.savefig(out_dir / "Fig1.png", dpi=300, bbox_inches="tight")
    eps_path = out_dir / "Fig1.eps"
    fig.savefig(eps_path, bbox_inches="tight")
    # Matplotlib writes a wall-clock EPS CreationDate. Normalise it so that
    # repeated runs are byte-stable apart from dependency-version changes.
    eps_text = eps_path.read_text(encoding="latin-1")
    eps_text = "\n".join(FIXED_EPS_DATE if line.startswith("%%CreationDate:") else line for line in eps_text.splitlines()) + "\n"
    eps_path.write_text(eps_text, encoding="latin-1")
    try:
        shown = out_dir.relative_to(root)
    except ValueError:
        shown = out_dir
    print(f"{shown / 'Fig1.png'} / {shown / 'Fig1.eps'} written")


if __name__ == "__main__":
    main()
