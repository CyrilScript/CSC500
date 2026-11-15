# AI assistance and verification

ChatGPT assisted with the algorithm refinement and explanation, Python reference
implementation, workload generator, experiment automation, analysis,
documentation, and Progress Report 2 drafting on November 14, 2026. Experiments
ran in the ChatGPT workspace; they are not measurements from the student's laptop.

The first research-paper draft also used ChatGPT assistance for writing,
checking related primary sources, producing figures from the saved study, and
Word formatting. Its measurements are the same frozen November 14 study; no
new measured experiment is claimed by the draft. `tools/build_paper.py` records
the reproducible paper and figure generation workflow.

Verification includes boundary cases, an independent exhaustive small-network
oracle, the original unpruned solver, independent capacity reconstruction,
original-schedule checks of accepted reservations, paired agreement and
monotonicity checks, and review of cited primary sources. Source hashes, exact
rational outcomes, raw timings, separate memory measurements, and the protocol
are retained in the repository.

Claude (Anthropic) assisted on November 15, 2026: it reviewed the repository and
Progress Report 2, reran the main study and reproduced all 6,600 recorded outcomes,
fuzz-tested the solvers against the oracle, designed, implemented, and ran the
extension study (`extension_study.py`, `results/extensions_2026-11-15`) in its
workspace, checked the two added references against their sources, and revised the
report. Extension timings are from the Claude workspace; they are not measurements
from the student's computer and are not comparable in absolute terms with the
November 14 main-study timings.

The student remains responsible for understanding and defending the work,
reviewing generated code and prose, checking the evidence, and following the
instructor's AI-use permissions. 
