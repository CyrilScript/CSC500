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

## Find the code and explanations

| File or folder | Purpose |
| --- | --- |
| `reservation_solver.py` | Refined exact DP and threshold/BFS solvers. |
| `workloads.py` | Feasible background reservations and independent capacity audits. |
| `full_evaluation.py` | Timing pilot, full study, checkpoints, and summaries. |
| `tests/` | Oracle, boundary, pruning, conservation, and design checks. |
| `tools/verify_results.py` | Rebuilds schedules and checks recorded reservations. |
| `tools/analyze_results.py` | Paired-cohort analysis and untimed window diagnostics. |
| [Algorithm explanation](docs/ALGORITHM.md) | Steps, correctness reasoning, and bounds. |
| [Experiment protocol](docs/EXPERIMENTS.md) | Factor ranges, seeds, measurements, and reproduction. |
| [Updated Report 2](reports/progress_report_2.md) | Report content, also delivered as a Word document. |
| [First research-paper draft](reports/research_paper_draft.md) | IEEE-style paper based on the frozen full study, also delivered in Word. |

The unchanged `reference_experiment.py` and root-level `results.json`,
`pilot.csv`, `K_pilot.csv`, and `deterministic.csv` preserve the **initial pilot**.
The full study is under `results/full_2026-11-14/`, with separate hashes and records.

Optional figure and Word-report rebuild tools need the packages pinned in
`requirements-report.txt`. The main experiment pipeline does not need them:

```bash
python -m pip install -r requirements-report.txt
python tools/plot_results.py --results results/full_2026-11-14
python tools/build_report.py --output generated/CSC500_Progress2_Report_Cyril_Mmojekwu.docx
python tools/build_paper.py --output generated/CSC500_Research_Paper_Draft_Cyril_Mmojekwu.docx
```

The paper builder checks the archived source hashes, reads the saved results,
and regenerates its three figures. It does not run new experiments. The draft
includes related work, both algorithms, correctness reasoning, all eleven
settings, limitations, and an AI-use statement. Instructor feedback and the
course's final submission instructions still govern the final version.

## Scope

Existing reservations and capacities are known. The model excludes setup and
propagation delays, uncertain capacity, paused transfers, changing routes or
rates, and jointly admitting competing new queries. Workloads are synthetic.
Memory measures additional Python allocations during a call, not total RAM.

See [Balman et al.](https://doi.org/10.1109/SC.2010.4) for the reservation model.
This project adapts event-based reservation to explicit hop enforcement and
studies the tradeoffs; it does not claim that hop limits or DP are new.
