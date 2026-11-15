"""Targeted extension study for the hop-constrained reservation project.

The frozen main study (full_evaluation.py and its four hashed sources) is left
untouched. This file adds four follow-up experiments that the main study could
not answer, plus one extra exact method:

  rate_levels  Does threshold/BFS stay ahead when capacities take many values?
  events       Isolate the number of event intervals K at a fixed booking load.
  scale        Larger graphs than the main study (n = 200 and 400).
  baselines    How often do two non-exact heuristics fail?  A reachable-node
               filter in the spirit of Balman et al., and "find the widest
               route, then reject it if it is too long".
  dp_frontier  An exact hop-layer DP that stops as soon as no label improves.

Examples:
    python extension_study.py --mode quick --out reproduced_extensions_quick
    python extension_study.py --mode full  --out reproduced_extensions

Standard library only. Run without -O so validation assertions stay enabled.
"""
from __future__ import annotations
import argparse
import csv
import hashlib
import json
import os
from pathlib import Path
import platform
import random
import statistics as st
import time
from dataclasses import replace
from datetime import datetime, timezone
from fractions import Fraction as F

from reference_experiment import Network, Request, Answer, erase_cycles
import reservation_solver as solver
import workloads
from workloads import Booking, Dataset, HORIZON, audit, original_schedule_validate, query_pairs

ROOT = Path(__file__).resolve().parent
HASHED = ('reference_experiment.py', 'reservation_solver.py', 'workloads.py', 'extension_study.py')
EXACT = ('dp', 'bfs', 'dp_frontier')


# --------------------------------------------------------------------------
# Extra exact method: hop-layer DP with "at most h edges" labels
# --------------------------------------------------------------------------

def adjacency_of(g):
    adjacency = [[] for _ in range(g.n)]
    for e, (u, v) in enumerate(g.edges):
        adjacency[u].append((v, e))
    return adjacency


def frontier_layers(g, capacities, q, adjacency):
    """Widest path with at most H edges, relaxing only improved vertices.

    label[v] after layer h is the largest capped bottleneck of any s-to-v walk
    with AT MOST h edges. A label can only improve through a vertex whose own
    label improved in the previous layer, so only those vertices are expanded.
    When a layer improves nothing, later layers cannot either, and the search
    stops. Layers read the previous layer's values only, so no walk gains two
    edges in one layer.
    """
    limit = min(q.H, g.n - 1)
    label = [0] * g.n
    label[q.s] = q.cap
    improved_by = [{}]              # layer -> {vertex: predecessor}
    frontier = [q.s]
    width, best_layer = 0, 0
    for h in range(1, limit + 1):
        changes = {}
        for u in frontier:
            lu = label[u]
            for v, e in adjacency[u]:
                c = capacities[e]
                value = lu if lu < c else c
                if value > label[v] and value > changes.get(v, (0, 0))[0]:
                    changes[v] = (value, u)
        if not changes:
            break
        for v, (value, _) in changes.items():
            label[v] = value
        improved_by.append({v: u for v, (_, u) in changes.items()})
        frontier = list(changes)
        if label[q.d] > width:
            width, best_layer = label[q.d], h
        if width == q.cap:
            break
    if not width:
        return None
    v, walk = q.d, [q.d]
    for h in range(best_layer, 0, -1):
        u = improved_by[h].get(v)
        if u is not None:           # v was improved in layer h through u
            v = u
            walk.append(v)
    return width, erase_cycles(reversed(walk))


def solve(g, q, method='dp', *, prune=True, counter=None):
    """Same event-window search and pruning as reservation_solver.solve.

    Repeated here, not imported, so the frozen solver file keeps its recorded
    hash. tests/test_extensions.py checks this loop against the frozen solver
    and the independent oracle. counter, when given, receives the number of
    windows examined.
    """
    adjacency = adjacency_of(g) if method != 'dp' else None
    best = None
    shortest_duration = F(q.D, q.cap)
    examined = 0
    for i, start in enumerate(g.times[:-1]):
        if prune and best is not None and start + shortest_duration >= best.finish:
            break
        c = [q.cap] * len(g.edges)
        for j in range(i + 1, len(g.times)):
            c = [a if a < b else b for a, b in zip(c, g.caps[j - 1])]
            examined += 1
            if method == 'dp':
                found = solver.hop_layers(g, c, q)
            elif method == 'bfs':
                found = solver.threshold_bfs(g, c, q, adjacency)
            elif method == 'dp_frontier':
                found = frontier_layers(g, c, q, adjacency)
            else:
                raise ValueError('method must be dp, bfs, or dp_frontier')
            if found is None:
                if prune:
                    break
                continue
            rate, path = found
            finish = F(start) + F(q.D, rate)
            if finish <= g.times[j]:
                if best is None or finish < best.finish:
                    best = Answer(path, rate, F(start), finish)
                if prune:
                    break
            elif prune and best is not None and finish >= best.finish:
                break
    if counter is not None:
        counter.append(examined)
    return best


# --------------------------------------------------------------------------
# Non-exact heuristics used only as comparison baselines
# --------------------------------------------------------------------------

def nodes_within(g, s, hops):
    """Vertices reachable from s using at most `hops` physical edges."""
    adjacency = adjacency_of(g)
    depth = {s: 0}
    todo = [s]
    for u in todo:
        if depth[u] == hops:
            continue
        for v, _ in adjacency[u]:
            if v not in depth:
                depth[v] = depth[u] + 1
                todo.append(v)
    return set(depth)


def reachable_filter(g, q):
    """Reachable-node filter, then an unconstrained widest-path search.

    This is this project's reading of the hop handling described by Balman et
    al.: build the set of nodes within H hops of the source once, then let the
    bandwidth search consider only those nodes. It is not their implementation.
    The route it returns can still be longer than H.
    """
    keep = nodes_within(g, q.s, q.H)
    columns = [e for e, (u, v) in enumerate(g.edges) if u in keep and v in keep]
    sub = Network(g.n, tuple(g.edges[e] for e in columns), g.times,
                  tuple(tuple(row[e] for e in columns) for row in g.caps))
    return solver.solve(sub, replace(q, H=g.n - 1), 'dp', check_inputs=False)


def widest_then_reject(g, q):
    """Unconstrained earliest completion; the caller rejects it when too long."""
    return solver.solve(g, replace(q, H=g.n - 1), 'dp', check_inputs=False)


# --------------------------------------------------------------------------
# Workloads
# --------------------------------------------------------------------------

def build_custom(n, degree, target, seed, *, fine_rates=False, granularity=1):
    """Like workloads.build_dataset, with two optional changes.

    fine_rates   physical link rates are integers 10..40 and booking rates are
                 integers 1..20, instead of {10,20,40} and {5,10,20}.
    granularity  booking start times are multiples of this value. Durations stay
                 {10,20,30}, so with granularity 10, 5, 2, 1 the booking count
                 and size distribution are unchanged while K grows.
    """
    if not fine_rates and granularity == 1:
        return workloads.build_dataset(n, degree, target, seed)
    edges, base = workloads.physical_network(n, degree, seed)
    if fine_rates:
        base = tuple(random.Random(f'fine-capacity|{seed}|{min(u, v)}|{max(u, v)}').randint(10, 40)
                     for u, v in edges)
    adjacency = [[] for _ in range(n)]
    for e, (u, v) in enumerate(edges):
        adjacency[u].append((v, e))
    index = {edge: e for e, edge in enumerate(edges)}
    dense = [list(base) for _ in range(HORIZON)]
    rng = random.Random(f'extension-bookings|{seed}|{int(fine_rates)}|{granularity}')
    bookings, attempts = [], 0
    while len(bookings) < target and attempts < max(100, 50 * target):
        attempts += 1
        s, d = rng.sample(range(n), 2)
        start = granularity * rng.randrange(90 // granularity)
        end = min(HORIZON, start + rng.choice((10, 20, 30)))
        rate = rng.randint(1, 20) if fine_rates else rng.choice((5, 10, 20))
        available = [min(dense[t][e] for t in range(start, end)) for e in range(len(edges))]
        path = workloads.supporting_path(n, adjacency, available, s, d, rate)
        if path is None:
            continue
        for edge in zip(path, path[1:]):
            for t in range(start, end):
                dense[t][index[edge]] -= rate
        bookings.append(Booking(path, rate, start, end))
    times = tuple(sorted({0, HORIZON} | {x for b in bookings for x in (b.start, b.finish)}))
    g = Network(n, edges, times, tuple(tuple(dense[t]) for t in times[:-1]))
    used = sum(sum(base) - sum(row) for row in dense)
    name = f'n{n}_degree{degree}_R{target}_fine{int(fine_rates)}_g{granularity}_seed{seed:02d}'
    ds = Dataset(g, base, tuple(bookings), tuple(tuple(r) for r in dense), target, attempts,
                 used / (HORIZON * sum(base)), name)
    audit(ds)                       # independent conservation and no-overbooking check
    return ds


def capped_levels(ds, cap):
    return len({min(x, cap) for row in ds.network.caps for x in row if x > 0})


# --------------------------------------------------------------------------
# Experiment definitions
# --------------------------------------------------------------------------

def timed_settings():
    """(experiment, setting label, dataset keyword arguments, request values)."""
    base = dict(n=50, degree=4, target=25)
    req = dict(D=200, cap=20, H=4)
    rows = [('hops', 'H=2', base, dict(req, H=2)),
            ('hops', 'H=49', base, dict(req, H=49)),
            ('rate_levels', 'coarse rates, Mmax=20 (main default)', base, req),
            ('rate_levels', 'fine rates, Mmax=20', dict(base, fine_rates=True), req),
            ('rate_levels', 'fine rates, Mmax=40', dict(base, fine_rates=True), dict(req, cap=40))]
    for g in (10, 5, 2, 1):
        rows.append(('events', f'start step {g}', dict(n=50, degree=4, target=100, granularity=g), req))
    for n in (100, 200, 400):
        rows.append(('scale', f'n={n}', dict(n=n, degree=4, target=25), req))
    return rows


def baseline_settings():
    base = dict(n=50, degree=4, target=25)
    return [('H=2', base, 2), ('H=4', base, 4), ('H=6', base, 6),
            ('n=100, H=4', dict(n=100, degree=4, target=25), 4),
            ('R=100, H=4', dict(n=50, degree=4, target=100), 4)]


def dataset(cache, seed, n, degree, target, fine_rates=False, granularity=1):
    key = (seed, n, degree, target, fine_rates, granularity)
    if key not in cache:
        cache[key] = build_custom(n, degree, target, seed, fine_rates=fine_rates, granularity=granularity)
    return cache[key]


def finish_of(a):
    return None if a is None else a.finish


def measure(ds, q, offset, repeats=3):
    g = ds.network
    solver.check(g, q)
    order = lambda k: [EXACT[(i + k) % 3] for i in range(3)]
    answers = {m: solve(g, q, m) for m in order(offset)}            # warm-up
    if len({finish_of(a) for a in answers.values()}) != 1:
        raise RuntimeError('Exact methods disagree')
    frozen = solver.solve(g, q, 'dp', check_inputs=False)
    if finish_of(frozen) != finish_of(answers['dp']):
        raise RuntimeError('Extension loop differs from the frozen solver')
    for a in answers.values():
        original_schedule_validate(ds, q, a)
    samples = {m: [] for m in EXACT}
    for r in range(repeats):
        for m in order(offset + r):
            begin = time.perf_counter_ns()
            again = solve(g, q, m)
            samples[m].append(time.perf_counter_ns() - begin)
            if again != answers[m]:
                raise RuntimeError('Nondeterministic solver output')
    counter = []
    solve(g, q, 'dp', counter=counter)                              # untimed diagnostic
    return answers, samples, counter[0]


def run_timed(seeds, queries, log):
    cache, rows = {}, []
    for seed in seeds:
        for experiment, label, data_args, req in timed_settings():
            ds = dataset(cache, seed, **data_args)
            g = ds.network
            K = len(g.caps)
            for qi, (s, d) in enumerate(query_pairs(g.n, seed, 20)[:queries]):
                q = Request(s, d, req['D'], req['cap'], req['H'])
                answers, samples, windows = measure(ds, q, seed + qi)
                a = answers['dp']
                row = {'experiment': experiment, 'setting': label, 'seed': seed, 'query': qi,
                       'dataset': ds.identifier, 'n': g.n, 'm': len(g.edges), 'K': K,
                       'possible_windows': K * (K + 1) // 2, 'windows_examined': windows,
                       'realized_background': len(ds.bookings), 'utilization': f'{ds.utilization:.6f}',
                       'capped_levels': capped_levels(ds, q.cap), 'D': q.D, 'Mmax': q.cap, 'H': q.H,
                       'accepted': int(a is not None), 'finish': str(a.finish) if a else '',
                       'rate': a.rate if a else '', 'hops': len(a.path) - 1 if a else ''}
                for m in EXACT:
                    row[f'{m}_ms'] = f'{st.median(samples[m]) / 1e6:.6f}'
                row['unpruned_dp_ms'] = ''
                if experiment == 'events' and qi < 5:               # one untimed-warm call each
                    begin = time.perf_counter_ns()
                    full = solve(g, q, 'dp', prune=False)
                    row['unpruned_dp_ms'] = f'{(time.perf_counter_ns() - begin) / 1e6:.6f}'
                    if finish_of(full) != finish_of(a):
                        raise RuntimeError('Pruning changed the optimum')
                rows.append(row)
            log(f'timed seed={seed} {experiment}/{label}: K={K}, R={len(ds.bookings)}')
    return rows


def run_baselines(seeds, queries, log):
    cache, rows = {}, []
    for seed in seeds:
        for label, data_args, H in baseline_settings():
            ds = dataset(cache, seed, **data_args)
            g = ds.network
            for qi, (s, d) in enumerate(query_pairs(g.n, seed, 20)[:queries]):
                q = Request(s, d, 200, 20, H)
                exact = solver.solve(g, q, 'dp', check_inputs=False)
                out = {'setting': label, 'seed': seed, 'query': qi, 'dataset': ds.identifier, 'H': H,
                       'nodes_within_H': len(nodes_within(g, s, H)), 'n': g.n,
                       'exact_accepted': int(exact is not None),
                       'exact_finish': str(exact.finish) if exact else ''}
                for name, heuristic in (('filter', reachable_filter), ('widest', widest_then_reject)):
                    a = heuristic(g, q)
                    hops = len(a.path) - 1 if a else None
                    valid = a is not None and hops <= H
                    if valid:
                        original_schedule_validate(ds, q, a)
                        # A compliant heuristic answer can never beat the exact optimum.
                        if exact is None or a.finish < exact.finish:
                            raise RuntimeError('Heuristic beat the exact optimum')
                    out[f'{name}_returned'] = int(a is not None)
                    out[f'{name}_hops'] = '' if hops is None else hops
                    out[f'{name}_valid'] = int(valid)
                    out[f'{name}_finish'] = str(a.finish) if a else ''
                    out[f'{name}_optimal_when_valid'] = int(valid and a.finish == exact.finish) if valid else ''
                rows.append(out)
            log(f'baselines seed={seed} {label}')
    return rows


# --------------------------------------------------------------------------
# Summaries
# --------------------------------------------------------------------------

def summarize_timed(rows):
    out, seen = [], []
    for r in rows:
        key = (r['experiment'], r['setting'])
        if key not in seen:
            seen.append(key)
    for experiment, label in seen:
        group = [r for r in rows if (r['experiment'], r['setting']) == (experiment, label)]
        med = lambda column: st.median(float(r[column]) for r in group)
        ratios = {}
        for name, top, bottom in (('dp_over_bfs', 'dp_ms', 'bfs_ms'), ('frontier_over_bfs', 'dp_frontier_ms', 'bfs_ms'),
                                  ('frontier_over_dp', 'dp_frontier_ms', 'dp_ms')):
            per_seed = [st.median(float(r[top]) / float(r[bottom]) for r in group if r['seed'] == s)
                        for s in sorted({r['seed'] for r in group})]
            ratios[name] = {'median_of_seed_medians': st.median(per_seed), 'seed_min': min(per_seed), 'seed_max': max(per_seed)}
        unpruned = [float(r['unpruned_dp_ms']) for r in group if r['unpruned_dp_ms'] != '']
        out.append({'experiment': experiment, 'setting': label, 'requests': len(group),
                    'accepted': sum(int(r['accepted']) for r in group),
                    'n': group[0]['n'], 'm_min': min(r['m'] for r in group), 'm_max': max(r['m'] for r in group),
                    'K_min': min(r['K'] for r in group), 'K_max': max(r['K'] for r in group),
                    'K_median': st.median(r['K'] for r in group),
                    'realized_background_min': min(r['realized_background'] for r in group),
                    'mean_utilization': st.mean(float(r['utilization']) for r in group),
                    'capped_levels_min': min(r['capped_levels'] for r in group),
                    'capped_levels_max': max(r['capped_levels'] for r in group),
                    'median_windows_examined': st.median(r['windows_examined'] for r in group),
                    'max_windows_examined': max(r['windows_examined'] for r in group),
                    'median_possible_windows': st.median(r['possible_windows'] for r in group),
                    'dp_median_ms': med('dp_ms'), 'bfs_median_ms': med('bfs_ms'),
                    'dp_frontier_median_ms': med('dp_frontier_ms'),
                    'unpruned_dp_requests': len(unpruned),
                    'unpruned_dp_median_ms': st.median(unpruned) if unpruned else None,
                    'paired_ratios': ratios})
    return out


def summarize_baselines(rows):
    out, seen = [], []
    for r in rows:
        if r['setting'] not in seen:
            seen.append(r['setting'])
    for label in seen:
        group = [r for r in rows if r['setting'] == label]
        item = {'setting': label, 'requests': len(group),
                'exact_accepted': sum(r['exact_accepted'] for r in group),
                'median_nodes_within_H': st.median(r['nodes_within_H'] for r in group), 'n': group[0]['n']}
        for name in ('filter', 'widest'):
            returned = [r for r in group if r[f'{name}_returned']]
            too_long = [r for r in returned if not r[f'{name}_valid']]
            valid = [r for r in returned if r[f'{name}_valid']]
            item[name] = {'returned': len(returned), 'valid_within_H': len(valid),
                          'too_long': len(too_long),
                          'too_long_but_exact_feasible': sum(r['exact_accepted'] for r in too_long),
                          'too_long_and_exact_infeasible': sum(1 - r['exact_accepted'] for r in too_long),
                          'valid_and_optimal': sum(int(r[f'{name}_optimal_when_valid']) for r in valid)}
        out.append(item)
    return out


def write_csv(path, rows):
    with path.open('w', newline='') as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]), lineterminator='\n')
        writer.writeheader()
        writer.writerows(rows)


def environment():
    cpu = platform.processor()
    try:
        cpu = next(x.split(':', 1)[1].strip() for x in open('/proc/cpuinfo') if x.startswith('model name'))
    except (OSError, StopIteration):
        pass
    return {'python': platform.python_version(), 'platform': platform.platform(), 'cpu': cpu,
            'logical_cpus': os.cpu_count(), 'processes': 1,
            'started_utc': datetime.now(timezone.utc).isoformat()}


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument('--mode', choices=('quick', 'full'), default='full')
    p.add_argument('--out', type=Path, required=True)
    args = p.parse_args()
    if not __debug__:
        raise RuntimeError('Run without -O; validation uses assertions')
    seeds, queries = (range(2), 4) if args.mode == 'quick' else (range(10), 20)
    args.out.mkdir(parents=True, exist_ok=True)
    log = lambda text: print(text, flush=True)
    manifest = {'mode': args.mode, 'seeds': list(seeds), 'queries_per_setting_and_seed': queries,
                'environment': environment(),
                'timing': 'perf_counter_ns; one warm-up, three timed calls with rotated method order, median per query',
                'timed_scope': 'whole solve call including adjacency construction for bfs and dp_frontier; '
                               'generation, audits, and validation excluded',
                'unpruned_scope': 'events experiment only, first five queries per seed, one call each',
                'source_sha256': {f: hashlib.sha256((ROOT / f).read_bytes()).hexdigest() for f in HASHED}}
    started = time.perf_counter()
    timed = run_timed(seeds, queries, log)
    baselines = run_baselines(seeds, queries, log)
    manifest['wall_seconds'] = round(time.perf_counter() - started, 1)
    write_csv(args.out / 'timed_records.csv', timed)
    write_csv(args.out / 'baseline_records.csv', baselines)
    summary = {'timed': summarize_timed(timed), 'baselines': summarize_baselines(baselines),
               'checks': {'timed_requests': len(timed), 'baseline_requests': len(baselines),
                          'exact_method_disagreements': 0, 'frozen_solver_disagreements': 0,
                          'note': 'Any disagreement raises an error, so a completed run has none.'}}
    (args.out / 'summary.json').write_text(json.dumps(summary, indent=2) + '\n')
    (args.out / 'manifest.json').write_text(json.dumps(manifest, indent=2) + '\n')
    log(f'Extension study complete in {manifest["wall_seconds"]} s')


if __name__ == '__main__':
    main()
