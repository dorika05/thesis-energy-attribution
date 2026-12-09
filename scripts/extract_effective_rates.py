#!/usr/bin/env python3
"""
Extract the effective registration rate per level from the AMF's own counter.

Reads levels.jsonl for the measurement window edges, queries Prometheus for
fivegs_amffunction_rm_reginitsucc at each edge, and computes the delta/duration
as the true λ per level.

Usage:
    python3 -I extract_effective_rates.py --levels /data/session-01/levels.jsonl \
        --url http://monitoring-kube-prometheus-prometheus.monitoring.svc:9090
"""

import argparse
import json
import sys
import urllib.parse
import urllib.request


def prom_query(url, expr, ts):
    params = urllib.parse.urlencode({"query": expr, "time": repr(ts)})
    req = urllib.request.Request(f"{url}/api/v1/query?{params}")
    with urllib.request.urlopen(req, timeout=30) as r:
        data = json.load(r)
    if data.get("status") != "success":
        raise RuntimeError(data.get("error", data))
    results = data["data"]["result"]
    if not results:
        return None
    return float(results[0]["value"][1])


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--levels", required=True, help="levels.jsonl from the sweep")
    ap.add_argument("--url", required=True, help="Prometheus URL")
    ap.add_argument("--out", default=None, help="output JSON (default: print only)")
    args = ap.parse_args()

    metric = "fivegs_amffunction_rm_reginitsucc"
    # Also grab reginitreq for the req/succ ratio
    metric_req = "fivegs_amffunction_rm_reginitreq"

    with open(args.levels) as f:
        levels = [json.loads(line) for line in f if line.strip()]

    results = []
    print(f"{'pos':>3} {'kind':<12} {'fired_rate':>10} {'succ_delta':>10} "
          f"{'eff_rate':>8} {'req_delta':>10} {'succ/req':>8}")
    print("-" * 75)

    for lv in levels:
        t_start = lv["t_m_start"]
        t_end = lv["t_m_end"]
        duration = t_end - t_start

        succ_start = prom_query(args.url, metric, t_start)
        succ_end = prom_query(args.url, metric, t_end)
        req_start = prom_query(args.url, metric_req, t_start)
        req_end = prom_query(args.url, metric_req, t_end)

        rec = {
            "position": lv["position"],
            "kind": lv["kind"],
            "fired_rate": lv["lambda"],
            "t_m_start": t_start,
            "t_m_end": t_end,
            "duration_s": round(duration, 1),
        }

        if succ_start is not None and succ_end is not None:
            succ_delta = succ_end - succ_start
            eff_rate = succ_delta / duration
            rec["succ_start"] = succ_start
            rec["succ_end"] = succ_end
            rec["succ_delta"] = round(succ_delta)
            rec["effective_rate"] = round(eff_rate, 2)
        else:
            succ_delta = None
            eff_rate = None

        if req_start is not None and req_end is not None:
            req_delta = req_end - req_start
            rec["req_delta"] = round(req_delta)
            succ_req = succ_delta / req_delta if (req_delta and succ_delta) else None
            rec["succ_req_ratio"] = round(succ_req, 4) if succ_req else None
        else:
            req_delta = None
            succ_req = None

        results.append(rec)

        eff_str = f"{eff_rate:.2f}" if eff_rate is not None else "n/a"
        succ_str = f"{succ_delta:.0f}" if succ_delta is not None else "n/a"
        req_str = f"{req_delta:.0f}" if req_delta is not None else "n/a"
        ratio_str = f"{succ_req:.4f}" if succ_req is not None else "n/a"

        print(f"{lv['position']:>3} {lv['kind']:<12} {lv['lambda']:>10.0f} {succ_str:>10} "
              f"{eff_str:>8} {req_str:>10} {ratio_str:>8}")

    if args.out:
        with open(args.out, "w") as f:
            json.dump(results, f, indent=2)
        print(f"\nWrote {args.out}")

    return 0


if __name__ == "__main__":
    sys.exit(main())
