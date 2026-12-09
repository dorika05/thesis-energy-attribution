"""Per-NF energy attribution using proportional CPU-time model.

Usage:
    python3 -I scripts/analyse_nf_attribution.py data/session-12

Attributes node-level RAPL energy to individual Open5GS NFs
proportionally to their cAdvisor cpu_seconds per level.

Generates:
    figures/nf-attribution-stacked.png  — stacked area of per-NF energy vs λ
    figures/nf-attribution-bar.png      — stacked bar per level
    data/session-12/nf-attribution.csv  — per-level, per-NF breakdown
"""

import argparse
import csv
import json
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).parent))

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

from analyse_levels import load_levels, load_samples, snap_edges, unwrap_energy, CADENCE_S

ROOT = pathlib.Path(__file__).parent.parent
FIGURES = ROOT / "figures"
FIGURES.mkdir(exist_ok=True)

NF_CONTAINERS = [
    "open5gs-amf",
    "open5gs-ausf",
    "open5gs-bsf",
    "open5gs-nrf",
    "open5gs-nssf",
    "open5gs-pcf",
    "open5gs-smf",
    "open5gs-udm",
    "open5gs-udr",
]

SHORT_NAMES = {
    "open5gs-amf": "AMF",
    "open5gs-ausf": "AUSF",
    "open5gs-bsf": "BSF",
    "open5gs-nrf": "NRF",
    "open5gs-nssf": "NSSF",
    "open5gs-pcf": "PCF",
    "open5gs-smf": "SMF",
    "open5gs-udm": "UDM",
    "open5gs-udr": "UDR",
}


def get_container_cpu(all_samples, container_name, t_start, t_end):
    margin = 2 * CADENCE_S
    samples = [
        r for r in all_samples
        if r["metric"] == "container_cpu_usage_seconds_total"
        and r["_labels"].get("container") == container_name
        and t_start - margin <= r["timestamp"] <= t_end + margin
    ]
    samples.sort(key=lambda r: r["timestamp"])
    if len(samples) < 2:
        return 0.0

    in_window = [s for s in samples if t_start <= s["timestamp"] <= t_end]
    if len(in_window) < 2:
        first = min(samples, key=lambda s: abs(s["timestamp"] - t_start))
        last = min(samples, key=lambda s: abs(s["timestamp"] - t_end))
        if first is last:
            return 0.0
    else:
        first = in_window[0]
        last = in_window[-1]

    dt = last["timestamp"] - first["timestamp"]
    if dt <= 0:
        return 0.0
    return (last["value"] - first["value"])


def get_node_power(all_samples, t_start, t_end):
    margin = 2 * CADENCE_S
    pkg_samples = [
        r for r in all_samples
        if r["metric"] == "hardware_rapl_energy_joules_total"
        and r["_labels"].get("name") == "package-0"
        and t_start - margin <= r["timestamp"] <= t_end + margin
    ]
    pkg_samples.sort(key=lambda r: r["timestamp"])
    first, last = snap_edges(pkg_samples, t_start, t_end)
    if not first or not last or first is last:
        return 0.0, 0.0
    in_interval = [s for s in pkg_samples
                   if first["timestamp"] <= s["timestamp"] <= last["timestamp"]]
    unwrapped, _ = unwrap_energy(in_interval)
    if len(unwrapped) < 2:
        return 0.0, 0.0
    energy_j = unwrapped[-1] - unwrapped[0]
    elapsed = last["timestamp"] - first["timestamp"]
    return energy_j, elapsed


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("directory", help="campaign directory (e.g. data/session-12)")
    ap.add_argument("--tag", default=None, help="tag for output filenames (e.g. 50k, 10k)")
    args = ap.parse_args()
    tag = f"-{args.tag}" if args.tag else ""

    directory = pathlib.Path(args.directory)
    levels = load_levels(directory / "levels.jsonl")

    print(f"Loading samples from {directory}...")
    all_samples = load_samples(directory)

    results = []

    print(f"\n{'Lvl':>3s} {'λ':>5s} {'eff_λ':>6s} {'kind':>12s} {'P(W)':>7s} "
          + "  ".join(f"{SHORT_NAMES[c]:>5s}" for c in NF_CONTAINERS)
          + f"  {'Σ NF':>6s} {'other':>6s}")
    print("-" * (55 + 7 * len(NF_CONTAINERS)))

    for i, level in enumerate(levels):
        lam = level["lambda"]
        eff_lam = level.get("effective_lambda", lam)
        kind = level["kind"]
        t_start = level["t_m_start"]
        t_end = level["t_m_end"]

        energy_j, elapsed = get_node_power(all_samples, t_start, t_end)
        if elapsed <= 0:
            continue
        power_w = energy_j / elapsed

        nf_cpu = {}
        total_nf_cpu = 0.0
        for c in NF_CONTAINERS:
            cpu_s = get_container_cpu(all_samples, c, t_start, t_end)
            nf_cpu[c] = cpu_s
            total_nf_cpu += cpu_s

        node_cpu_busy = 0.0
        for r in all_samples:
            if (r["metric"] == "hardware_cpu_seconds_total"
                    and r["_labels"].get("mode") in ("user", "nice", "system", "irq", "softirq", "steal")
                    and t_start <= r["timestamp"] <= t_end):
                pass
        busy_modes = ("user", "nice", "system", "irq", "softirq", "steal")
        mode_first = {}
        mode_last = {}
        for r in all_samples:
            if (r["metric"] == "hardware_cpu_seconds_total"
                    and r["_labels"].get("mode") in busy_modes
                    and t_start - CADENCE_S <= r["timestamp"] <= t_end + CADENCE_S):
                mode = r["_labels"]["mode"]
                if mode not in mode_first or r["timestamp"] < mode_first[mode]["timestamp"]:
                    mode_first[mode] = r
                if mode not in mode_last or r["timestamp"] > mode_last[mode]["timestamp"]:
                    mode_last[mode] = r
        node_cpu_busy = sum(
            mode_last[m]["value"] - mode_first[m]["value"]
            for m in busy_modes if m in mode_first and m in mode_last
        )

        nf_energy = {}
        other_energy_j = energy_j
        for c in NF_CONTAINERS:
            if node_cpu_busy > 0:
                share = nf_cpu[c] / node_cpu_busy
            else:
                share = 0.0
            e = share * energy_j
            nf_energy[c] = e
            other_energy_j -= e

        row = {
            "position": i,
            "lambda": lam,
            "effective_lambda": eff_lam,
            "kind": kind,
            "power_w": round(power_w, 4),
            "energy_j": round(energy_j, 2),
            "elapsed_s": round(elapsed, 1),
            "node_cpu_busy_s": round(node_cpu_busy, 4),
            "total_nf_cpu_s": round(total_nf_cpu, 4),
        }
        for c in NF_CONTAINERS:
            sn = SHORT_NAMES[c].lower()
            row[f"cpu_{sn}_s"] = round(nf_cpu[c], 4)
            row[f"energy_{sn}_j"] = round(nf_energy[c], 2)
            row[f"power_{sn}_w"] = round(nf_energy[c] / elapsed, 4) if elapsed > 0 else 0.0

        row["energy_other_j"] = round(other_energy_j, 2)
        row["power_other_w"] = round(other_energy_j / elapsed, 4) if elapsed > 0 else 0.0
        results.append(row)

        nf_pows = "  ".join(f"{nf_energy[c]/elapsed:5.3f}" for c in NF_CONTAINERS)
        sum_nf = sum(nf_energy[c] for c in NF_CONTAINERS) / elapsed
        other_pw = other_energy_j / elapsed
        print(f"{i:3d} {lam:5.0f} {eff_lam:6.1f} {kind:>12s} {power_w:7.3f} "
              f"{nf_pows}  {sum_nf:6.3f} {other_pw:6.3f}")

    # Write CSV
    if not results:
        print("No results")
        return

    out_csv = directory / f"nf-attribution{tag}.csv"
    fieldnames = list(results[0].keys())
    with open(out_csv, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=fieldnames)
        w.writeheader()
        w.writerows(results)
    print(f"\nWrote {out_csv}")

    # --- Plots ---
    load_rows = [r for r in results if r["kind"] == "load"]
    idle_rows = [r for r in results if r["kind"] == "active-idle"]
    load_rows.sort(key=lambda r: r["effective_lambda"])

    lambdas = [r["effective_lambda"] for r in load_rows]
    elapsed_vals = [r["elapsed_s"] for r in load_rows]

    # Stacked area: per-NF power vs lambda
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(10, 4))

    colors = ["orange", "indianred", "palegreen", "olive", "lightseagreen",
              "cadetblue", "slategray", "darkorchid", "palevioletred"]

    nf_powers = {}
    for c in NF_CONTAINERS:
        sn = SHORT_NAMES[c].lower()
        nf_powers[c] = [r[f"power_{sn}_w"] for r in load_rows]

    stacks = [nf_powers[c] for c in NF_CONTAINERS]
    labels = [SHORT_NAMES[c] for c in NF_CONTAINERS]

    ax1.stackplot(lambdas, *stacks, labels=labels, colors=colors, alpha=0.85)
    other_powers = [r["power_other_w"] for r in load_rows]
    bottom = [sum(nf_powers[c][i] for c in NF_CONTAINERS) for i in range(len(lambdas))]
    ax1.fill_between(lambdas, bottom, [b + o for b, o in zip(bottom, other_powers)],
                     color="dodgerblue", alpha=0.85, edgecolor="none", label="Other")
    ax1.set_xlabel("Effective rate (reg/s)", fontsize=9)
    ax1.set_ylabel("Attributed power (W)", fontsize=9)
    ax1.set_title("Per-NF energy attribution", fontsize=9)
    ax1.tick_params(labelsize=8)
    handles, lbls = ax1.get_legend_handles_labels()
    ax1.legend(handles[::-1], lbls[::-1], fontsize=6, loc="upper left", ncol=2)

    # Bar chart: CPU fraction at highest load level
    peak = load_rows[-1]
    peak_lam = peak["effective_lambda"]
    nf_cpu_fracs = []
    for c in NF_CONTAINERS:
        sn = SHORT_NAMES[c].lower()
        nf_cpu_fracs.append(peak[f"cpu_{sn}_s"])
    total_cpu = peak["node_cpu_busy_s"]
    fracs = [c / total_cpu * 100 if total_cpu > 0 else 0 for c in nf_cpu_fracs]
    other_frac = 100 - sum(fracs)

    bar_labels = [SHORT_NAMES[c] for c in NF_CONTAINERS] + ["Other"]
    bar_vals = fracs + [other_frac]
    bar_colors = colors + ["dodgerblue"]

    bars = ax2.barh(bar_labels[::-1], bar_vals[::-1], color=bar_colors[::-1], alpha=0.85)
    ax2.set_xlabel("CPU share (%)", fontsize=9)
    ax2.set_title(f"CPU breakdown at λ={peak_lam:.0f} reg/s", fontsize=9)
    ax2.tick_params(labelsize=8)
    for bar, val in zip(bars, bar_vals[::-1]):
        if val >= 2:
            ax2.text(bar.get_width() - 0.5, bar.get_y() + bar.get_height() / 2,
                     f"{val:.1f}%", ha="right", va="center", fontsize=7, color="white",
                     fontweight="bold")

    fig.tight_layout()
    out_fig = FIGURES / f"nf-attribution{tag}.png"
    fig.savefig(out_fig, bbox_inches="tight", dpi=300)
    print(f"Saved {out_fig}")

    # Print summary at peak load
    print(f"\n=== Attribution at peak load (λ={peak_lam:.0f} reg/s) ===")
    print(f"{'NF':>6s}  {'CPU (s)':>8s}  {'CPU %':>6s}  {'Power (W)':>10s}  {'Energy share':>12s}")
    print("-" * 50)
    for c in NF_CONTAINERS:
        sn = SHORT_NAMES[c].lower()
        cpu = peak[f"cpu_{sn}_s"]
        pwr = peak[f"power_{sn}_w"]
        pct = cpu / total_cpu * 100 if total_cpu > 0 else 0
        e_pct = pwr / peak["power_w"] * 100 if peak["power_w"] > 0 else 0
        print(f"{SHORT_NAMES[c]:>6s}  {cpu:8.2f}  {pct:5.1f}%  {pwr:10.4f}  {e_pct:10.1f}%")
    print(f"{'Other':>6s}  {total_cpu - peak['total_nf_cpu_s']:8.2f}  {other_frac:5.1f}%  "
          f"{peak['power_other_w']:10.4f}  {peak['power_other_w']/peak['power_w']*100:10.1f}%")
    print(f"{'Total':>6s}  {total_cpu:8.2f}  100.0%  {peak['power_w']:10.4f}  100.0%")


if __name__ == "__main__":
    main()
