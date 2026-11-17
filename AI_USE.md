# AI use and local reproduction

I used ChatGPT and Claude during this project to clarify the assignment requirements, understand and refine the algorithms and correctness argument, and discuss experimental design and results. Their assistance also included code development, initial experiment execution, analysis, and drafting and revising report text. I am responsible for understanding and explaining the methods, reviewing the code and results, and the final submission.

## Local run

I ran the full extension study on my computer on November 16, 2026 using `python extension_study.py --mode full --out reproduced_extensions`. It used CPython 3.12.2 on 64-bit Windows 11, a Dell Latitude 5440 with an Intel Core i5-1345U and 16 GB RAM, and completed in 206.4 seconds. The 2,400 timed-request outcomes and 1,000 heuristic-baseline records match the archived extension study apart from timing measurements.

The local results, system specifications, and record comparison are documented in [reproduced_extensions/README.md](reproduced_extensions/README.md).

## Recorded runs

| Records | Execution environment |
| --- | --- |
| `results/full_2026-11-14/` | Initial main-study run in the ChatGPT workspace. |
| `results/extensions_2026-11-15/` | Initial extension-study run in the Claude workspace. |
| `reproduced_extensions/` | Full extension-study reproduction run by me on my Windows laptop. |

The main-study tables and paper figures retain their original measurements. The local extension run has its own timings and manifest. The original run records remain unchanged, so each measurement can be traced to its execution environment.
