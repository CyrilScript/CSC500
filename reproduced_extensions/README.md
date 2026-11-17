# Extension study results

This is my local reproduction of the full extension study, run with:

```bash
python extension_study.py --mode full --out reproduced_extensions
```

The run started on **November 16, 2026 at 10:31 p.m. PST** and completed in
**206.4 seconds**. The original manifest records the equivalent UTC start as
`2026-11-17T06:31:57.041493+00:00`. It retains all **12 timed settings** and
**five heuristic-baseline settings**, seeds 0–9, and 20 requests per setting
and seed.

## Computer and software

| Item | Specification |
| --- | --- |
| Computer | Dell Latitude 5440 |
| Processor | 13th Gen Intel Core i5-1345U; reported clock 1.60 GHz |
| Installed RAM | 16 GB; 15.7 GB usable; 3200 MT/s |
| Operating system | Windows 11, 64-bit, x64-based processor |
| Python | CPython 3.12.2 |
| Logical CPUs reported | 12; experiment uses one process |

The hardware details come from my System About screenshot; Python, operating
system, logical CPU count, and execution protocol are recorded in `manifest.json`.
Device and product identifiers are omitted.

## Comparison with the archived extension study

| Check | Result |
| --- | --- |
| Four recorded source SHA-256 hashes | Match the current source and archived extension manifest |
| Timed-request records | All 2,400 match on every non-timing field |
| Heuristic-baseline records | All 1,000 match on every field |
| Exact-method disagreements reported by the completed run | 0 |
| Frozen-solver disagreements reported by the completed run | 0 |

The comparison matches records by experiment, setting, seed, and query (or by
setting, seed, and query for the baselines). Only `dp_ms`, `bfs_ms`,
`dp_frontier_ms`, and `unpruned_dp_ms` are excluded. The comparison details are
saved in [reproduction_check.json](reproduction_check.json).

These measurements come from a different machine and Python version than `results/full_2026-11-14`. Compare ratios within this directory; do not compare absolute times across the two studies.

Every request was solved by all three exact methods (`dp`, `bfs`, `dp_frontier`) and by the frozen main-study solver; a completed run means they agreed on every optimum.

## Heuristic baselines against the exact method

| Setting | Requests | Exact accepts | Filter within H | Filter too long | of which exact feasible | Widest within H | Widest too long | of which exact feasible |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| H=2 | 200 | 71 | 52 | 19 | 19 | 46 | 154 | 25 |
| H=4 | 200 | 194 | 140 | 54 | 54 | 140 | 60 | 54 |
| H=6 | 200 | 200 | 189 | 11 | 11 | 189 | 11 | 11 |
| n=100, H=4 | 200 | 171 | 111 | 60 | 60 | 109 | 91 | 62 |
| R=100, H=4 | 200 | 192 | 124 | 70 | 68 | 124 | 76 | 68 |

"Filter" keeps only nodes within H physical hops of the source, then runs the unconstrained search. "Widest" runs the unconstrained search on the whole graph. "Too long" means the returned route has more than H edges. Every heuristic answer that satisfied H had the optimal finish.

## Runtime of the exact methods (median ms per request)

| Experiment | Setting | Accepted | K | Levels | Windows examined / possible | DP | BFS | DP-F | DP/BFS | DP-F/BFS | Unpruned DP |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| hops | H=2 | 71/200 | 34–45 | 4 | 37 / 820 | 1.445 | 1.213 | 0.859 | 1.16 (1.05–1.25) | 0.73 (0.72–0.84) |  |
| hops | H=49 | 200/200 | 34–45 | 4 | 3 / 820 | 0.525 | 0.301 | 0.333 | 1.77 (1.45–2.04) | 1.08 (0.99–1.23) |  |
| rate_levels | coarse rates, Mmax=20 (main default) | 194/200 | 34–45 | 4 | 5 / 820 | 0.522 | 0.344 | 0.333 | 1.59 (1.47–1.90) | 1.03 (0.93–1.17) |  |
| rate_levels | fine rates, Mmax=20 | 194/200 | 33–42 | 18–20 | 3 / 760 | 0.356 | 0.310 | 0.255 | 1.18 (0.89–1.31) | 0.84 (0.77–0.93) |  |
| rate_levels | fine rates, Mmax=40 | 194/200 | 33–42 | 38–40 | 3 / 760 | 0.432 | 0.343 | 0.305 | 1.26 (1.22–1.66) | 0.95 (0.82–1.11) |  |
| events | start step 10 | 194/200 | 10 | 4 | 1 / 55 | 0.184 | 0.155 | 0.154 | 1.29 (1.07–1.47) | 0.97 (0.93–1.05) | 7.15 |
| events | start step 5 | 192/200 | 19–20 | 4 | 2 / 210 | 0.303 | 0.201 | 0.211 | 1.53 (1.15–1.78) | 1.04 (0.85–1.10) | 23.26 |
| events | start step 2 | 194/200 | 47–50 | 4 | 7 / 1200 | 0.734 | 0.510 | 0.516 | 1.69 (1.39–1.83) | 1.02 (0.87–1.15) | 124.86 |
| events | start step 1 | 192/200 | 80–90 | 4 | 9 / 3486 | 1.460 | 0.839 | 0.899 | 1.64 (1.51–1.89) | 0.97 (0.84–1.18) | 458.87 |
| scale | n=100 | 171/200 | 35–43 | 4 | 7 / 861 | 1.634 | 0.785 | 1.022 | 1.85 (1.51–2.18) | 1.02 (0.88–1.14) |  |
| scale | n=200 | 131/200 | 36–43 | 4 | 10 / 820 | 6.538 | 2.853 | 2.880 | 1.97 (1.75–2.19) | 0.89 (0.81–1.06) |  |
| scale | n=400 | 94/200 | 36–43 | 4 | 36 / 840 | 21.508 | 7.836 | 6.308 | 2.28 (1.99–2.60) | 0.79 (0.71–0.87) |  |

Ratios are the median of seed-level medians of per-request paired ratios, with the range across seeds in parentheses; below 1 favors the first method. Levels counts distinct positive capped capacities. Unpruned DP uses the first five requests of each seed, one call each.

## Files

- `timed_records.csv`: one row per request with exact outcome, window counts, and per-method median times.
- `baseline_records.csv`: one row per request with the exact and heuristic answers.
- `summary.json`: the tables above in machine-readable form.
- `manifest.json`: environment, protocol, and SHA-256 hashes of the sources used.
- `system_specs.json`: relevant hardware details from the supplied screenshot and manifest.
- `reproduction_check.json`: source hashes, compared fields, record counts, and comparison results.
