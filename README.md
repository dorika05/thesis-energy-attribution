# thesis-energy-attribution

Analysis scripts and measurement data for workload-dependent energy attribution of containerized cloud applications.

## Repository structure

```
scripts/          Analysis scripts (reproduce every table and figure)
data/             Measurement data from four sessions
manifests/        Kubernetes workload manifests
tools/            Measurement collection tooling (sweep runner, Prometheus sampler)
```

## Data

Four sessions, each with 13 levels (10 load + 3 idle), 300 s measurement windows:

- `data/nginx-rerun2/` — nginx HTTP server on node 2, load in req/s
- `data/stressng-sweep-05/` — stress-ng CPU load on node 2, load in %
- `data/session-12/` — Open5GS 5G registration with 50,000 subscribers on node 3, load in reg/s
- `data/session-13/` — Open5GS 5G registration with 10,000 subscribers on node 3, load in reg/s

Each directory contains `levels.jsonl` (level definitions), `level-results*.csv` (per-level results), raw Prometheus samples, and `session.json` (run metadata).

## Deployment

nginx, stress-ng, vegeta, sweep-runner, step-response pods, and the hardware exporter have manifests in `manifests/`.

Open5GS v2.8.0 was deployed using the Gradiant Helm chart (`helm.sh/chart: amf-2.2.0`), with nine control-plane NFs on node 3, and MongoDB 5.0.10 and the UPF on node 2. UERANSIM v3.2.6 (`gradiant/ueransim:3.2.6`) runs on node 1. The UE simulator uses a custom image (`ueransim:3.2.6-t3511-2`) with a shortened T3511 timer.

## Analysis scripts

Requires Python 3 with matplotlib. All scripts use `python3 -I` to avoid import path issues.

| Script | Output |
|---|---|
| `analyse_levels.py` | Per-level power, CPU, validity checks |
| `analyse_idle_conventions.py` | Idle convention comparison (measured, bracketed, subtracted, extrapolated) |
| `analyse_functional_form.py` | Linear / log1p / piecewise fits with R² and AIC |
| `analyse_counter_diff.py` | Exact delta vs interpolation spread per level |
| `analyse_cstate.py` | C-state residency per load level |
| `analyse_fault_injections.py` | Fault injection results (absent series, counter reset, non-stationarity) |
| `analyse_nf_attribution.py` | Per-NF energy attribution for Open5GS |
| `compute_step_response.py` | Step-response power from raw RAPL counters |
| `plot_step_response.py` | Step-response figure (nginx, stress-ng, Open5GS) |
| `plot_three_panel.py` | CPU, C-state, and energy vs load for stress-ng |
| `plot_idle_bar.py` | Idle floor vs load-dependent energy bar |
| `plot_two_implementations.py` | Two implementations, same hardware illustration |
| `plot_conclusion_summary.py` | Summary of fault impact |
| `plot_fault_injection.py` | Fault injection bar chart |

## How to run

```bash
# Per-level power, CPU, and validity checks
python3 -I scripts/analyse_levels.py data/nginx-rerun2
python3 -I scripts/analyse_levels.py data/stressng-sweep-05

# Idle convention comparison (all three workloads)
python3 -I scripts/analyse_idle_conventions.py

# Functional form comparison (all three workloads)
python3 -I scripts/analyse_functional_form.py

# Exact delta vs interpolation spread
python3 -I scripts/analyse_counter_diff.py

# C-state residency
python3 -I scripts/analyse_cstate.py data/stressng-sweep-05 --subject stressng --unit "%" --results level-results.csv
python3 -I scripts/analyse_cstate.py data/session-12 --subject open5gs --unit "reg/s" --results level-results-open5gs.csv

# Fault injection results
python3 -I scripts/analyse_fault_injections.py

# Per-NF energy attribution (Open5GS)
python3 -I scripts/analyse_nf_attribution.py data/session-12

# Step-response
python3 -I scripts/compute_step_response.py
python3 -I scripts/plot_step_response.py

# Other figures
python3 -I scripts/plot_three_panel.py
python3 -I scripts/plot_idle_bar.py
python3 -I scripts/plot_two_implementations.py
python3 -I scripts/plot_conclusion_summary.py
python3 -I scripts/plot_fault_injection.py
```

All scripts print results to stdout and save figures to `figures/`.
