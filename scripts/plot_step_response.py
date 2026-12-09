"""Plot step-response figure: nginx, stress-ng, Open5GS."""

import csv
import json
import pathlib
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

HERE = pathlib.Path(__file__).parent
ROOT = HERE.parent
FIGURES = ROOT / "figures"

def read_csv(path):
    ts, ps = [], []
    with open(path) as f:
        reader = csv.DictReader(f)
        for row in reader:
            ts.append(float(row["relative_seconds"]))
            ps.append(float(row["power_watts"]))
    return ts, ps

t_nginx, p_nginx = read_csv(HERE / "step-response-nginx-power.csv")
t_stress, p_stress = read_csv(HERE / "step-response-stressng-power.csv")
t_5g, p_5g = read_csv(HERE / "step-response-open5gs-50-power.csv")

fig, (ax1, ax2, ax3) = plt.subplots(1, 3, figsize=(10.5, 2.8), sharey=False)

# --- nginx ---
ax1.plot(t_nginx, p_nginx, linewidth=0.7, color="black")
ax1.axvspan(0, 62, alpha=0.08, color="green")
ax1.axvspan(62, 122, alpha=0.08, color="red")
ax1.axvspan(122, max(t_nginx), alpha=0.08, color="green")
ax1.axvline(62, color="gray", linestyle="--", linewidth=0.6)
ax1.axvline(122, color="gray", linestyle="--", linewidth=0.6)
ax1.set_xlabel("Time (s)", fontsize=9)
ax1.set_ylabel("Package power (W)", fontsize=9)
ax1.set_title("nginx  (10 000 req/s)", fontsize=9)
ax1.set_ylim(7, 15)
ax1.tick_params(labelsize=8)

# --- stress-ng ---
ax2.plot(t_stress, p_stress, linewidth=0.7, color="black")
ax2.axvspan(0, 61, alpha=0.08, color="green")
ax2.axvspan(61, 120, alpha=0.08, color="red")
ax2.axvspan(120, max(t_stress), alpha=0.08, color="green")
ax2.axvline(61, color="gray", linestyle="--", linewidth=0.6)
ax2.axvline(120, color="gray", linestyle="--", linewidth=0.6)
ax2.set_xlabel("Time (s)", fontsize=9)
ax2.set_ylabel("Package power (W)", fontsize=9)
ax2.set_title("stress-ng  (100% CPU)", fontsize=9)
ax2.set_ylim(7, 45)
ax2.tick_params(labelsize=8)

# --- Open5GS ---
# Detect step edges from the power trace
p_5g_smooth = p_5g[:]
threshold = 1.5
step_up = None
step_down = None
for i in range(5, len(p_5g) - 1):
    if step_up is None and p_5g[i] - p_5g[i - 3] > threshold:
        step_up = t_5g[i - 1]
    elif step_up is not None and step_down is None and p_5g[i - 3] - p_5g[i] > threshold:
        step_down = t_5g[i - 1]
if step_up is None:
    step_up = 70
if step_down is None:
    step_down = 132

ax3.plot(t_5g, p_5g, linewidth=0.7, color="black")
ax3.axvspan(min(t_5g), step_up, alpha=0.08, color="green")
ax3.axvspan(step_up, step_down, alpha=0.08, color="red")
ax3.axvspan(step_down, max(t_5g), alpha=0.08, color="green")
ax3.axvline(step_up, color="gray", linestyle="--", linewidth=0.6)
ax3.axvline(step_down, color="gray", linestyle="--", linewidth=0.6)
ax3.set_xlabel("Time (s)", fontsize=9)
ax3.set_ylabel("Package power (W)", fontsize=9)
ax3.set_title("Open5GS  (50 reg/s)", fontsize=9)
ax3.set_ylim(7, 15)
ax3.tick_params(labelsize=8)

fig.tight_layout()
out = FIGURES / "step-response.png"
fig.savefig(out, bbox_inches="tight", dpi=300)
print(f"Saved to {out}")
