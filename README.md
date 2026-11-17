# Earliest Completion Network Reservation with a Maximum Hop Constraint

CSC 500 research project on transferring a fixed amount of data as early as
possible while limiting the route to at most `H` edges. Each transfer reserves
one fixed path at one constant rate. Available capacity changes over time
because of existing reservations.

This repository contains the reference prototype, completed experiment pipeline,
recorded results, and supporting explanations. AI assistance is described in
[AI_USE.md](AI_USE.md).

## Start here

Use **Python 3.12** from the repository root. Solvers, experiments, tests, and
verification use only the standard library; no package installation is needed.
Run normally, without `-O`, so validation assertions stay enabled.

```bash
# Check the implementation and workload generator.
python -m unittest discover -s tests -v

# Audit source hashes, archived workloads, and recorded answers.
python tools/verify_results.py --results results/full_2026-11-14

# Estimate runtime on your computer, then reproduce the full study.
python full_evaluation.py --mode pilot --out reproduced_pilot
python full_evaluation.py --mode full --out reproduced_results

# Confirm your reproduced outcomes match the recorded ones exactly.
python tools/compare_runs.py results/full_2026-11-14 reproduced_results

# Reproduce the full extension study; runtime depends on your computer.
python extension_study.py --mode full --out reproduced_extensions
```

The full run keeps **11 settings × 10 seeds × 20 requests = 2,200 combinations**.
Three methods produce 6,600 measurement records. The recorded workspace run took
about 2 minutes 17 seconds; other computers and seeds can differ. The timing
pilot estimates cost and does not replace part of the full study.

## Understand the methods

| Method | What it does |
| --- | --- |
| Hop-layer DP | Tracks the best bottleneck separately for each allowed hop count. |
| Threshold/BFS | Searches candidate rates and uses BFS to check the hop bound. |
| Unconstrained baseline | Runs DP with `H=n-1`, giving a completion lower bound. |

Both constrained methods are exact under the stated model and use the same
event windows, capped capacities, and safe pruning. An independent small-graph
oracle checks correctness using a different path-and-time search.

`D` is the total data volume; `Mmax` is the request's rate cap; `M` is the
selected rate; `H` limits edges; and `K` counts elementary capacity intervals.
For example, volume 200 at rate 10 takes 20 time units.

## What the completed study found

- The constrained methods agreed on all 2,200 cases. The 500-instance independent
  oracle comparison and 16 targeted cases also passed.
- Default acceptance was **194/200** with `H=4`, versus **200/200** without an
  active hop bound. At `H=2`, acceptance was **71/200**.
- Threshold/BFS had lower median runtime in all 11 settings. DP used less
  additional traced Python heap memory in this implementation. These findings
  depend on the workload and implementation.

See the [complete results](results/full_2026-11-14/README.md) for all settings,
plots, uncertainty summaries, and limitations.

## What the extension study added

A follow-up on November 15 answers four questions the main study left open. It
lives in `extension_study.py`, so the four hashed main-study sources are unchanged.

- **Heuristics miss feasible requests.** At the default, a reachable-node filter
  followed by an unconstrained search returned a route longer than `H` for 54 of
  its 194 answers; the exact method served all 54 within `H`. Finding the widest
  route and rejecting it when too long fails the same way.
- **The BFS advantage depends on the few rate levels.** With 18–20 capped levels
  instead of 4, the paired DP/BFS runtime ratio fell from 1.31 to 0.96.
- **Pruning hides the quadratic window count.** With the booking load held fixed,
  raising `K` from 10 to 80–90 took unpruned DP from 2.5 ms to 145 ms, while pruned
  DP examined a median of 9 of 3,486 windows.
- **An early-stopping DP closes the gap.** `dp_frontier` stayed within about 8% of
  BFS in every setting and was faster at `H=2` and at `n=400`.

See the [extension results](results/extensions_2026-11-15/README.md). The filter
is this project's reading of the hop handling in Balman et al., not their code.

The [local reproduction](reproduced_extensions/README.md) was run by me on
November 16 using CPython 3.12.2 on a Windows 11 Dell Latitude 5440
(Core i5-1345U, 16 GB RAM). It completed in **206.4 seconds**. All 2,400
timed-request outcomes and 1,000 heuristic-baseline records match the archived
extension study apart from timings. Its measurements are kept in their own directory.

## Find the code and explanations

| File or folder | Purpose |
| --- | --- |
| `reservation_solver.py` | Refined exact DP and threshold/BFS solvers. |
| `workloads.py` | Feasible background reservations and independent capacity audits. |
| `full_evaluation.py` | Timing pilot, full study, checkpoints, and summaries. |
| `extension_study.py` | Heuristic baselines, finer rates, isolated `K`, larger graphs, early-stopping DP. |
| `tests/` | Oracle, boundary, pruning, conservation, design, and extension checks. |
| `tools/verify_results.py` | Rebuilds schedules and checks recorded reservations. |
| `tools/analyze_results.py` | Paired-cohort analysis and untimed window diagnostics. |
| `tools/compare_runs.py` | Checks a reproduced main study against the recorded outcomes. |
| `tools/summarize_extensions.py` | Writes the extension results README from its summary. |
| [Algorithm explanation](docs/ALGORITHM.md) | Steps, correctness reasoning, and bounds. |
| [Experiment protocol](docs/EXPERIMENTS.md) | Factor ranges, seeds, measurements, and reproduction. |
| [Local extension reproduction](reproduced_extensions/README.md) | Laptop specifications, local measurements, and comparison with the archived run. |
| [First research-paper draft](reports/research_paper_draft.md) | IEEE-style paper based on the frozen full study. It predates the extension study. |

The unchanged `reference_experiment.py` and root-level `results.json`,
`pilot.csv`, `K_pilot.csv`, and `deterministic.csv` preserve the **initial pilot**.
The full study is under `results/full_2026-11-14/`, with separate hashes and records.

## Figures and paper draft

To regenerate the main-study plots, install the optional plotting requirements:

```bash
python -m pip install -r requirements-report.txt
python tools/plot_results.py --results results/full_2026-11-14
```

The paper draft is available as Markdown under `reports/`. It reports the
November 14 main study; the extension results and local reproduction are
documented separately. Instructor feedback and the course instructions govern
the final submission.

## Scope

Existing reservations and capacities are known. The model excludes setup and
propagation delays, uncertain capacity, paused transfers, changing routes or
rates, and jointly admitting competing new queries. Workloads are synthetic.
Memory measures additional Python allocations during a call, not total RAM.

See [Balman et al.](https://doi.org/10.1109/SC.2010.4) for the reservation model.
This project adapts event-based reservation to explicit hop enforcement and
studies the tradeoffs; it does not claim that hop limits or DP are new.
