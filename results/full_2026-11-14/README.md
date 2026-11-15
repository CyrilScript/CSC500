# Completed evaluation on November 14 2026

All 11 planned settings, ten seeds, and twenty requests per setting/seed were retained: **2,200 combinations and 6,600 method records**. Every background-reservation target was reached.

The exact constrained methods agreed on every case. An independent audit rebuilt 60 schedules and checked all 6,213 accepted reservations. The main run recorded 19,800 timing calls, 6,600 memory calls, and 6,600 warm-ups.

## Full results

Runtime is the median of per-request medians of three warmed calls, in milliseconds. Memory is the median peak additional Python allocation in KiB, measured separately. Mean completion penalty uses the jointly accepted requests in each row. U means unconstrained DP.

| Setting | DP accepted | U accepted | Mean penalty | DP ms | BFS ms | DP KiB | BFS KiB |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Default | 194/200 | 200/200 | 30.1% | 0.243 | 0.128 | 6.0 | 21.5 |
| n = 20 | 200/200 | 200/200 | 3.9% | 0.058 | 0.050 | 3.5 | 10.4 |
| n = 100 | 171/200 | 200/200 | 41.6% | 0.694 | 0.336 | 10.0 | 44.5 |
| Degree = 8 | 200/200 | 200/200 | 0.0% | 0.230 | 0.152 | 8.0 | 41.2 |
| Background = 0 | 194/200 | 200/200 | 23.2% | 0.052 | 0.038 | 5.1 | 20.9 |
| Background = 100 | 192/200 | 200/200 | 53.0% | 0.554 | 0.297 | 6.4 | 21.9 |
| D = 50 | 194/200 | 200/200 | 24.2% | 0.069 | 0.056 | 5.6 | 21.3 |
| D = 500 | 191/200 | 199/200 | 27.0% | 0.619 | 0.325 | 6.0 | 21.5 |
| H = 2 | 71/200 | 200/200 | 47.9% | 0.787 | 0.606 | 4.6 | 21.0 |
| H = 6 | 200/200 | 200/200 | 5.2% | 0.179 | 0.106 | 6.0 | 21.5 |
| H = 49 | 200/200 | 200/200 | 0.0% | 0.176 | 0.098 | 6.0 | 21.5 |

## Interpretation

- BFS had lower median runtime in all settings. Four possible positive capped rates favor threshold search.
- DP used less additional Python heap. BFS builds an adjacency list inside each call, so this is an implementation-specific allocation comparison. The input capacity matrix and total process RAM are excluded.
- Relaxing H from 2 to 4 to 6 raised acceptance from 71 to 194 to 200 of the same 200 requests. Accepted subsets change; the right-hand plot below instead compares the same 71 requests accepted at every H.
- With H = 2, the median search examined 37 windows; with H = 6, it examined 3. The tighter constraint can therefore take longer despite using fewer hop layers.
- Increasing background bookings also changes event count K. This experiment does not isolate a quadratic runtime curve.

![Hop acceptance and common-cohort completion](figures/hop_tradeoff.png)

![Paired runtime ratios with seed bootstrap intervals](figures/paired_runtime.png)

## Find and verify the evidence

| File | Contents |
| --- | --- |
| `manifest.json` | Exact protocol, source SHA-256 hashes, and environment. |
| `measurements_seed_XX.csv` | Raw outcomes, all three timing repeats, and separate peak allocations. |
| `workloads_seed_XX.json` | Physical capacities, accepted background reservations, event counts, and schedule hashes. |
| `summary.csv` and `summary.json` | All settings and all three methods, including unconstrained timings and memory. |
| `seed_summary.csv` and `paired_runtime.csv` | Seed variation and paired runtime uncertainty. |
| `validation.json` and `verification.json` | Oracle/boundary tests and independent archive audit. |
| `window_diagnostics.csv` and `additional_analysis.json` | Untimed window counts and the fixed accepted cohort. |

From the repository root:

```bash
python tools/verify_results.py --results results/full_2026-11-14
```

See the [experiment protocol](../../docs/EXPERIMENTS.md) for generation rules, pairing, measurement scope, and commands for a new full run. The dataset is synthetic, the CPU is virtual/shared, and the bootstrap uses only ten seed clusters. These results support the stated model and implementation, not production-network performance.
