#!/usr/bin/env python3
"""Summary figure for the conclusion slide: what goes wrong without the protocol."""

import matplotlib.pyplot as plt
import matplotlib.ticker as ticker
import numpy as np

bars = [
    ("Undetected\ncounter reset",              6914,  "Per-level\nchecks"),
    ("Non-stationary\nlevel",                    78,  "Per-level\nchecks"),
    ("Wrong idle\nconvention",                   47,  "Measured\nlevels"),
    ("Missing CPU mode\n(softirq)",              21,  "Mode-presence\ncheck"),
    ("Interpolation instead\nof exact delta",     2,  "Exact counter\ndifference"),
]

labels    = [b[0] for b in bars]
values    = [b[1] for b in bars]
prevents  = [b[2] for b in bars]

fig, ax = plt.subplots(figsize=(10, 4.2))

colors = ["#d62728", "#d62728", "#e67e22", "#e67e22", "#f4c430"]
y_pos = np.arange(len(bars))

hbars = ax.barh(y_pos, values, color=colors, edgecolor="white", height=0.6)

for i, (val, prev) in enumerate(zip(values, prevents)):
    if val > 200:
        ax.text(val * 0.85, i, f"{val}%", ha="right", va="center",
                fontsize=12, fontweight="bold", color="white")
        ax.text(val * 1.15, i, f"← {prev}", ha="left", va="center",
                fontsize=10, color="#444444")
    else:
        ax.text(val * 1.3, i, f"{val}%   ← {prev}", ha="left", va="center",
                fontsize=10, color="#444444")

ax.set_yticks(y_pos)
ax.set_yticklabels(labels, fontsize=11)
ax.invert_yaxis()
ax.set_xscale("log")
ax.set_xlim(1, 50000)
ax.set_xlabel("Result distortion (%)", fontsize=12)
ax.xaxis.set_major_formatter(ticker.FuncFormatter(lambda x, _: f"{x:,.0f}%"))
ax.spines["top"].set_visible(False)
ax.spines["right"].set_visible(False)
ax.tick_params(axis="x", labelsize=10)

ax.set_title("What happens without the protocol?",
             fontsize=14, fontweight="bold", pad=12)

plt.tight_layout()
plt.savefig("/home/emondor/energy-attribution-cloud-methodology/figures/conclusion-summary.png",
            dpi=200, bbox_inches="tight", facecolor="white")
plt.close()
print("saved figures/conclusion-summary.png")
