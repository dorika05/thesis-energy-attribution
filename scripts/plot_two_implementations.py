"""Two implementations, same hardware: different b, shared a.

Shows that the ladder separates software efficiency (b) from
the hardware idle floor (a). A single measurement point cannot.

Usage:
    python3 -I scripts/plot_two_implementations.py
"""

import pathlib
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

ROOT = pathlib.Path(__file__).parent.parent
FIGURES = ROOT / "figures"
FIGURES.mkdir(exist_ok=True)

# ── Hypothetical data ──
a = 8.8          # shared idle floor (W)
b_A = 0.00035    # efficient implementation
b_B = 0.00060    # less efficient implementation

lam = np.linspace(0, 10000, 200)
E_A = a + b_A * lam
E_B = a + b_B * lam

# Measured points (13 levels: 3 idle + 10 load)
lam_pts = np.array([0, 0, 0, 1000, 2000, 3000, 4000, 5000, 6000, 7000, 8000, 9000, 10000])
np.random.seed(42)
noise = 0.08
E_A_pts = a + b_A * lam_pts + np.random.normal(0, noise, len(lam_pts))
E_B_pts = a + b_B * lam_pts + np.random.normal(0, noise, len(lam_pts))

# ── Colors ──
COL_A = "#2a78d6"
COL_B = "#d64a2a"
COL_GRID = "#e0e0e0"
COL_TEXT = "#333333"
COL_ANNOT = "#555555"

fig, ax = plt.subplots(figsize=(7, 4.5))

# Fitted lines
ax.plot(lam, E_A, "-", color=COL_A, linewidth=1.8, label=f"Implementation A  (b = {b_A*1000:.2f} mW/req)")
ax.plot(lam, E_B, "-", color=COL_B, linewidth=1.8, label=f"Implementation B  (b = {b_B*1000:.2f} mW/req)")

# Measured points
idle_mask = lam_pts == 0
ax.scatter(lam_pts[~idle_mask], E_A_pts[~idle_mask], color=COL_A, s=30, zorder=3,
           edgecolors="white", linewidths=0.6)
ax.scatter(lam_pts[~idle_mask], E_B_pts[~idle_mask], color=COL_B, s=30, zorder=3,
           edgecolors="white", linewidths=0.6)
ax.scatter(lam_pts[idle_mask], E_A_pts[idle_mask], color=COL_A, s=40, zorder=3,
           marker="s", edgecolors="white", linewidths=0.6)
ax.scatter(lam_pts[idle_mask], E_B_pts[idle_mask], color=COL_B, s=40, zorder=3,
           marker="s", edgecolors="white", linewidths=0.6)

# Annotate shared a
ax.annotate("a = 8.8 W\n(same hardware, same idle floor)",
            xy=(200, a), fontsize=8.5, color=COL_ANNOT, style="italic",
            ha="left", va="top",
            xytext=(1500, a - 0.6),
            arrowprops=dict(arrowstyle="->", color=COL_ANNOT, lw=0.8))

# Annotate the gap at high lambda
lam_annot = 8500
gap_y_A = a + b_A * lam_annot
gap_y_B = a + b_B * lam_annot
mid_y = (gap_y_A + gap_y_B) / 2
ax.annotate("", xy=(lam_annot, gap_y_A + 0.05), xytext=(lam_annot, gap_y_B - 0.05),
            arrowprops=dict(arrowstyle="<->", color=COL_ANNOT, lw=1.2))
ax.text(lam_annot + 200, mid_y, "software\nefficiency\n(Δb)",
        fontsize=8.5, color=COL_ANNOT, style="italic", va="center")

# Single-point ambiguity
lam_single = 5000
y_single_A = a + b_A * lam_single
y_single_B = a + b_B * lam_single
ax.plot([lam_single, lam_single], [y_single_A - 0.15, y_single_B + 0.15],
        color=COL_ANNOT, linewidth=0.8, linestyle=":", alpha=0.6)
ax.text(lam_single - 400, y_single_B + 0.35,
        "single point:\na or b different?",
        fontsize=7.5, color=COL_ANNOT, style="italic", ha="center")

# Formatting
ax.set_xlabel("λ (req/s)", fontsize=10, color=COL_TEXT)
ax.set_ylabel("Package power (W)", fontsize=10, color=COL_TEXT)
ax.set_title("Same hardware, two implementations → different slopes",
             fontsize=11, fontweight="bold", color=COL_TEXT, pad=10)
ax.legend(fontsize=9, loc="upper left", framealpha=0.9, edgecolor="none")
ax.grid(axis="y", color=COL_GRID, linewidth=0.5, zorder=0)
ax.spines["top"].set_visible(False)
ax.spines["right"].set_visible(False)
ax.spines["left"].set_color(COL_GRID)
ax.spines["bottom"].set_color(COL_GRID)
ax.tick_params(labelsize=9, colors=COL_TEXT)
ax.set_ylim(bottom=7.5)
ax.set_xlim(-200, 10800)

out = FIGURES / "two-implementations.png"
fig.savefig(out, bbox_inches="tight", dpi=300, facecolor="white")
print(f"Saved {out}")
