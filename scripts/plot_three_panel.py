"""Three-panel figure: CPU, C-states, and energy vs load for stress-ng.

One shared x-axis (lambda), one vertical breakpoint line at 60%.
Panel 1: CPU busy cores (linear throughout).
Panel 2: C-state composition (stacked — the C3 bulge at 60-70%).
Panel 3: Package power (piecewise break at 60%).

Usage:
    python3 -I scripts/plot_three_panel.py
"""

import pathlib
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

ROOT = pathlib.Path(__file__).parent.parent
FIGURES = ROOT / "figures"
FIGURES.mkdir(exist_ok=True)

# ── Data from the C-state analysis (Table 6.4 in the paper) ──
lambdas    = [  0,    10,    20,    30,    40,    50,    60,    70,    80,    90,   100]
power_w    = [8.80, 10.99, 11.93, 12.55, 12.99, 13.41, 19.71, 31.66, 33.26, 34.25, 35.04]
busy_cores = [0.123, 1.344, 2.556, 3.740, 4.944, 6.125, 7.296, 8.508, 9.494, 10.887, 12.056]
c6_pct     = [99.3, 99.3, 99.1, 98.9, 98.7, 98.5, 89.5, 55.0, 61.7, 76.1, 98.1]
c3_pct     = [ 0.1,  0.2,  0.3,  0.4,  0.5,  0.7,  9.2, 42.6, 34.2,  8.3,  0.5]
c1c1e_pct  = [ 0.6,  0.6,  0.6,  0.7,  0.8,  0.9,  1.3,  2.4,  4.1, 15.6,  1.4]

BREAKPOINT = 60

# ── Colors ──
COL_CPU    = "#2a78d6"
COL_POWER  = "#2a78d6"
COL_C6     = "#2ca02c"
COL_C3     = "#e8850c"
COL_C1     = "#d62728"
COL_BREAK  = "#888888"
COL_GRID   = "#e0e0e0"
COL_TEXT   = "#333333"

fig, axes = plt.subplots(3, 1, figsize=(7, 7.5), sharex=True,
                         gridspec_kw={"hspace": 0.12})

lam = np.array(lambdas)

# ── Panel 1: CPU busy cores ──
ax1 = axes[0]
ax1.plot(lam, busy_cores, "-o", color=COL_CPU, linewidth=1.8,
         markersize=5, markeredgecolor="white", markeredgewidth=0.8, zorder=3)
ax1.set_ylabel("Busy cores", fontsize=10, color=COL_TEXT)
ax1.set_title("stress-ng: CPU time, C-state composition, and package power",
              fontsize=11, fontweight="bold", color=COL_TEXT, pad=10)
ax1.axvline(BREAKPOINT, color=COL_BREAK, linestyle="--", linewidth=1, alpha=0.7)
ax1.text(BREAKPOINT + 1.5, max(busy_cores) * 0.55, "linear throughout",
         fontsize=8, color=COL_TEXT, style="italic")
ax1.set_ylim(bottom=0)

# ── Panel 2: C-state stacked area ──
ax2 = axes[1]
ax2.stackplot(lam, c6_pct, c3_pct, c1c1e_pct,
              colors=[COL_C6, COL_C3, COL_C1], alpha=0.85,
              labels=["C6 (deepest)", "C3", "C1 + C1E (shallowest)"])
ax2.axvline(BREAKPOINT, color=COL_BREAK, linestyle="--", linewidth=1, alpha=0.7)
ax2.set_ylabel("Idle-time share (%)", fontsize=10, color=COL_TEXT)
ax2.set_ylim(0, 100)
ax2.legend(fontsize=8, loc="lower left", framealpha=0.9, edgecolor="none")
ax2.annotate("C3 bulge:\nidle periods\ntoo short for C6",
             xy=(70, 55), fontsize=7.5, color=COL_TEXT, style="italic",
             ha="center",
             arrowprops=dict(arrowstyle="->", color=COL_TEXT, lw=0.8),
             xytext=(85, 35))

# ── Panel 3: Package power ──
ax3 = axes[2]
ax3.plot(lam, power_w, "-o", color=COL_POWER, linewidth=1.8,
         markersize=5, markeredgecolor="white", markeredgewidth=0.8, zorder=3)
ax3.axvline(BREAKPOINT, color=COL_BREAK, linestyle="--", linewidth=1, alpha=0.7)
ax3.set_ylabel("Package power (W)", fontsize=10, color=COL_TEXT)
ax3.set_xlabel("λ (% CPU)", fontsize=10, color=COL_TEXT)

ax3.annotate("b = 0.138 W/%", xy=(30, 12.0), fontsize=8, color=COL_TEXT,
             style="italic", ha="center",
             xytext=(25, 18), arrowprops=dict(arrowstyle="->", color=COL_TEXT, lw=0.8))
ax3.annotate("b = 0.111 W/%", xy=(85, 34.0), fontsize=8, color=COL_TEXT,
             style="italic", ha="center",
             xytext=(85, 25), arrowprops=dict(arrowstyle="->", color=COL_TEXT, lw=0.8))
ax3.set_ylim(bottom=0)

# ── Shared formatting ──
for ax in axes:
    ax.grid(axis="y", color=COL_GRID, linewidth=0.5, zorder=0)
    ax.tick_params(labelsize=9, colors=COL_TEXT)
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)
    ax.spines["left"].set_color(COL_GRID)
    ax.spines["bottom"].set_color(COL_GRID)
    ax.set_xlim(-2, 105)

ax3.set_xticks(lambdas)
ax3.set_xticklabels([f"{l}%" for l in lambdas])

out = FIGURES / "three-panel-stressng.png"
fig.savefig(out, bbox_inches="tight", dpi=300, facecolor="white")
print(f"Saved {out}")
