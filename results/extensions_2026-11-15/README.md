# Extension study results

Mode `full`: seeds 0–9, 20 endpoint pairs per seed. Run started 2026-11-15 on CPython 3.13.18, Intel(R) Xeon(R) Processor @ 2.10GHz; wall time 60.7 s.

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
| hops | H=2 | 71/200 | 34–45 | 4 | 37 / 820 | 0.663 | 0.577 | 0.396 | 1.10 (1.04–1.13) | 0.71 (0.67–0.77) |  |
| hops | H=49 | 200/200 | 34–45 | 4 | 3 / 820 | 0.148 | 0.099 | 0.113 | 1.51 (1.20–1.82) | 1.08 (1.02–1.21) |  |
| rate_levels | coarse rates, Mmax=20 (main default) | 194/200 | 34–45 | 4 | 5 / 820 | 0.208 | 0.129 | 0.152 | 1.31 (1.20–1.71) | 1.02 (0.93–1.23) |  |
| rate_levels | fine rates, Mmax=20 | 194/200 | 33–42 | 18–20 | 3 / 760 | 0.103 | 0.099 | 0.089 | 0.96 (0.80–1.10) | 0.83 (0.76–0.97) |  |
| rate_levels | fine rates, Mmax=40 | 194/200 | 33–42 | 38–40 | 3 / 760 | 0.159 | 0.136 | 0.125 | 1.02 (0.94–1.28) | 0.96 (0.74–1.04) |  |
| events | start step 10 | 194/200 | 10 | 4 | 1 / 55 | 0.071 | 0.062 | 0.065 | 1.12 (0.97–1.32) | 1.00 (0.93–1.12) | 2.50 |
| events | start step 5 | 192/200 | 19–20 | 4 | 2 / 210 | 0.132 | 0.103 | 0.112 | 1.41 (1.06–1.51) | 1.08 (0.88–1.21) | 9.02 |
| events | start step 2 | 194/200 | 47–50 | 4 | 7 / 1200 | 0.342 | 0.244 | 0.272 | 1.45 (1.21–1.66) | 1.03 (0.84–1.20) | 50.58 |
| events | start step 1 | 192/200 | 80–90 | 4 | 9 / 3486 | 0.409 | 0.282 | 0.286 | 1.38 (1.24–1.54) | 0.98 (0.91–1.13) | 144.76 |
| scale | n=100 | 171/200 | 35–43 | 4 | 7 / 861 | 0.596 | 0.325 | 0.371 | 1.54 (1.41–1.78) | 1.01 (0.90–1.17) |  |
| scale | n=200 | 131/200 | 36–43 | 4 | 10 / 820 | 1.669 | 0.781 | 0.886 | 1.78 (1.57–1.92) | 0.93 (0.75–1.08) |  |
| scale | n=400 | 94/200 | 36–43 | 4 | 36 / 840 | 9.226 | 4.020 | 2.726 | 2.18 (1.85–2.33) | 0.79 (0.69–0.96) |  |

Ratios are the median of seed-level medians of per-request paired ratios, with the range across seeds in parentheses; below 1 favors the first method. Levels counts distinct positive capped capacities. Unpruned DP uses the first five requests of each seed, one call each.

## Files

- `timed_records.csv`: one row per request with exact outcome, window counts, and per-method median times.
- `baseline_records.csv`: one row per request with the exact and heuristic answers.
- `summary.json`: the tables above in machine-readable form.
- `manifest.json`: environment, protocol, and SHA-256 hashes of the sources used.
