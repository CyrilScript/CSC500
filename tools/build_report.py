"""Build the updated Word report and its readable Markdown counterpart.

Requires requirements-report.txt; these packages are not needed for experiments.
"""
from pathlib import Path
import argparse
import hashlib
import json
import re
import report_format as fmt

ROOT=Path(__file__).resolve().parents[1]
p0,h0,t0,c0,m0=fmt.p,fmt.h,fmt.table,fmt.code,fmt.mathline
doc=fmt.doc
Inches=fmt.Inches
sub,sup,frac=fmt.sub,fmt.sup,fmt.frac
page=fmt.page
markdown=[]
suppress=False


def plain(text):
    return text.replace('<b>','**').replace('</b>','**').replace('<i>','*').replace('</i>','*')


def p(text='',style=None,after=4,before=0):
    x=p0(text,style,after,before)
    if text and not suppress:
        if style=='Title':markdown.append('# '+plain(text).replace('\n',' '))
        elif style and style.startswith('Heading '):markdown.append('#'*(int(style[-1])+1)+' '+plain(text))
        else:markdown.append(plain(text))
        markdown.append('')
    return x


def h(text,level=1):return p(text,'Heading '+str(level))


def table(headers,rows,widths):
    result=t0(headers,rows,widths)
    markdown.append('| '+' | '.join(map(str,headers))+' |')
    markdown.append('| '+' | '.join('---' for _ in headers)+' |')
    markdown.extend('| '+' | '.join(plain(str(v)).replace('|','\\|') for v in row)+' |' for row in rows)
    markdown.append('')
    return result


def code(lines):
    global suppress
    suppress=True;c0(lines);suppress=False
    markdown.extend(['```text',*lines,'```',''])


def mathline(parts,latex):
    result=m0(parts)
    markdown.extend(['$$',latex,'$$',''])
    return result


def build(out):
    results=ROOT/'results/full_2026-11-14'
    manifest=json.loads((results/'manifest.json').read_text())
    for name,expected in manifest['protocol']['source_sha256'].items():
        assert hashlib.sha256((ROOT/name).read_bytes()).hexdigest()==expected
    full=json.loads((results/'summary.json').read_text())
    extra=json.loads((results/'additional_analysis.json').read_text())
    verification=json.loads((results/'verification.json').read_text())
    assert verification['request_setting_combinations']==2200 and verification['violations']==0
    by={(r['setting'],r['method']):r for r in full['summary']}
    default=by['default','dp'];bfs=by['default','bfs'];unc=by['default','unconstrained']

    title=p('Earliest Completion Network Reservation\nwith a Maximum Hop Constraint','Title',after=5)
    title.alignment=fmt.WD_ALIGN_PARAGRAPH.CENTER
    meta=p('Research Progress Report 2   |   CSC 500   |   Cyril Mmojekwu\nNovember 14, 2026',after=7)
    meta.alignment=fmt.WD_ALIGN_PARAGRAPH.CENTER
    h('1 Refined Algorithm and Technical Approach')
    p('The prototype and the main planned evaluation are complete. The study now includes feasible background reservations, independent schedule audits, all 11 planned settings with ten seeds and twenty queries each, and separate runtime and memory measurements. The exact constrained solvers agree on all 2,200 cases. Threshold/BFS is faster in the tested settings, while hop-layer DP allocates less additional Python heap. The remaining work is interpretation, instructor feedback, and preparation of the IEEE paper and presentation.')
    p('<b>Model.</b> Inputs are a directed graph G = (V, E), n vertices, m edges, distinct endpoints s and d, volume D > 0, rate cap M<sub>max</sub> > 0, integer H ≥ 1, a horizon [t<sub>E</sub>, t<sub>L</sub>], and known nonnegative piecewise-constant residual capacities b<sub>e</sub>(t). The output is a reservation (P, M, t<sub>s</sub>, t<sub>e</sub>) or INFEASIBLE. One hop is one edge. The objective and constraints are')
    mathline([sub('min','P, M, tₛ, tₑ'),' ',sub('t','e'),';    0 < M ≤ ',sub('M','max'),',    |P| ≤ H,'],r'\min_{P,M,t_s,t_e} t_e;\quad 0<M\leq M_{max},\quad |P|\leq H,')
    mathline([sub('t','E'),' ≤ ',sub('t','s'),' < ',sub('t','e'),' ≤ ',sub('t','L'),',    M(',sub('t','e'),' − ',sub('t','s'),') = D,'],r't_E\leq t_s<t_e\leq t_L,\quad M(t_e-t_s)=D,')
    mathline(['M ≤ ',sub('b','e'),'(t)    ∀ e ∈ P,    ∀ t ∈ [',sub('t','s'),', ',sub('t','e'),').'],r'M\leq b_e(t)\quad \forall e\in P,\quad\forall t\in[t_s,t_e).')
    p('Each transfer uses one fixed path and a constant rate without interruption. Existing reservations remain fixed. Propagation, setup time, capacity uncertainty, and competing newly admitted queries are excluded. Half-open intervals permit completion exactly when capacity drops. The prototype uses integer input times, volumes, and rates, with exact rational finishes.')
    p('<b>Evolution and response to feedback.</b> The proposal specified a hop constraint without a mechanism to enforce it. Report 1 introduced hop-indexed labels, an independent oracle, and explicit test factors. This report completes the boundary proof, separates working memory from input storage, gives the full HopLayers procedure, and reuses the original example. The new implementation caps labels at the request limit and applies safe pruning. These changes are validated against the earlier unpruned solver and oracle; they preserve the completion objective.')
    p('Balman et al. describe event-based reservation and reachable-node hop filtering [1]. Here, the route itself is constrained in every window. The method adapts Bellman’s layered relaxation structure [2]; threshold search with BFS [3] is an exact comparator. The contribution is explicit integration, correctness analysis, and measured tradeoffs, rather than a claim that hop limits or dynamic programming are new.')
    p('Let t<sub>0</sub> = t<sub>E</sub> < ⋯ < t<sub>K</sub> = t<sub>L</sub> contain every capacity event. For [t<sub>i</sub>, t<sub>j</sub>), cap each edge’s minimum residual capacity at M<sub>max</sub>, obtaining c′<sub>e</sub>. W[h, v] is the largest capped bottleneck of an exactly h-edge walk. Set W[0, s] = M<sub>max</sub>, other initial values to 0, and H′ = min(H, n − 1). Unreachable states and an empty maximum are 0.')
    mathline(['W[h, v] = ',sub('max','(u,v) ∈ E'),' min{W[h − 1, u], ',sub('c′','(u,v)'),'} .'],r'W[h,v]=\max_{(u,v)\in E}\min\{W[h-1,u],c^{\prime}_{(u,v)}\}.')

    page();h('Algorithm Pseudocode and Correctness',2)
    p('Algorithm 1   EarliestCompletion',after=2)
    code(['best ← NONE; H′ ← min(H, n − 1)',
          'for i = 0, …, K − 1:',
          '    if best exists and t[i] + D/Mmax ≥ best.finish: break',
          '    c[e] ← Mmax for every edge',
          '    for j = i + 1, …, K:',
          '        c[e] ← min(c[e], capacity[e, j − 1]) for every edge',
          '        (B, P) ← HopLayers(G, c, s, d, H′, Mmax); if B = 0: break',
          '        finish ← t[i] + D/B',
          '        if finish ≤ t[j]: update best ← (P, B, t[i], finish) if earlier; break',
          '        if best exists and finish ≥ best.finish: break',
          'return best, or INFEASIBLE if best = NONE'])
    p('Algorithm 2   HopLayers with inputs G c s d H′ Mmax',after=2,before=4)
    code(['prev[s] ← Mmax; prev[v ≠ s] ← 0; all pred ← NONE; B ← 0',
          'for h = 1, …, H′:',
          '    curr[v] ← 0 for every vertex v',
          '    for each edge (u, v) with prev[u] > 0 and c[u, v] > 0:',
          '        x ← min(prev[u], c[u, v])',
          '        if x > curr[v]: curr[v] ← x; pred[h, v] ← u',
          '    if curr[d] > B: B ← curr[d]; h* ← h',
          '    if B = Mmax or every curr value is 0: break',
          '    prev ← curr',
          'if B = 0: return (0, NONE)',
          'recover from (h*, d) through pred; erase cycles; return (B, P)'])
    p('<b>Layer invariant.</b> Every h-edge walk is a prefix of h − 1 edges plus its final edge. Taking their smaller capacity and maximizing over predecessors proves W by induction. The largest destination label over allowed layers enforces at most H edges. Removing cycles cannot lower its bottleneck; a simple optimum uses at most n − 1 edges. Separate prev/curr arrays prevent mixing layers.',before=4)
    p('<b>Event-window completeness.</b> For any feasible start a inside [t<sub>i</sub>, t<sub>i+1</sub>), shift the same duration to t<sub>i</sub>. The added prefix has the capacities at a, while the retained overlap was already feasible; the new finish f′ is no later. Let t<sub>j</sub> be the first event at or after f′. Extending the check to t<sub>j</sub> adds no capacity change; if f′ is an event, no extension occurs. This enumerated window supports at least the original rate. Its best capped rate therefore finishes no later. Every accepted candidate fits its checked window, proving optimality or correct infeasibility, including exact event/deadline finishes and ties.')
    p('<b>Pruning.</b> Enlarging a window cannot increase its edge minima or best rate. Stop a start after its first feasible window, a disconnected window, or a candidate unable to improve best. Later starts cannot improve best when t<sub>i</sub> + D/M<sub>max</sub> already meets it. Reaching the rate cap is optimal for a fixed window. Retain the first tied optimum.')
    p('<b>Complexity.</b> There are K(K + 1)/2 possible windows. DP costs O(K<sup>2</sup>H′(n + m)) search operations in the worst case, including updates and recovery. Working space is O(H′n + n + m); including interval capacities and events gives O(Km + K + H′n + n + m). Sorting/sweeping A raw capacity-change records adds O(A log(A + 1) + K(m + 1)) preprocessing. Threshold/BFS costs O((n + m) log(q + 2)) per window for q distinct positive capped capacities, including sorting. Pruning preserves these worst-case upper bounds; exact rational arithmetic adds bit costs.')

    page();h('2 Implementation Progress and Validation')
    p('The standard-library implementation runs in CPython 3.12.14 on a Linux x86-64 workspace with an Intel Xeon Platinum 8573C virtual CPU, using one process. fractions.Fraction gives exact completion comparisons [4]. Runtime and tracemalloc peak allocations [5] are measured separately. These are workspace measurements, not measurements from my laptop.')
    table(['Component','Status','Evidence'],[
        ['Exact solvers','Complete','Capped hop layers, threshold/BFS, predecessor paths, safe pruning'],
        ['Workload pipeline','Complete','Feasible bookings; event matrix; conservation and no-overbooking audit'],
        ['Main evaluation','Complete','11 settings, 10 seeds, 20 queries; runtime and memory'],
        ['Reproducibility','Complete','Source hashes, raw repeats, archived bookings, independent verifier'],
        ['IEEE paper and slides','Partial','Technical and results text drafted here; integrated paper and slides pending']
    ],[1.55,.80,4.51])
    p('<b>Correctness evidence.</b> The refined solvers passed 16 targeted cases and matched the independent simple-path oracle on all 500 random instances on 4–8 vertices; 144 were feasible. The same suite passed 400 monotonicity/lower-bound assertions, three cycle cases, and four invalid-input checks. Seven pipeline tests passed, including 45 additional cases comparing refined DP, BFS, pruning disabled, the original unpruned solver, and the oracle.')
    p('The full study contains 6,600 method records. The two constrained methods agree on all 2,200 request/setting cases. An independent archive audit reconstructs all 60 schedules from physical capacities and bookings and checks all 6,213 accepted reservations against the original dense schedule. It also passes 4,400 agreement/lower-bound assertions, 1,000 paired hop/volume assertions, and 400 nested-load assertions, with zero violations.')
    p('<b>Debugging and scope checks.</b> The pipeline rejects invalid requests, prevents division by unreachable rates, tests exact boundary finishes and outages, and detects deliberately corrupted bookings. Archived hashes protect the experiment’s source identity. The oracle searches paths and maximal supporting time runs rather than reusing event-window enumeration. No unresolved discrepancy remains in these checks.')
    im=p('',after=1);im.alignment=fmt.WD_ALIGN_PARAGRAPH.CENTER
    shape=im.add_run().add_picture(str(fmt.WORK/'graph.png'),width=Inches(6.45))
    shape._inline.docPr.set('descr','Four directed edges: s to a, s to b, b to a, and a to d. The s to a capacity rises from 4 to 8 at time 2. All others are 10.')
    markdown.extend(['![The Report 1 network](assets/graph.png)',''])
    p('Figure 1   The original Report 1 network. Rate s → a rises from 4 to 8 at time 2; other rates are 10 data units per time unit.','Caption',after=3)
    table(['Window','Rate with H = 2','Finish for D = 24','Outcome'],[
        ['[0, 2)','4','6','Outside window'],['[0, 10)','4','6','Feasible'],['[2, 10)','8','5','Selected']
    ],[1.15,1.60,1.75,2.36])
    p('With M<sub>max</sub> = 10 and horizon [0, 10], the code returns (s → a → d, 8, 2, 5). With H = 3, it returns s → b → a → d at rate 10 from 0 to 12/5. Rejecting that unconstrained route alone would miss the valid two-hop solution.')

    page();h('3 Evaluation Methodology and Experimental Design')
    p('<b>Research questions.</b> RQ1 asks whether the implementation returns exact feasible optima. RQ2 measures the cost of the hop limit in acceptance and completion. RQ3 compares runtime and additional Python heap as topology, background load, volume, and H change. The independent oracle supports RQ1; the completed paired study addresses RQ2–RQ3.')
    table(['Factor','Values retained','Default'],[
        ['Vertices n','20, 50, 100','50'],['Mean physical degree','4, 8','4'],
        ['Background target','0, 25, 100','25'],['Data volume D','50, 200, 500','200'],
        ['Hop limit H','2, 4, 6, n − 1','4']
    ],[2.38,2.90,1.58])
    p('One factor changes from the default at a time, yielding 11 unique settings. All use horizon [0, 100], M<sub>max</sub> = 20, seeds 0–9, and twenty distinct ordered endpoint pairs per seed: 2,200 request/setting combinations. Identical schedules and queries go to constrained DP and threshold/BFS. The relaxed baseline is the same DP solver with H = n − 1; it is not a reproduction of the implementation in [1]. No test query is committed into a schedule.')
    p('<b>Workloads.</b> A connected random physical graph is converted into two directed edges per link, with physical rates {10, 20, 40}. Each direction has its own capacity. The generator proposes a start in 0–89, duration {10, 20, 30} clipped to the horizon, and rate {5, 10, 20}; it admits a background booking only after finding a path supporting the entire interval. It records attempts, realized bookings, utilization, and K. All targets were reached. The study has 40 physical graphs and 60 frozen schedules. The load sweep uses nested bookings; hop/volume sweeps reuse the same schedules and endpoint pairs.')
    p('<b>Metrics.</b> Acceptance includes all 200 queries per setting. Completion penalty is 100(C<sub>H</sub> − C<sub>U</sub>)/C<sub>U</sub>, where C = t<sub>e</sub> − t<sub>E</sub>, on jointly accepted queries; report that denominator and rejection counts. Rate, hops, and finish summaries are conditional on acceptance. Runtime and allocation summaries include accepted and rejected queries. Memory is peak additional traced Python allocations in KiB, excluding the already built inputs; it is not total process RAM.')
    p('<b>Measurement.</b> Each method gets one warm-up, three interleaved timed calls with rotated method order, and one separate memory call per query. Use the median timed call; generation, normalization, input audits, and memory tracing are excluded from timing. The solver includes window updates, method-specific structures, path search, reconstruction, and rational arithmetic. There are 19,800 timing calls and 6,600 memory calls. Report per-query median/IQR and seed variation. Exploratory 95% bootstrap intervals [6] use 5,000 resamples of ten seed-level paired DP/BFS summaries; timing repeats are not independent trials.')
    p('<b>Reproducibility.</b> Archive the four source SHA-256 hashes, environment, physical capacities and accepted bookings, exact rational outcomes, raw timing repeats, and allocation peaks. Separate RNG streams control topology, capacities, bookings, and endpoints. The verifier reconstructs schedules independently of RNG state. Completed-seed checkpoints permit resumption only with matching source and protocol. The timing pilot did not replace or remove any full-study setting.')

    page();h('4 Results and Interpretation')
    p('The complete study was executed on November 14, 2026. Table 1 changes only the named factor from the default. DP and BFS have identical acceptance and optimum finish on every case. U denotes the relaxed DP baseline. All rows retain 200 queries.')
    p('Table 1   Full evaluation with separately measured runtime and allocations','Caption',after=3)
    labels={'default':'Default','nodes_20':'n = 20','nodes_100':'n = 100','degree_8':'Degree = 8','background_0':'R = 0','background_100':'R = 100','volume_50':'D = 50','volume_500':'D = 500','hops_2':'H = 2','hops_6':'H = 6','hops_unbounded':'H = 49'}
    rows=[]
    for name,label in labels.items():
        d,b,u=(by[name,m] for m in ('dp','bfs','unconstrained'))
        rows.append([label,d['accepted'],u['accepted'],f"{d['mean_penalty_percent']:.1f}",f"{d['median_ms']:.3f}",f"{b['median_ms']:.3f}",f"{d['median_peak_KiB']:.1f}",f"{b['median_peak_KiB']:.1f}"])
    table(['Setting','Accept','U accept','Mean Δ %','DP ms','BFS ms','DP KiB','BFS KiB'],rows,[1.26,.70,.70,.80,.78,.78,.72,1.12])
    p('R is the background-booking target. Δ is mean completion penalty on jointly accepted queries. Runtime is the median of per-query medians. KiB is median peak additional Python allocations, measured separately. Conditional subsets differ across rows; rejections are not zero penalties. All three methods’ full statistics, including U, are in summary.csv.')
    p('<b>Hop-limit cost.</b> Acceptance rises from 71/200 at H = 2 to 194/200 at H = 4 and 200/200 at H = 6. For the same 71 requests accepted at every H, mean finishes are 15.92, 11.74, 10.99, and 10.99 for H = 2, 4, 6, and 49. This fixed cohort demonstrates the completion cost without changing the accepted subset. At the default, the median penalty is 0%, but the mean is 30.1% and the maximum is 490%; the median alone hides a long tail.')
    pair=next(x for x in full['paired_runtime'] if x['setting']=='default')
    p('<b>Runtime and memory.</b> BFS has lower median runtime in all 11 settings. At the default, DP is '+f"{default['median_ms']:.3f}"+' ms (IQR '+f"{default['q25_ms']:.3f}–{default['q75_ms']:.3f}"+'), versus BFS '+f"{bfs['median_ms']:.3f}"+' ms (IQR '+f"{bfs['q25_ms']:.3f}–{bfs['q75_ms']:.3f}"+'). The median seed-level paired DP/BFS ratio is '+f"{pair['median_seed_paired_DP_over_BFS']:.2f}"+' with exploratory 95% interval '+f"{pair['bootstrap95_low']:.2f}–{pair['bootstrap95_high']:.2f}"+'. DP allocates about 6.0 KiB versus BFS 21.5 KiB in this implementation; shared preprocessing could change that comparison.')
    p('<b>Why fewer hops can take longer.</b> Untimed diagnostics show median examined windows of 37, 5, 3, and 3 for H = 2, 4, 6, and 49 on the matched requests. A tighter bound can prevent a good route and delay pruning despite fewer layers. Increasing background targets from 0 to 25 to 100 changes K from 1 to 34–45 to 80–90. Its runtime trend therefore mixes reservation load and event count; it does not prove a fitted quadratic law.')

    page();h('5 Remaining Challenges and Limitations')
    p('<b>Generality.</b> The full planned evaluation is complete, but the workloads are synthetic. Their positive capped rates are only {5, 10, 15, 20}, favoring threshold search. Ten seeds provide limited coverage, and the bootstrap intervals are exploratory. Shared virtual CPU scheduling and Python arithmetic affect timing. The study excludes real traffic traces, reservation uncertainty, setup costs, and joint admission of competing queries.')
    p('<b>Interpretation and comparison.</b> DP and BFS share window handling and pruning, so their agreement alone cannot prove event completeness. The independent path/time oracle and boundary proof address that risk on small networks. BFS constructs an adjacency list per call; caching it could reduce both time and allocations. Input matrices are excluded from traced working allocations, and their storage still grows with K and m. These results support an implementation-specific tradeoff, not universal DP memory superiority or production scalability.')
    p('<b>Research contribution and failed alternatives.</b> Selecting one unconstrained widest route and rejecting it can miss feasible shorter alternatives, as Figure 1 shows. Minimum-hop routing may miss a faster wider route still inside H. The defensible contribution is exact hop enforcement in the reservation model, a boundary-aware correctness argument, and reproducible comparison with an exact constrained alternative. The evidence does not support a claim that DP is faster than threshold/BFS. Any broader novelty claim requires deeper literature comparison.')
    h('6 Final Research Paper and Completion Plan')
    p('The algorithm, implementation, main experiment matrix, raw records, audits, and results analysis are complete. This report drafts the model, methods, proof, and results for the paper. The integrated 6–8 page IEEE manuscript and Week 15 slides remain pending. Writing can proceed now; additional experiments should answer a specific issue raised by feedback rather than substitute for the completed main study.')
    table(['Remaining task','Target','Expected deliverable'],[
        ['Review source and submit Report 2','Nov 15','Checked explanation, results, AI-use statement, and submission'],
        ['Seek research feedback','Nov 16–20','Feedback on contribution, fair comparison, evidence, and limitations'],
        ['Address feedback','Nov 21–23','Focused analysis or reruns only where justified'],
        ['Integrate IEEE paper','Nov 24–27','Complete 6–8 page draft with figures and checked citations'],
        ['Prepare presentation','By Nov 29','Original example, algorithm, results, and defense rehearsal'],
        ['Finalize paper','Week 16','Revised paper by the official course deadline']
    ],[2.16,1.02,3.68])
    p('<b>Feedback requested.</b> Is the contribution framed appropriately as exact integration and empirical tradeoffs? Are the four-rate synthetic workloads and the per-call preprocessing comparison sufficient for the paper’s claims? Which targeted extension, if any, would most strengthen the evidence? The course’s published presentation and paper deadlines govern final submission.')

    page();h('7 References')
    refs=[
        '[1] M. Balman, E. Chaniotakis, A. Shoshani, and A. Sim, “A flexible reservation algorithm for advance network provisioning,” in <i>Proc. 2010 Int. Conf. High Performance Computing, Networking, Storage and Analysis</i>, New Orleans, LA, USA, 2010, pp. 1–11, doi: 10.1109/SC.2010.4.',
        '[2] R. Bellman, “On a routing problem,” <i>Quarterly of Applied Mathematics</i>, vol. 16, no. 1, pp. 87–90, Apr. 1958, doi: 10.1090/qam/102435.',
        '[3] E. Demaine, J. Ku, and J. Solomon, “Lecture 9: Breadth-first search,” <i>6.006 Introduction to Algorithms</i>, MIT OpenCourseWare, Spring 2020. Accessed: Nov. 14, 2026. [Online]. Available: https://ocw.mit.edu/courses/6-006-introduction-to-algorithms-spring-2020/resources/mit6_006s20_lec9/',
        '[4] Python Software Foundation, “fractions—Rational numbers,” <i>Python 3.12 Documentation</i>. Accessed: Nov. 14, 2026. [Online]. Available: https://docs.python.org/3.12/library/fractions.html',
        '[5] Python Software Foundation, “tracemalloc—Trace memory allocations,” <i>Python 3.12 Documentation</i>. Accessed: Nov. 14, 2026. [Online]. Available: https://docs.python.org/3.12/library/tracemalloc.html',
        '[6] B. Efron, “Bootstrap methods: Another look at the jackknife,” <i>The Annals of Statistics</i>, vol. 7, no. 1, pp. 1–26, Jan. 1979, doi: 10.1214/aos/1176344552.'
    ]
    for text in refs:
        x=p(text,after=7);x.paragraph_format.left_indent=Inches(.22);x.paragraph_format.first_line_indent=Inches(-.22)
    h('8 Contribution and AI Use Statement')
    p('Individual project.')
    p('I used ChatGPT to help explain and refine the algorithm and proof, implement the reference solvers and reservation generator, run experiments, analyze results, prepare documentation, and draft this report. The measurements were executed with ChatGPT assistance in its workspace on November 14, 2026. Verification includes 16 targeted cases, 500 independent-oracle comparisons, seven pipeline tests, 45 additional reference comparisons, independent reconstruction of 60 schedules, original-schedule checks of accepted reservations, and paired agreement and monotonicity assertions. Citations were checked against primary sources. These checks support the work but do not replace my responsibility to understand and defend it. I will review the source and results, reproduce them locally where appropriate, and follow the instructor’s AI-use permissions. No student-local rerun or instructor approval is claimed here.')
    h('Code and Data Availability',2)
    p('The private repository https://github.com/CyrilScript/CSC500 contains the implementation, tests, readable documentation, and completed records in results/full_2026-11-14. Its manifest.json records the exact four source SHA-256 hashes and measurement protocol; verification.json records the independent audit. Earlier root-level pilot files remain separate. Reproduction uses the documented commands and a new output directory; exact outcomes should agree while clock times may vary.')

    page();h('Appendix A Boundary Tests and Independent Oracle')
    p('All listed cases passed in both refined constrained solvers and the independent oracle. Finish times use the example’s time units. Infeasible means no uninterrupted fixed-rate reservation exists.')
    labels=[('Report 1 with H = 2','5'),('Report 1 with H = 3','12/5'),('Report 1 with cap 2','Infeasible'),('Report 1 with H = 1','Infeasible'),
        ('Rate 5 on [0,2), then 0; D = 10','2'),('Rate 4 on [0,3); D = 12','3'),('Rate 4 on [0,3); D = 13','Infeasible'),('All rates zero','Infeasible'),
        ('Destination disconnected','Infeasible'),('Rates 5,0,5 on unit intervals; D = 6','Infeasible'),('Rates 6,4,5 on [0,1),[1,2),[2,4); D = 12','3'),
        ('Rate 0 until 2, then 4 until 6; D = 8','4'),('Rate 10, cap 3, D = 12, horizon [0,10]','4'),('Two equal two-edge paths, rate 4, D = 12','3'),
        ('Three-edge route and a cycle; H = 99, rate 5, D = 10','2'),('Horizon [7,12], rate 0 until 9, then 4; D = 8','11')]
    table(['Test input or purpose','Expected and observed finish'],labels,[4.48,2.38])
    h('Oracle Procedure',2)
    code(['for each simple s-to-d path P of at most min(H, n − 1) edges:',
          '    R ← distinct positive path-edge capacity values capped by Mmax',
          '    for each M in R:',
          '        scan maximal contiguous runs [a, b) supporting M on every edge',
          '        if a + D/M ≤ b: retain the earliest reservation for this path and rate',
          'return the earliest reservation over all paths and rates, or INFEASIBLE'])
    p('The 500 random cases use n = 4–8, ten seeds per n, ten queries per graph, edge probability 0.30, K ∈ {1,2,4,6}, and horizon [0,12]. Internal events are sampled from 1–11; rates are {0,2,4,6,10}, D is {1,6,12,24,48,96}, M<sub>max</sub> is {2,4,10}, and H is {1,2,3,n − 1}. The independent oracle tests a different time-search structure from the solver. Full-study archive checks and the source hashes are available in the repository.',before=4)
    out.parent.mkdir(parents=True,exist_ok=True)
    doc.save(out)
    (ROOT/'reports/progress_report_2.md').write_text('\n'.join(markdown))
    print(out)
    print('Report Markdown, graph, and Word document written from recorded results.')


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output',type=Path,default=ROOT/'generated/CSC500_Progress2_Report_Cyril_Mmojekwu.docx')
    args=parser.parse_args();build(args.output)
