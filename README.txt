CSC 500 Progress Report 2 reproducibility files

AI-assisted reference implementation, prepared and executed November 14, 2026.
Python 3.12.14, standard library only. No installation is required.

Run from this folder:
    python reference_experiment.py --out reproduced_results

The run performs the targeted tests and independent oracle comparisons before
the timing pilot. Do not use Python -O: this reference runner uses assertions.
Numerical outcomes are exact Fractions; only CSV presentation uses floats.
Timings depend on hardware and system load and are not expected to match exactly.
The report uses the original results.json and CSV files in this archive.

Files:
  reference_experiment.py   source for solver, oracle, tests, generators, timings
  results.json              environment, exact test summary, aggregate pilot data
  pilot.csv                 250 constrained settings, 150 unique base requests
  K_pilot.csv               60 settings, fixed graphs and endpoints across K
  deterministic.csv         16 expected-outcome validation cases

Topology and capacity RNG: Random(seed), seeds 0 through 4.
Query RNG: Random(seed + 500000), separate from capacity generation.
The 50-node H sweep reuses identical queries and schedules for H=2,4,6.
Each timed method receives one warm-up and three repeats per setting.
DP/BFS order alternates with (seed + query) parity.
The unconstrained solver uses H=n-1 and is computed once per base query.
All schedules are frozen; test requests are never committed.
The K sweep keeps topology/endpoints fixed but changes the capacity sequence.
No background-reservation generator is claimed as completed.

Before submission, review the source and proof, reproduce the numerical results,
and ensure the report's AI-use disclosure matches the course permissions.
