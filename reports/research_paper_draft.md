# Hop Constrained Routing for Flexible Advance Network Reservations

Cyril Mmojekwu
Department of Computer Science
CSUDH
Carson California USA

*CSC 500 course paper first draft November 14 2026*

**Abstract—**Flexible advance reservation chooses a route, rate, and start time to transfer a fixed data volume before a deadline. A maximum hop count restricts the route itself and can exclude an otherwise attractive widest path. This paper integrates hop-layer dynamic programming with exact event-window search and compares it with threshold search using BFS and a baseline with no active hop restriction. The analysis establishes event-boundary completeness, path feasibility, and safe pruning for a fixed-path, constant-rate model. A completed synthetic study retains eleven settings, ten seeds, and twenty queries per setting and seed, producing 2,200 request cases and 6,600 method records. The constrained methods agree on every case; a separate path-and-time oracle also agrees on 500 small random instances. At the default, constrained acceptance is 194/200 and mean completion penalty is 30.1% on jointly accepted requests. Threshold/BFS has lower median runtime in all settings, while DP uses less additional traced Python heap in this implementation. These results establish an exact, reproducible comparison under the stated model, with workload and preprocessing choices limiting generalization.

**Index Terms—**advance reservation, hop constraint, widest path, dynamic programming, experimental validation

## I Introduction

An advance reservation system must account for bandwidth already promised to other transfers. The route that can carry the most data now may become unavailable before a transfer finishes, while waiting can expose a faster option. A flexible request therefore specifies data volume and a permissible time interval rather than one fixed start time and rate. Balman et al. [1] develop this reservation perspective for time-dependent network capacity.

A maximum hop count adds a requirement that cannot generally be satisfied by finding one unconstrained widest path and rejecting it when it is too long. A narrower route within the hop limit may remain feasible. Choosing only a minimum-hop route can also miss a wider route that still satisfies the allowed number of edges. A correct method must optimize bandwidth while retaining enough information to enforce the route-length bound.

The objective studied here is earliest completion for one new request over a frozen background schedule. Each transfer uses one route and one constant rate throughout its duration. Waiting before the transfer is allowed. Pausing, changing routes, and varying rate after admission are outside the model. This focused setting isolates the routing and timing effect of the hop constraint before introducing policies for competing new requests.

The paper asks three questions. RQ1: does the implementation return an exact feasible optimum, including event-boundary cases? RQ2: what completion and acceptance cost results from limiting hops on the same workloads? RQ3: how do hop-layer DP and threshold/BFS compare in runtime and additional Python allocations as the tested factors change? The analysis addresses exactness, and independent checks and a paired synthetic study provide implementation evidence.

The contribution is a complete integration and evaluation of established routing ideas in this reservation model. It includes a layered bottleneck formulation, a boundary-aware correctness argument, safe pruning, an independently audited workload pipeline, and archived measurements. Neither hop restrictions nor Bellman-style dynamic programming are claimed as new. The measured outcome is also specific: BFS is faster on these workloads, while the implemented DP allocates less additional traced heap. The evidence supports this tradeoff rather than a universal performance ranking.

## II Related Work

Balman et al. [1] search time windows to suggest reservations from a user-specified volume, time bounds, and maximum rate. Their paper also discusses hop-based reachable-node filtering and evaluates a configuration without an active hop limit. A reachable-node filter alone does not bound the length of every route inside the resulting subgraph. The present formulation therefore tracks the edge count of the selected route explicitly; it does not claim to reproduce or disprove their complete implementation.

Jung et al. [2] classify advance bandwidth queries and compare path-selection policies. Their discussion includes BFS on bandwidth-feasible subgraphs and a widest feasible route with a bounded number of hops obtained through restricted Bellman–Ford relaxation. This is direct precedent for combining hop limits and bottleneck routing. The present study instead optimizes the finish of a specified volume across event windows and exposes correctness checks, raw timings, and allocation scope for that integrated task.

Wang and Crowcroft [3] separate bandwidth feasibility from an additive path constraint by removing insufficient-bandwidth edges and then finding a shortest path. Setting every surviving edge length to one yields the feasibility test used by the threshold/BFS comparator here. Binary search over distinct supported rates selects the largest feasible threshold. Bellman’s routing formulation [4] supplies the repeated-relaxation structure underlying the alternative hop-layer computation.

Together, these studies motivate an explicit exact formulation and a reproducible comparison for one fixed-path reservation model. The experiment separates path-search strategy from window handling and measures the cost of a route-length restriction. Its baseline removes the active hop restriction from the same DP implementation, so differences in accepted requests can be attributed to that restriction within the experiment.

## III Reservation Model

### A Inputs and objective

Let G = (V, E) be a directed graph with n vertices and m edges. Edge e has a known nonnegative residual capacity b<sub>e</sub>(t), piecewise constant over a finite horizon. A request gives distinct endpoints s and d, positive data volume D, positive maximum rate M<sub>max</sub>, earliest start t<sub>E</sub>, latest finish t<sub>L</sub>, and integer hop limit H ≥ 1. A hop means one directed edge. Capacities describe rates, and times and volumes use consistent abstract units.

A solution is a route P, rate M, start t<sub>s</sub>, and finish t<sub>e</sub>. The optimization problem is

$$
\min_{P,M,t_s,t_e}t_e,\quad 0<M\leq M_{max},\quad |P|\leq H\tag{1}
$$

$$
t_E\leq t_s<t_e\leq t_L,\quad M(t_e-t_s)=D\tag{2}
$$

$$
M\leq b_e(t),\quad\forall e\in P,\ \forall t\in[t_s,t_e)\tag{3}
$$

If no such reservation exists, the solver returns INFEASIBLE. Existing bookings remain fixed. No capacity is consumed by testing a request. Capacity is reserved on the half-open interval [t<sub>s</sub>, t<sub>e</sub>), so a transfer may finish exactly at a capacity drop without requiring the lower capacity after that instant. Propagation and setup delays, uncertain bandwidth, shared capacity between opposite directions, and joint optimization of newly arriving requests are excluded.

### B A concrete example

![Fig. 1. Original project network. Only s → a changes: its rate is 4 on [0,2) and 8 on [2,10). Other directed edges have rate 10.](assets/paper/example.png)

In Fig. 1, use D = 24, M<sub>max</sub> = 10, and horizon [0,10]. With H = 2, the valid route s → a → d can start at 0 with rate 4 and finish at 6, or wait until 2, use rate 8, and finish at 5. The latter is optimal. The route s → b → a → d has rate 10 and finish 12/5 from start 0, but requires three edges. Rejecting that one route does not reveal the valid two-edge reservation. All vertices are reachable from s within two edges, which also illustrates why vertex reachability alone is insufficient.

### C Event representation

Collect both request bounds and all capacity-change times inside them into a strictly increasing sequence t<sub>0</sub>, …, t<sub>K</sub>. There are K elementary intervals and K + 1 boundaries. Write b<sub>e</sub>[k] for the capacity on [t<sub>k</sub>, t<sub>k+1</sub>). The search uses these exact events; the finish may be fractional and need not equal an event. The prototype accepts integer inputs and represents completion arithmetic exactly with Fraction [6].

## IV Exact Search Methods

### A Reduce each window to static capacities

For each i < j, consider the window [t<sub>i</sub>,t<sub>j</sub>) and replace every edge rate by its minimum over the window, capped at the request maximum:

$$
c'_e(i,j)=\min\{M_{max},\min_{i\leq k<j}b_e[k]\}\tag{4}
$$

Any path with bottleneck B in this static graph supports rate B throughout the window. Its candidate finish is t<sub>i</sub> + D/B. It is feasible only when B > 0 and that finish is no later than t<sub>j</sub>. Because the finish decreases as the rate increases, the largest bottleneck satisfying the hop limit is sufficient for that window. A slower rate cannot improve its completion time.

### B Hop layer dynamic programming

Set H′ = min(H,n − 1). For the current capped capacities, W[h,v] is the largest bottleneck of an exactly h-edge walk from s to v. Zero denotes an unreachable state. Initialize W[0,s] = M<sub>max</sub> and W[0,v] = 0 for v ≠ s. For h ≥ 1,

$$
W[h,v]=\max_u\min\{W[h-1,u],c'_{(u,v)}\}\tag{5}
$$

The maximum is over predecessors u with (u,v) ∈ E; an empty maximum is zero. Take the maximum destination value over layers 1 through H′ and retain its layer index. Separate previous and current arrays prevent using extra edges within a layer. Predecessors indexed by layer and vertex recover the selected walk. Cycle removal produces a path with no more edges and no smaller bottleneck. Ties retain the first optimum; equality of returned routes between methods is unnecessary.

Algorithm 1 Event-window earliest completion

*Inputs G, interval capacities, request s d D H Mmax and events t*

```text
best ← NONE; H′ ← min(H,n−1)
for i = 0,…,K−1:
  if best exists and t[i]+D/Mmax ≥ best.finish: break
  c[e] ← Mmax for every edge e
  for j = i+1,…,K:
    c[e] ← min(c[e],b[e,j−1]) for every edge e
    (B,P) ← HopLayers(G,c,s,d,H′,Mmax)
    if B = 0: break
    f ← t[i]+D/B
    if f ≤ t[j]:
      if best is NONE or f < best.finish:
        best ← (P,B,t[i],f)
      break
    if best exists and f ≥ best.finish: break
return best, or INFEASIBLE if best is NONE
```

Algorithm 2 HopLayers

*Inputs G, capped edge capacities c, s, d, H′ and Mmax*

```text
prev[s] ← Mmax; prev[v≠s] ← 0; B ← 0
pred ← NONE for all layers and vertices
for h = 1,…,H′:
  curr[v] ← 0 for every vertex v
  for each edge (u,v) with prev[u]>0 and c[u,v]>0:
    z ← min(prev[u],c[u,v])
    if z > curr[v]:
      curr[v] ← z; pred[h,v] ← u
  if curr[d] > B: B ← curr[d]; h* ← h
  if B = Mmax or every curr value is zero: break
  prev ← curr
if B = 0: return (0,NONE)
recover P from (h*,d) through pred; erase cycles
return (B,P)
```

### C Threshold search with BFS

The comparator uses the same windows and capped rates but a different path search. Collect distinct positive edge rates. For a threshold r, retain edges with capacity at least r and run BFS from s, expanding at most H′ levels. BFS finds a path with the fewest edges in that subgraph [5]. The threshold is feasible exactly when d is reached within H′ edges. Feasibility is monotone as r decreases, so binary search returns the largest feasible rate and a supporting path.

An optimum positive bottleneck must be one of the capped edge values, making this finite threshold search exact. Both constrained methods use the same pruning. Their agreement therefore checks different path-search procedures but cannot independently validate the shared time-window reduction; the separate oracle in Section VI addresses that implementation risk.

### D Relaxed baseline

The unconstrained baseline U uses the same DP solver with H = n − 1. A walk can shed cycles without decreasing its bottleneck, so this bound removes the active hop restriction. Every constrained feasible reservation is also feasible for U, and U finishes no later on jointly accepted requests. This baseline measures the cost of the restriction. It is not a reconstruction of the Java reservation service in [1], nor an external performance baseline.

## V Correctness and Complexity

### A Exactness of the hop layers

**Lemma 1.** Equation (5) gives the largest capped bottleneck of every reachable exactly h-edge walk. The claim holds at h = 0 by initialization. Every h-edge walk ends in an edge (u,v) preceded by an (h − 1)-edge walk. Its bottleneck is the smaller of the prefix bottleneck and the final-edge capacity. Maximizing that value over all predecessors gives the recurrence, proving the claim by induction. Conversely, every positive update appends an actual edge to a represented prefix.

The maximum destination label over the permitted layers optimizes the bottleneck with at most H′ edges. Removing a repeated-vertex cycle from a recovered walk retains a valid s-to-d route, reduces hops, and cannot reduce its minimum edge rate. A simple route has at most n − 1 edges. Therefore restricting H to H′ loses no feasible optimum, and early termination on a label equal to M<sub>max</sub> is safe because no allowed rate can exceed that cap.

### B Completeness of event windows

**Lemma 2.** Some optimal reservation starts at an event boundary. Take any feasible reservation with start a inside [t<sub>i</sub>,t<sub>i+1</sub>) and duration δ. Shift the whole transfer left to t<sub>i</sub>, preserving route, rate, and duration. The newly included prefix lies in the same constant-capacity elementary interval as a; any overlap with the old reservation was already feasible. Removing the old suffix cannot hurt. The shifted reservation remains feasible and finishes no later, whether or not the new finish precedes a.

**Lemma 3.** An enumerated window supports a candidate no worse than that shifted reservation. Let f′ = t<sub>i</sub> + δ and let t<sub>j</sub> be the first boundary at or after f′. Extending the capacity check from f′ to t<sub>j</sub> crosses no capacity change. If f′ is itself a boundary, there is no extension. Thus the original route and rate remain supported over [t<sub>i</sub>,t<sub>j</sub>). The maximum capped bottleneck B for that window is at least the original rate, so t<sub>i</sub> + D/B ≤ f′ ≤ t<sub>j</sub>.

**Theorem.** Without pruning, the event-window algorithm returns an earliest feasible reservation or correctly reports infeasibility. Lemmas 2 and 3 ensure that enumeration contains a candidate no later than any feasible reservation. Lemma 1 or the threshold test finds its best permitted rate. Every accepted candidate lies within a window whose edge minima support its complete transfer, so it is feasible. These two directions establish optimality. Half-open intervals cover exact deadline and capacity-drop finishes; ties need not produce the same route.

### C Safe pruning

For one start event, extending the window cannot increase any edge minimum or the best permitted bottleneck. Candidate duration therefore cannot decrease. After the first feasible window for that start, a later window cannot improve its finish. If the current window has no positive route, a larger one cannot restore one. If its candidate finish already fails to improve best, later windows also fail. Finally, t<sub>i</sub> + D/M<sub>max</sub> is a lower bound on completion for that and every later start. These monotonic facts justify every break in Algorithm 1. They preserve optimality rather than approximate the search.

### D Search and storage bounds

There are K(K + 1)/2 windows before pruning. Updating their edge minima costs O(m) per extension. Hop layers, predecessor allocation, and recovery cost O(H′(n + m)) per window. The DP search therefore uses O(K²H′(n + m)) operations in the worst case. Pruning does not improve this upper bound. With q ≤ m distinct positive capped edge values, threshold sorting and binary-search BFS together cost O((n + m) log(q + 2)) per window.

DP working storage is O(H′n + n + m), including predecessors, rolling labels, and window minima. Adding the supplied interval matrix and events gives O(Km + K + H′n + n + m). Threshold/BFS working storage is O(n + m), in addition to the same input representation. Sorting and sweeping A raw change records adds O(A log(A + 1) + K(m + 1)) preprocessing. These are operation and storage bounds; exact rational comparisons additionally depend on integer bit lengths. Observed Python allocation constants need not follow the asymptotic ordering on small instances.

## VI Evaluation Methodology

### A Workloads and experimental factors

The completed study changes one factor at a time from n = 50, mean physical degree 4, background target R = 25, volume D = 200, and H = 4. Table I retains every planned range. Defaults count once, giving eleven distinct settings rather than a factorial product. Every setting uses seeds 0–9 and twenty distinct ordered endpoint pairs per seed, for 2,200 setting/request combinations. The methods receive identical frozen schedules and requests; only U relaxes H.

TABLE I  FACTOR RANGES AND DEFAULTS

| Factor | Values | Default |
| --- | --- | --- |
| Vertices n | 20, 50, 100 | 50 |
| Mean physical degree | 4, 8 | 4 |
| Background target R | 0, 25, 100 | 25 |
| Volume D | 50, 200, 500 | 200 |
| Hop limit H | 2, 4, 6, n − 1 | 4 |

For each topology seed, a connected random physical graph is constructed by first connecting each new vertex to an earlier vertex and then adding unique links to the requested mean degree. Each link becomes two directed edges with equal initial capacity drawn from {10,20,40}; the directions have separate reservable capacity. Shared links retain the same initial capacity in the degree comparison. All requests use horizon [0,100] and M<sub>max</sub> = 20.

A background proposal chooses distinct endpoints, start time in 0–89, duration in {10,20,30} clipped at 100, and rate in {5,10,20}. A booking is accepted only after finding a path supporting that rate throughout the entire proposed interval. Generation permits at most max(100,50R) proposals and records attempts and realized load. All targets were reached. The R = 0,25,100 settings use nested bookings. Hop and volume sweeps reuse the default schedules and endpoint pairs. Overall, the archive contains 40 physical graphs and 60 distinct schedules.

Separate seeded random streams govern topology, per-link initial capacity, booking proposals, and endpoints. The generator uses an integer-time dense representation to maintain background bookings, whose events are integers. The solver receives a compressed event representation and computes fractional finishes exactly. Independent reconstruction checks that the compressed capacities match the original physical capacities minus accepted bookings, with no negative residuals or overbooking. Test requests are evaluated separately and never committed.

### B Correctness checks

The constrained solvers pass 16 targeted cases covering the original example, exact boundary completion, rate caps, disconnection, zero capacity, ties, cycles, outages, and shifted horizons. They also agree with an independent exhaustive oracle on all 500 random cases on 4–8 vertices; 144 cases are feasible. The oracle enumerates simple paths and positive candidate rates, then scans maximal supporting time runs. It does not reuse event-window enumeration or hop-layer labels.

Seven pipeline tests include 45 further cases comparing the refined methods, the original unpruned solver, and pruning disabled. Additional small tests pass 400 monotonicity/lower-bound assertions, three cycle cases, and four invalid-input checks. For the full archive, an independent audit reconstructs all 60 schedules, checks all 6,600 records and 6,213 accepted reservations against original schedules, and passes 4,400 agreement/lower-bound assertions, 1,000 paired hop/volume assertions, and 400 nested-load assertions. No violation remains. These checks complement the proof and are not a claim of exhaustive testing on arbitrary large inputs.

### C Measurements and metrics

The recorded run used CPython 3.12.14, Linux x86-64, and an Intel Xeon Platinum 8573C virtual CPU, with one process. These main-study measurements were recorded in the initial ChatGPT workspace; the later local extension run is documented separately. Each method receives one warm-up, three interleaved timed calls, and one separate warmed allocation call per query. Method order rotates across seed, query, and repeat. Runtime uses the median of the three calls, with perf_counter_ns as the clock. Across the study there are 19,800 timed calls and 6,600 separate allocation calls.

Generation, normalization, input audits, and memory tracing are outside the timed region. Window updates, method-specific structures, path search, reconstruction, and exact arithmetic are inside. Memory uses a fresh tracemalloc session [7] around the separate solver call, reporting its peak additional traced Python allocations in KiB. Inputs are already allocated. This metric excludes input storage and is neither process RSS nor total RAM. The BFS implementation constructs adjacency inside the measured call; reusing it could change both comparisons.

Acceptance uses all 200 requests per setting. For jointly accepted requests, define elapsed completion C = t<sub>e</sub> − t<sub>E</sub> and penalty

$$
\Delta=100(C_H-C_U)/C_U\ \%\tag{6}
$$

Rejections are counted separately and never assigned zero penalty. Runtime and allocation summaries include feasible and infeasible queries. Selected rate, hop count, and completion summaries are conditional on acceptance. The hop comparison additionally uses the same 71 requests accepted at every tested H, avoiding changes in the accepted subset.

For runtime uncertainty, compute DP/BFS ratios for matched queries and take their median within each seed. Bootstrap the median of those ten seed summaries using 5,000 whole-seed resamples with seed 7301, following the resampling principle in [8]. The percentile intervals are exploratory with ten clusters. Timing repeats are not independent requests, and eleven comparisons do not establish a universal or multiplicity-adjusted superiority claim. A short timing pilot estimated cost before the full run; it did not remove settings or seeds.

## VII Results

### A Exactness and the cost of limiting hops

DP and threshold/BFS have identical acceptance and optimum finish on every one of the 2,200 cases. Table II reports all eleven settings, each with 200 queries. Its paired completion-penalty denominator equals the DP/BFS accepted count because U accepts every query they accept. At the default, the constrained methods accept 194 queries while U accepts 200. Median penalty is 0%, mean penalty is 30.1%, and maximum penalty is 490%. The median alone conceals a substantial tail among accepted queries.

Acceptance increases from 71/200 at H = 2 to 194/200 at H = 4 and 200/200 at H = 6. Fig. 2 separates this admission effect from completion on the fixed accepted cohort. The same 71 queries have mean finishes of 15.92, 11.74, 10.99, and 10.99 at H = 2,4,6,49. Their median finish is 10 in every setting, again showing why a median alone is insufficient. Equality at H = 6 and 49 describes this sample and does not establish six hops as generally sufficient.

At n = 100, constrained acceptance falls to 171/200 while U still accepts 200, giving a paired mean penalty of 41.6%. Increasing mean degree to 8 yields 200/200 acceptance and zero completion penalty in this sample. Higher connectivity offers more alternatives within the same hop budget. The volume-500 setting has 191 constrained acceptances and 199 for U: some requests cannot meet the horizon even after the hop restriction is relaxed.

TABLE II  ACCEPTANCE AND PAIRED COMPLETION PENALTY

| Setting | DP/BFS accepted | U accepted | Mean Δ % |
| --- | --- | --- | --- |
| Default | 194 | 200 | 30.1 |
| n = 20 | 200 | 200 | 3.9 |
| n = 100 | 171 | 200 | 41.6 |
| Degree = 8 | 200 | 200 | 0.0 |
| R = 0 | 194 | 200 | 23.2 |
| R = 100 | 192 | 200 | 53.0 |
| D = 50 | 194 | 200 | 24.2 |
| D = 500 | 191 | 199 | 27.0 |
| H = 2 | 71 | 200 | 47.9 |
| H = 6 | 200 | 200 | 5.2 |
| H = 49 | 200 | 200 | 0.0 |

![Fig. 2. Hop-limit effects. Acceptance uses all 200 matched requests. Mean finish uses the same 71 requests accepted at every H. Finishes equal elapsed completion because tE = 0.](assets/paper/hop_effect.png)

### B Runtime and additional allocations

Threshold/BFS has lower median runtime in all eleven settings (Table III). At the default, DP takes 0.243 ms with IQR 0.108–0.502 ms; BFS takes 0.128 ms with IQR 0.076–0.238 ms. The median seed-level paired runtime ratio is 1.67, with exploratory 95% bootstrap interval 1.60–1.97 (Fig. 3). This paired statistic differs from dividing the two aggregate medians. All runtime summaries include rejected queries as well as accepted ones.

TABLE III  MEDIAN RUNTIME AND SEPARATE PEAK ALLOCATIONS

| Setting | DP ms | BFS ms | DP KiB | BFS KiB |
| --- | --- | --- | --- | --- |
| Default | 0.243 | 0.128 | 6.0 | 21.5 |
| n = 20 | 0.058 | 0.050 | 3.5 | 10.4 |
| n = 100 | 0.694 | 0.336 | 10.0 | 44.5 |
| Degree = 8 | 0.230 | 0.152 | 8.0 | 41.2 |
| R = 0 | 0.052 | 0.038 | 5.1 | 20.9 |
| R = 100 | 0.554 | 0.297 | 6.4 | 21.9 |
| D = 50 | 0.069 | 0.056 | 5.6 | 21.3 |
| D = 500 | 0.619 | 0.325 | 6.0 | 21.5 |
| H = 2 | 0.787 | 0.606 | 4.6 | 21.0 |
| H = 6 | 0.179 | 0.106 | 6.0 | 21.5 |
| H = 49 | 0.176 | 0.098 | 6.0 | 21.5 |

![Fig. 3. Paired DP/BFS runtime ratios. Points are medians of ten seed summaries; bars are exploratory 95% whole-seed bootstrap intervals. Values above 1 favor BFS.](assets/paper/runtime_ratio.png)

DP has lower median additional traced heap in all settings. At the default the values are approximately 6.0 KiB for DP and 21.5 KiB for BFS. The difference is about the measured implementation: the adjacency representation is rebuilt by BFS, and the rate cap and early stopping keep many DP layers small or unallocated. It does not contradict the larger worst-case predecessor-storage bound for DP, and it cannot be interpreted as total-memory superiority.

### C Why a tighter bound can take longer

The H = 2 setting takes longer than H = 4 or H = 6 even though it permits fewer DP layers. Untimed diagnostics over the same 200 queries find median examined-window counts of 37,5,3,3 at H = 2,4,6,49. Tight limits often prevent a good early route, delaying pruning and requiring more windows. A per-window complexity argument alone therefore does not predict the complete search time.

Increasing background targets from 0 to 25 to 100 changes K from 1 to 34–45 to 80–90 while also reducing available capacity. Runtime rises, but this sweep mixes event count, congestion, feasibility, and pruning. It is not an isolated experiment on K and does not demonstrate an empirical quadratic law. The worst-case bound follows from the analysis, independently of these measurements.

## VIII Discussion and Limitations

The results answer RQ1 through complementary forms of evidence: a proof for the stated mathematical model, agreement with a different small-instance oracle, and audits of the recorded large-instance outputs. DP/BFS agreement alone is insufficient because the implementations share window handling and pruning. The oracle’s different path-and-time search and boundary cases reduce the chance that a shared implementation error would go unnoticed. Finite tests still cannot establish correctness beyond the assumptions in the proof.

For RQ2, the paired hop sweep demonstrates both rejected requests and increased completion among a fixed accepted cohort. It measures individual-request feasibility over frozen schedules, not the acceptance of a stream whose earlier choices change later capacity. No claim is made that maximizing each transfer’s immediate rate maximizes long-run network utilization. That question requires an admission policy and a separate sequential study.

For RQ3, the limited set of positive capped capacities, {5,10,15,20}, makes threshold search inexpensive. The benchmark does not cover continuously varying or highly diverse rate levels, very large graphs, or adversarial event schedules. The ten seeds and synthetic connected graphs provide reproducible coverage rather than a representative operational traffic sample. Shared virtual-CPU scheduling, Python object allocation, garbage collection, and rational arithmetic also affect small runtime measurements.

Preprocessing and memory scope are material comparison choices. BFS constructs adjacency during a call, whereas the archived capacity matrix already exists for both methods. A common cached representation could narrow the allocation and runtime differences. Conversely, tracemalloc excludes those already allocated inputs, whose storage grows with K and m. Production provisioning would also include signaling, setup, propagation, capacity uncertainty, cancellation, and concurrency costs absent from the model.

The most useful extensions follow from these specific limitations: vary the number of distinct rate levels, compare shared preprocessing, isolate K while controlling load, and test recognized topology or traffic traces. These would examine generality rather than repair an unresolved discrepancy in the completed matrix. The present data do not justify a novel-routing claim, a universal memory advantage, or a production scalability guarantee. Instructor feedback should determine which extension best fits the final course-paper claims.

## IX Conclusion

This study integrates explicit hop enforcement with event-window search for earliest completion of a fixed-volume advance reservation. Hop-layer DP and threshold/BFS are exact under the fixed-path, constant-rate model, with boundary-aware reasoning and safe pruning. The full eleven-setting study retains ten seeds and twenty queries per setting and seed. Both constrained methods agree on every case, supported by independent small-instance and archive checks. Hop limits can reject feasible unconstrained requests and increase completion time even when the median penalty is zero. BFS has lower median runtime in all tested settings, while DP allocates less additional traced heap in this implementation. The defensible result is a reproducible comparison of exact methods and the cost of the hop constraint, with broader performance conclusions left to targeted further evaluation.

## Code and Data Availability

The private project repository [9] contains the source, tests, protocol, archived bookings, exact rational answers, raw timing repeats, allocation peaks, summaries, and independent verification. The study is identified by commit 52f6f7c31562 and directory results/full_2026-11-14. The manifest records the four exact source SHA-256 hashes and environment. Reproduction commands are in the README and experiment guide. Recomputed exact outcomes should agree; clock times may vary. The earlier pilot is retained separately, and neither that pilot nor the paper figures replace any full-study setting.

## AI Assistance Statement

I used ChatGPT and Claude during this project to clarify the assignment requirements, understand and refine the algorithms and correctness argument, and discuss experimental design and results. Their assistance also included code development, initial experiment execution, analysis, and drafting and revising report text. I am responsible for understanding and explaining the methods, reviewing the code and results, and the final submission.

I ran the full extension study on my computer on November 16, 2026 using python extension_study.py --mode full --out reproduced_extensions. It used CPython 3.12.2 on 64-bit Windows 11, a Dell Latitude 5440 with an Intel Core i5-1345U and 16 GB RAM, and completed in 206.4 seconds. The 2,400 timed-request outcomes and 1,000 heuristic-baseline records match the archived extension study apart from timing measurements. The tables and figures in this draft retain the November 14 main-study measurements.

## References

[1] M. Balman, E. Chaniotakis, A. Shoshani, and A. Sim, “A flexible reservation algorithm for advance network provisioning,” in Proc. 2010 Int. Conf. High Performance Computing, Networking, Storage and Analysis, New Orleans, LA, USA, 2010, pp. 1–11, doi: 10.1109/SC.2010.4.

[2] E.-S. Jung, Y. Li, S. Ranka, and S. Sahni, “An evaluation of in-advance bandwidth scheduling algorithms for connection-oriented networks,” in Proc. Int. Symp. Parallel Architectures, Algorithms, and Networks, 2008, pp. 133–138, doi: 10.1109/I-SPAN.2008.34.

[3] Z. Wang and J. Crowcroft, “Quality-of-service routing for supporting multimedia applications,” IEEE J. Sel. Areas Commun., vol. 14, no. 7, pp. 1228–1234, Sep. 1996, doi: 10.1109/49.536364.

[4] R. Bellman, “On a routing problem,” Quart. Appl. Math., vol. 16, no. 1, pp. 87–90, Apr. 1958, doi: 10.1090/qam/102435.

[5] E. Demaine, J. Ku, and J. Solomon, “Lecture 9: Breadth-first search,” 6.006 Introduction to Algorithms, MIT OpenCourseWare, Spring 2020. Accessed: Nov. 14, 2026. [Online]. Available: https://ocw.mit.edu/courses/6-006-introduction-to-algorithms-spring-2020/resources/mit6_006s20_lec9/

[6] Python Software Foundation, “fractions—Rational numbers,” Python 3.12 Documentation. Accessed: Nov. 14, 2026. [Online]. Available: https://docs.python.org/3.12/library/fractions.html

[7] Python Software Foundation, “tracemalloc—Trace memory allocations,” Python 3.12 Documentation. Accessed: Nov. 14, 2026. [Online]. Available: https://docs.python.org/3.12/library/tracemalloc.html

[8] B. Efron, “Bootstrap methods: Another look at the jackknife,” Ann. Statist., vol. 7, no. 1, pp. 1–26, Jan. 1979, doi: 10.1214/aos/1176344552.

[9] C. Mmojekwu, “CSC500 reservation prototype and full evaluation,” GitHub, commit 52f6f7c31562c1ba3ba8f08e76c0143593fc969c, 2026. Private repository. [Online]. Available: https://github.com/CyrilScript/CSC500/tree/52f6f7c31562c1ba3ba8f08e76c0143593fc969c
