#!/usr/bin/env python3
"""
Run a step-response test and derive t_s (settle) and t_d (drain) from
the RAPL energy time series on the target node.

Three phases: idle → load → drain. After the test, queries Prometheus
for RAPL counters and computes instantaneous power.

Usage:
    python3 -I run_step_response.py --node node3 --rate 20 \
        --gen-cmd 'kubectl exec -n open5gs sweep-runner -- python3 /tools/reg_generator.py {rate} {duration} 0 1.0 0.5' \
        --out scripts/step-response-open5gs
"""

import argparse
import csv
import json
import os
import shlex
import subprocess
import sys
import time

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "tools"))
import promsamples


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--node", required=True)
    ap.add_argument("--rate", type=int, required=True, help="offered load rate")
    ap.add_argument("--idle", type=float, default=300, help="idle phase (s)")
    ap.add_argument("--load", type=float, default=300, help="load phase (s)")
    ap.add_argument("--drain", type=float, default=300, help="drain phase (s)")
    ap.add_argument("--url", default=promsamples.DEFAULT_URL)
    ap.add_argument("--gen-cmd", required=True,
                    help="generator command; {rate} and {duration} are substituted")
    ap.add_argument("--out", required=True, help="output prefix (writes -power.csv, -meta.json)")
    ap.add_argument("--rapl-domains", default="package-0,dram",
                    help="comma-separated RAPL name labels (default: package-0,dram)")
    args = ap.parse_args()

    domains = [d.strip() for d in args.rapl_domains.split(",")]
    total = args.idle + args.load + args.drain
    print(f"Step response: {args.idle:.0f}s idle -> {args.load:.0f}s load @ {args.rate} -> {args.drain:.0f}s drain")
    print(f"Total: {total:.0f}s ({total/60:.1f} min)")
    print(f"Node: {args.node}, RAPL domains: {domains}")

    domain_re = "|".join(domains)
    selector = f'hardware_rapl_energy_joules_total{{node="{args.node}",name=~"{domain_re}"}}'
    try:
        res = promsamples.instant(selector, url=args.url)["result"]
        if not res:
            print(f"ERROR: no RAPL series for {selector}", file=sys.stderr)
            return 1
        print(f"Preflight: {len(res)} RAPL series found")
    except Exception as e:
        print(f"ERROR: cannot reach Prometheus at {args.url}: {e}", file=sys.stderr)
        return 1

    # Phase 1: idle
    t_start = time.time()
    print(f"\n[1/3] Idle phase: {args.idle:.0f}s starting at {time.strftime('%H:%M:%S')}")
    sys.stdout.flush()
    time.sleep(args.idle)

    # Phase 2: load
    t_load_start = time.time()
    gen_duration = int(args.load)
    cmd = args.gen_cmd.format(rate=args.rate, duration=gen_duration)
    print(f"\n[2/3] Load phase: {args.load:.0f}s at rate={args.rate} starting at {time.strftime('%H:%M:%S')}")
    print(f"  cmd: {cmd}")
    sys.stdout.flush()
    proc = subprocess.Popen(shlex.split(cmd), stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    try:
        stdout, _ = proc.communicate(timeout=args.load + 120)
        gen_output = stdout.decode() if stdout else ""
        print(f"  generator finished (rc={proc.returncode})")
        for line in gen_output.strip().split("\n"):
            if line.strip():
                print(f"  gen: {line}")
    except subprocess.TimeoutExpired:
        proc.terminate()
        proc.wait(timeout=10)
        gen_output = ""
        print("  generator terminated (timeout)")
    sys.stdout.flush()
    t_load_end = time.time()

    # Phase 3: drain
    t_drain_start = time.time()
    print(f"\n[3/3] Drain phase: {args.drain:.0f}s starting at {time.strftime('%H:%M:%S')}")
    sys.stdout.flush()
    time.sleep(args.drain)
    t_end = time.time()

    print(f"\nTest complete at {time.strftime('%H:%M:%S')}. Querying Prometheus...")
    sys.stdout.flush()

    margin = 30
    data = promsamples.samples(selector, t_start - margin, t_end + margin, url=args.url)
    if not data:
        print("ERROR: no RAPL samples returned", file=sys.stderr)
        return 1

    # Compute power per domain
    all_rows = []
    for series_key, series in data.items():
        labels = series["labels"]
        domain_name = labels.get("name", "unknown")
        points = series["points"]
        print(f"  {domain_name}: {len(points)} samples")

        for i in range(len(points) - 1):
            ts0, val0 = points[i]
            ts1, val1 = points[i + 1]
            dt = ts1 - ts0
            if dt <= 0:
                continue
            dE = float(val1) - float(val0)
            if dE < 0:
                print(f"  WARNING: counter wrap in {domain_name} at t={ts1:.1f}, skipping")
                continue
            power = dE / dt
            t_mid = (ts0 + ts1) / 2
            t_rel = t_mid - t_start

            if t_mid < t_load_start:
                phase = "idle"
            elif t_mid < t_load_end:
                phase = "load"
            else:
                phase = "drain"

            all_rows.append({
                "relative_s": round(t_rel, 3),
                "timestamp": round(t_mid, 3),
                "domain": domain_name,
                "power_w": round(power, 3),
                "phase": phase,
            })

    all_rows.sort(key=lambda r: (r["domain"], r["relative_s"]))

    csv_path = args.out + "-power.csv"
    with open(csv_path, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=["relative_s", "timestamp", "domain", "power_w", "phase"])
        w.writeheader()
        w.writerows(all_rows)
    print(f"\nWrote {csv_path} ({len(all_rows)} rows)")

    # Analyse per domain
    meta = {
        "node": args.node,
        "rapl_domains": domains,
        "rate": args.rate,
        "phases": {
            "idle": {"start": t_start, "end": t_load_start, "duration_s": round(t_load_start - t_start, 1)},
            "load": {"start": t_load_start, "end": t_load_end, "duration_s": round(t_load_end - t_load_start, 1)},
            "drain": {"start": t_drain_start, "end": t_end, "duration_s": round(t_end - t_drain_start, 1)},
        },
        "generator_cmd": cmd,
        "analysis": {},
    }

    for domain_name in domains:
        drows = [r for r in all_rows if r["domain"] == domain_name]
        idle = [r for r in drows if r["phase"] == "idle"]
        load = [r for r in drows if r["phase"] == "load"]
        drain = [r for r in drows if r["phase"] == "drain"]

        if not idle or not load:
            print(f"\n{domain_name}: insufficient data for analysis")
            continue

        idle_power = sum(r["power_w"] for r in idle[-10:]) / min(10, len(idle))
        stable_start = len(load) // 3
        loaded_power = sum(r["power_w"] for r in load[stable_start:]) / max(1, len(load) - stable_start)
        step_size = loaded_power - idle_power

        print(f"\n=== {domain_name} ===")
        print(f"Idle power:   {idle_power:.2f} W")
        print(f"Loaded power: {loaded_power:.2f} W")
        print(f"Step size:    {step_size:.2f} W")

        if step_size <= 0:
            print("  Step size <= 0, skipping rise/decay analysis")
            meta["analysis"][domain_name] = {
                "idle_power_w": round(idle_power, 3),
                "loaded_power_w": round(loaded_power, 3),
                "step_size_w": round(step_size, 3),
            }
            continue

        target_95 = idle_power + 0.95 * step_size
        t_s_95 = None
        for r in load:
            if r["power_w"] >= target_95:
                t_s_95 = r["relative_s"] - (t_load_start - t_start)
                break
        if t_s_95 is not None:
            print(f"t_s (95% rise): {t_s_95:.1f} s")
        else:
            print("t_s: did not reach 95% of loaded power")

        target_5 = idle_power + 0.05 * step_size
        t_d_5 = None
        drain_start_rel = t_drain_start - t_start
        if drain:
            for r in drain:
                if r["power_w"] <= target_5:
                    t_d_5 = r["relative_s"] - drain_start_rel
                    break
            if t_d_5 is not None:
                print(f"t_d (5% decay): {t_d_5:.1f} s")
            else:
                print("t_d: did not reach within 5% of idle")

            print("Decay profile:")
            for check_s in [10, 20, 30, 60, 90, 120]:
                target_t = drain_start_rel + check_s
                closest = min(drain, key=lambda r: abs(r["relative_s"] - target_t), default=None)
                if closest and abs(closest["relative_s"] - target_t) < 15:
                    residual = (closest["power_w"] - idle_power) / step_size * 100
                    print(f"  t+{check_s:3d}s: {closest['power_w']:.2f} W ({residual:.1f}% residual)")

        meta["analysis"][domain_name] = {
            "idle_power_w": round(idle_power, 3),
            "loaded_power_w": round(loaded_power, 3),
            "step_size_w": round(step_size, 3),
            "t_s_95_s": round(t_s_95, 1) if t_s_95 is not None else None,
            "t_d_5_s": round(t_d_5, 1) if t_d_5 is not None else None,
        }

    json_path = args.out + "-meta.json"
    with open(json_path, "w") as f:
        json.dump(meta, f, indent=2)
    print(f"\nWrote {json_path}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
