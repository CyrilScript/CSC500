# Experiment protocol and reproducibility

## The full design

The default is `n=50`, mean physical degree `4`, background target `25`, volume
`D=200`, hop limit `H=4`, rate cap `Mmax=20`, and horizon `[0,100]`.

Each setting below changes one factor. Defaults are counted once, so this is an
**11-setting study**, not a full factorial product.

| Setting | Change from the default |
| --- | --- |
| `default` | None |
| `nodes_20` | 20 vertices |
| `nodes_100` | 100 vertices |
| `degree_8` | Mean physical degree 8 |
| `background_0` | No background reservations |
| `background_100` | 100 background reservations |
| `volume_50` | Data volume 50 |
| `volume_500` | Data volume 500 |
| `hops_2` | At most 2 edges |
| `hops_6` | At most 6 edges |
| `hops_unbounded` | At most `n-1=49` edges |

Every setting uses seeds **0–9** and **20 distinct ordered endpoint pairs** per
seed. This gives 2,200 combinations of settings and requests. Three exact methods
produce 6,600 measurement records. DP and BFS receive the same constrained
request; the unconstrained DP receives the same request with only its hop bound
relaxed. Timing repeats are not additional independent requests.

## Generate physically feasible schedules

For each topology seed, connect every vertex to an earlier vertex, then add
unique random links to reach the specified mean degree. A physical link becomes
two directed edges with equal initial capacities drawn from `{10,20,40}`.
The two directions have independent reservable capacity. Shared links retain
their initial capacity in the degree comparison.

The background generator proposes distinct endpoints, an integer start in
`0..89`, a duration from `{10,20,30}` clipped to the horizon, and a rate from
`{5,10,20}`. It finds a supporting path over the entire proposed interval before
subtracting any capacity. Failed proposals are counted. It attempts at most
`max(100,50*target)` proposals, and records the realized number rather than
pretending that a target was reached. In the recorded full run, every target was
reached.

Generation maintains a dense, 100-interval schedule because all background event
times are integers. An independent audit rebuilds edge loads using event
differences, checks conservation and nonnegative residual capacity, and verifies
the compressed event matrix against the dense schedule. The solver itself uses
the compressed events and exact fractional completion times.

The 0/25/100 load settings share nested booking streams. Hop and volume settings
reuse exactly the default schedule and endpoint pairs. Test queries are never
committed, so one algorithm cannot alter another algorithm's workload.

## Seeds and what is saved

| Random stream | Seed rule |
| --- | --- |
| Physical links | `Random(seed)` |
| Initial capacity of a physical link `(u,v)` | `Random("capacity\|seed\|min(u,v)\|max(u,v)")` |
| Background reservation proposals | `Random(1000000 + seed)` |
| Query endpoint pairs | `Random(500000 + seed)` |
| Bootstrap resampling | `Random(7301)` |

There are 40 physical graphs and 60 distinct frozen schedules. Each
`workloads_seed_XX.json` stores physical capacities, accepted background bookings,
realized event count `K`, utilization, attempts, and a checksum of the normalized
schedule. These records can be independently reconstructed without trusting the
generator's random stream.

## Timing and memory

Each method receives one warm-up per request. Three timed calls follow, with
method order rotated across seeds, queries, and repeats. The per-request runtime
is their median, measured by `perf_counter_ns`. Input generation, normalization,
validation, and memory tracing are outside the timed region. Window updates,
algorithm-specific structures, path search, reconstruction, and rational
arithmetic are inside it. Inputs are already validated and immutable.

Memory comes from **one separate warmed call per request and method**. Python's
`tracemalloc` starts immediately before that call and stops immediately after it.
The recorded peak is additional traced Python allocations; it excludes the
already constructed input matrix and is not total process RAM or RSS. BFS builds
an adjacency list inside each solver call. Caching shared preprocessing could
change the relative timing and allocation results.

The full run therefore contains 19,800 timed calls, 6,600 separate memory calls,
and 6,600 warm-ups. It uses one process. Reproduced clock times may differ with
hardware, Python version, scheduling, and system load.

## Summaries and uncertainty

- Acceptance includes all 200 requests in a setting.
- Completion penalty is `100*(constrained_finish-unconstrained_finish)/unconstrained_finish`
  on jointly accepted requests. All experiment horizons start at zero. Rejected
  cases are reported separately and are never assigned a zero penalty.
- Runtime and peak allocations are summarized over all requests, including
  rejected requests. Runtime IQR is the 25th–75th percentile interval of
  per-request medians.
- Selected rate, hops, and completion time are conditional on acceptance.
  Comparing changing accepted subsets does not establish a paired improvement.
- For paired runtime uncertainty, form DP/BFS runtime ratios for matched queries,
  take their median within each seed, then bootstrap the median of the ten seed
  summaries using 5,000 resamples. The percentile interval is exploratory with
  only ten clusters. It is not a claim about every possible network. The general
  resampling principle is described by [Efron (1979)](https://doi.org/10.1214/aos/1176344552).

## Run and check

From the repository root, with Python 3.12:

```bash
python -m unittest discover -s tests -v
python full_evaluation.py --mode pilot --out reproduced_pilot
python full_evaluation.py --mode full --out reproduced_results
python tools/verify_results.py --results reproduced_results
```

The pilot uses one seed and two queries per setting only to estimate cost. The
recorded full evaluation retains all ten seeds and twenty queries.

The full runner writes one completed CSV per seed and can resume completed seeds
when rerun with the same output directory and matching source/protocol. An
interrupted seed is recomputed. A changed source/protocol requires another output
directory. To rebuild tables from recorded measurements without repeating timings:

```bash
python full_evaluation.py --mode summarize --out results/full_2026-11-14
```

## Boundaries of the evidence

The workloads are synthetic and reproducible, not operational network traces.
Their capped capacities have at most four positive levels `{5,10,15,20}`, which
can favor threshold search. Background load also changes `K`, so the load sweep
does not isolate event-count complexity. Shared virtual CPU measurements and
Python allocation tracing do not establish production performance. The code
models no setup delay, uncertain capacity, interrupted transfers, variable-rate
transfers, or competing newly admitted queries.

## Extension study (November 15)

`extension_study.py` follows up on two of the boundaries above and adds two
comparisons. It reuses the seeds, endpoint pairs, `D = 200`, `H = 4`, and the
warm-up plus three rotated timed calls. It does not modify the four hashed
main-study sources. Every request is solved by `dp`, `bfs`, `dp_frontier`, and
the frozen solver; any disagreement stops the run.

| Experiment | What changes | What it answers |
| --- | --- | --- |
| `baselines` | Reachable-node filter and widest-then-reject, untimed | How often do non-exact hop treatments return a route longer than `H`? |
| `rate_levels` | Link rates from integers 10–40, booking rates from 1–20 | Does BFS stay ahead with many capacity levels? |
| `events` | 100 bookings with start times in steps of 10, 5, 2, 1 | How does cost grow with `K` at a fixed booking load? |
| `scale` | `n` = 100, 200, 400 | Larger graphs than the main study |
| `hops` | `H` = 2 and 49 | The early-stopping DP at both extremes |

`dp_frontier` keeps the best bottleneck over walks of at most `h` edges, expands
only vertices whose label improved in the previous layer, and stops when a layer
improves nothing. It is exact for the same reason as the hop-layer DP.

The reachable-node filter keeps nodes within `H` physical hops of the source and
then runs the unconstrained search. It is this project's reading of the hop
handling described by Balman et al., not their implementation.

```bash
python extension_study.py --mode quick --out reproduced_extensions_quick
python extension_study.py --mode full --out reproduced_extensions
python tools/summarize_extensions.py --results reproduced_extensions
```

Limits: the fine-rate workload also has lower utilization than the default, the
extension ran on a different machine and Python version than the main study, and
graphs remain synthetic.

## Local extension reproduction

The full extension study was reproduced locally on November 16, 2026 using
CPython 3.12.2 on 64-bit Windows 11, a Dell Latitude 5440 with an Intel
Core i5-1345U and 16 GB RAM. The run took 206.4 seconds and retained all
12 timed settings and five heuristic-baseline settings, seeds 0–9, and
20 queries per setting and seed. The archive contains 2,400 timed-request
rows and 1,000 baseline rows. All non-timing CSV fields and the four
source hashes match the archived extension study.

See [the local run notes](../reproduced_extensions/README.md) for the
hardware details, local timing table, and saved comparison. The original
main-study and extension measurements retain their original execution
environments. The extension pipeline does not collect memory measurements;
the main-study memory table is not a measurement of this laptop.
