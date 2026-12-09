"""Idle floor vs load-dependent energy — single stacked bar.

Shows that 8.8 W is the physical idle floor (a) and the rest is
load-dependent (b·λ), with annotations explaining what contributes
to each and what can reduce them.

Usage:
    python3 -I scripts/plot_idle_bar.py
"""

import pathlib
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.patches as mpatches

ROOT = pathlib.Path(__file__).parent.parent
FIGURES = ROOT / "figures"
FIGURES.mkdir(exist_ok=True)

COL_IDLE = "#d64a2a"
COL_LOAD = "#2a78d6"
COL_TEXT = "#333333"
COL_ANNOT = "#555555"

a = 8.8
peak = 35.04

fig, ax = plt.subplots(figsize=(9, 3))

bar_y = 0
bar_h = 0.6

# Idle bar
ax.barh(bar_y, a, height=bar_h, color=COL_IDLE, alpha=0.85, edgecolor="white", linewidth=1.5)
# Load-dependent bar
ax.barh(bar_y, peak - a, left=a, height=bar_h, color=COL_LOAD, alpha=0.85, edgecolor="white", linewidth=1.5)

# Labels inside bars
ax.text(a / 2, bar_y, f"a = {a} W", ha="center", va="center",
        fontsize=12, fontweight="bold", color="white")
ax.text(a + (peak - a) / 2, bar_y, f"b · λ  (up to {peak - a:.1f} W)",
        ha="center", va="center", fontsize=12, fontweight="bold", color="white")

# Bottom annotations
ax.annotate("Idle floor\nLeakage current, DRAM refresh,\nuncore, background processes",
            xy=(a / 2, bar_y - bar_h / 2), fontsize=8.5, color=COL_ANNOT,
            ha="center", va="top",
            xytext=(a / 2, bar_y - bar_h / 2 - 0.12))

ax.annotate("Load-dependent\nReducible with C-state management,\nCPU pinning, frequency scaling",
            xy=(a + (peak - a) / 2, bar_y - bar_h / 2), fontsize=8.5, color=COL_ANNOT,
            ha="center", va="top",
            xytext=(a + (peak - a) / 2, bar_y - bar_h / 2 - 0.12))

# Scale markers
for val, label in [(0, "0 W"), (a, f"{a} W"), (peak, f"{peak} W")]:
    ax.plot(val, bar_y - bar_h / 2 - 0.02, marker="|", color=COL_TEXT, markersize=8)
    ax.text(val, bar_y - bar_h / 2 - 0.08, label, ha="center", va="top",
            fontsize=8, color=COL_TEXT)

# Top annotation — the punchline
ax.text(peak / 2, bar_y + bar_h / 2 + 0.2,
        "Physical limit: idle power is never zero.  System-level answer: scale-to-zero → 0 W",
        ha="center", va="bottom", fontsize=9.5, color=COL_TEXT, style="italic")

# Formatting
ax.set_xlim(-1, peak + 2)
ax.set_ylim(-1.2, 0.9)
ax.axis("off")

out = FIGURES / "idle-floor-bar.png"
fig.savefig(out, bbox_inches="tight", dpi=300, facecolor="white")
print(f"Saved {out}")
