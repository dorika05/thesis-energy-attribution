#!/usr/bin/env python3
"""
Registration-cycle load generator for Open5GS with per-UE state tracking.

A background thread periodically scans all UE rm-states via nr-cli inside
the UE pod. UEs found stuck (not RM-REGISTERED after their cooldown) are
blocked until the scanner confirms they recovered. This eliminates wasted
slots from the AMF race condition.

Runs from sweep-runner; reaches nr-cli via kubectl exec.

Usage: reg_generator.py <rate> <duration> [max_ues] [cooldown] [scan_interval]
  rate           — target registrations per second (0 = active idle)
  duration       — run time in seconds
  max_ues        — limit to first N UEs (0 = all)
  cooldown       — seconds before a UE can be reused (default: 1.5)
  scan_interval  — seconds between state scans (default: 2.0)
"""

import os
import subprocess
import sys
import threading
import time

UE_NAMESPACE = os.environ.get("UE_NAMESPACE", "open5gs")
UE_POD = os.environ.get("UE_POD", "")


def find_ue_pod():
    if UE_POD:
        return UE_POD
    result = subprocess.run(
        [
            "kubectl", "get", "pods", "-n", UE_NAMESPACE,
            "-o", "jsonpath={range .items[*]}{.metadata.name}{'\\n'}{end}",
        ],
        capture_output=True, text=True,
    )
    for line in result.stdout.strip().split("\n"):
        if "ues" in line:
            return line.strip()
    print("ERROR: cannot find UE pod. Set UE_POD env var.", file=sys.stderr)
    sys.exit(1)


def nr_cli(pod, *args):
    return ["kubectl", "exec", "-n", UE_NAMESPACE, pod, "--", "nr-cli", *args]


def get_imsis(pod, max_ues=0):
    result = subprocess.run(
        nr_cli(pod, "--dump"), capture_output=True, text=True, check=True,
    )
    imsis = [l.strip() for l in result.stdout.strip().split("\n") if l.strip()]
    if max_ues > 0:
        imsis = imsis[:max_ues]
    return imsis


def scan_states(pod, imsis):
    # Query rm-state for all UEs in one kubectl exec call.
    checks = "; ".join(
        f'echo "{imsi} $(nr-cli {imsi} --exec status 2>/dev/null | grep rm-state)"'
        for imsi in imsis
    )
    result = subprocess.run(
        ["kubectl", "exec", "-n", UE_NAMESPACE, pod, "--", "sh", "-c", checks],
        capture_output=True, text=True, timeout=30,
    )
    states = {}
    for line in result.stdout.strip().split("\n"):
        line = line.strip()
        if not line:
            continue
        parts = line.split()
        if parts:
            states[parts[0]] = "RM-REGISTERED" in line
    return states


class StateTracker:
    # Tracks which UEs are available: cooldown + live state scanning.

    def __init__(self, pod, imsis, cooldown, scan_interval):
        self.pod = pod
        self.imsis = imsis
        self.n = len(imsis)
        self.cooldown = cooldown
        self.scan_interval = scan_interval

        self.ready_at = [0.0] * self.n
        self.blocked = [False] * self.n
        self._lock = threading.Lock()
        self._stop = threading.Event()
        self._scan_count = 0
        self._unblock_count = 0
        self._block_count = 0
        self._thread = threading.Thread(target=self._scanner, daemon=True)

    def start(self):
        self._thread.start()

    def stop(self):
        self._stop.set()
        self._thread.join(timeout=15)

    def get_ready(self, rr_start):
        now = time.monotonic()
        with self._lock:
            for offset in range(self.n):
                idx = (rr_start + offset) % self.n
                if now >= self.ready_at[idx] and not self.blocked[idx]:
                    self.ready_at[idx] = now + self.cooldown
                    return idx, self.imsis[idx]
        return None, None

    def _scanner(self):
        while not self._stop.wait(self.scan_interval):
            try:
                states = scan_states(self.pod, self.imsis)
                now = time.monotonic()
                with self._lock:
                    self._scan_count += 1
                    for i, imsi in enumerate(self.imsis):
                        if imsi not in states:
                            continue
                        if states[imsi]:
                            if self.blocked[i]:
                                self._unblock_count += 1
                            self.blocked[i] = False
                        elif now >= self.ready_at[i]:
                            if not self.blocked[i]:
                                self._block_count += 1
                            self.blocked[i] = True
            except Exception:
                pass

    def stats(self):
        with self._lock:
            return {
                "scans": self._scan_count,
                "blocked": self._block_count,
                "unblocked": self._unblock_count,
                "still_blocked": sum(self.blocked),
            }


def main():
    if len(sys.argv) < 3:
        print(
            f"usage: {sys.argv[0]} <rate> <duration> "
            f"[max_ues] [cooldown] [scan_interval]",
            file=sys.stderr,
        )
        sys.exit(1)

    rate = int(sys.argv[1])
    duration = int(sys.argv[2])
    max_ues = int(sys.argv[3]) if len(sys.argv) > 3 else 0
    cooldown = float(sys.argv[4]) if len(sys.argv) > 4 else 1.5
    scan_interval = float(sys.argv[5]) if len(sys.argv) > 5 else 2.0

    pod = find_ue_pod()
    print(f"generator: UE pod={pod} ns={UE_NAMESPACE}")

    imsis = get_imsis(pod, max_ues)
    n_ues = len(imsis)

    if n_ues == 0:
        print("ERROR: no UEs found via nr-cli --dump", file=sys.stderr)
        sys.exit(1)

    print(
        f"generator: rate={rate} reg/s, duration={duration}s, "
        f"UEs={n_ues}, cooldown={cooldown}s, scan={scan_interval}s"
    )

    if rate == 0:
        print(f"generator: rate=0, sleeping {duration}s (active idle)")
        time.sleep(duration)
        print("generator: done (idle)")
        return

    max_theoretical = n_ues / cooldown
    if rate > max_theoretical:
        print(
            f"WARNING: rate {rate} exceeds theoretical max "
            f"~{max_theoretical:.0f} reg/s with {n_ues} UEs and "
            f"{cooldown}s cooldown",
            file=sys.stderr,
        )

    print(f"generator: theoretical max={max_theoretical:.1f} reg/s")

    tracker = StateTracker(pod, imsis, cooldown, scan_interval)
    tracker.start()

    interval = 1.0 / rate
    start = time.monotonic()
    end_time = start + duration

    fired = 0
    skipped = 0
    slot = 0
    rr = 0
    children = []

    try:
        while True:
            target_time = start + slot * interval
            if target_time >= end_time:
                break

            now = time.monotonic()
            if now < target_time:
                time.sleep(target_time - now)

            idx, imsi = tracker.get_ready(rr)
            if idx is not None:
                children.append(subprocess.Popen(
                    nr_cli(pod, imsi, "--exec", "deregister normal"),
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.DEVNULL,
                ))
                rr = (idx + 1) % n_ues
                fired += 1
            else:
                skipped += 1

            slot += 1

            # Reap finished subprocesses every 50 slots to prevent OOM
            if slot % 50 == 0:
                children = [p for p in children if p.poll() is None]
    finally:
        for p in children:
            p.wait()
        tracker.stop()

    elapsed = time.monotonic() - start
    stats = tracker.stats()
    print(
        f"generator: done. {fired} fired, {skipped} skipped "
        f"in {elapsed:.2f}s "
        f"(target: {rate} reg/s, achieved: {fired / elapsed:.2f})"
    )
    print(
        f"generator: scanner: {stats['scans']} scans, "
        f"{stats['blocked']} blocked, {stats['unblocked']} unblocked, "
        f"{stats['still_blocked']} stuck at exit"
    )


if __name__ == "__main__":
    main()
