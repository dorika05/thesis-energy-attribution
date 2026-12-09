#!/usr/bin/env python3
"""Bar chart for the fault injection slide: error if missed, by fault and campaign."""

import matplotlib.pyplot as plt
import matplotlib.ticker as ticker
import numpy as np

faults = [
    "Absent softirq\nmode",
    "Counter reset\nat midpoint",
    "Non-stationary\nsplice",
]

nginx_vals   = [20.8, 6914, 10.3]
stressng_vals = [0.0,  6740, 77.9]

# Replace 0.0 with a tiny value for log scale (will be labeled as 0.0%)
stressng_plot = [max(v, 0.3) for v in stressng_vals]
nginx_plot    = [max(v, 0.3) for v in nginx_vals]

y = np.arange(len(faults))
bar_h = 0.35

fig, ax = plt.subplots(figsize=(10, 3.8))

c_nginx = "#2563eb"
c_stress = "#e45a3b"

bars1 = ax.barh(y - bar_h/2, nginx_plot,   bar_h, label="nginx", color=c_nginx, edgecolor="white", linewidth=0.5)
bars2 = ax.barh(y + bar_h/2, stressng_plot, bar_h, label="stress-ng", color=c_stress, edgecolor="white", linewidth=0.5)

for i, (nv, sv) in enumerate(zip(nginx_vals, stressng_vals)):
    nv_str = f"{nv:.1f}%" if nv < 100 else f"{nv:.0f}%"
    sv_str = f"{sv:.1f}%" if sv < 100 else f"{sv:.0f}%"

    nx = nginx_plot[i]
    sx = stressng_plot[i]

    ax.text(nx * 1.25, i - bar_h/2, nv_str, ha="left", va="center",
            fontsize=10, fontweight="bold", color=c_nginx)
    if sv == 0.0:
        ax.text(sx * 1.25, i + bar_h/2, "0.0%", ha="left", va="center",
                fontsize=10, fontweight="bold", color=c_stress)
    else:
        ax.text(sx * 1.25, i + bar_h/2, sv_str, ha="left", va="center",
                fontsize=10, fontweight="bold", color=c_stress)

ax.set_yticks(y)
ax.set_yticklabels(faults, fontsize=11)
ax.invert_yaxis()
ax.set_xscale("log")
ax.set_xlim(0.2, 50000)
ax.set_xlabel("Error if missed (%)", fontsize=12)
ax.xaxis.set_major_formatter(ticker.FuncFormatter(lambda x, _: f"{x:g}%"))

ax.spines["top"].set_visible(False)
ax.spines["right"].set_visible(False)
ax.tick_params(axis="x", labelsize=10)

ax.legend(fontsize=11, loc="lower right", framealpha=0.9)

ax.set_title("Fault injection: error magnitude without protocol checks",
             fontsize=13, fontweight="bold", pad=10)

plt.tight_layout()
plt.savefig("/home/emondor/energy-attribution-cloud-methodology/figures/fault-injection.png",
            dpi=200, bbox_inches="tight", facecolor="white")
plt.close()
print("saved figures/fault-injection.png")
