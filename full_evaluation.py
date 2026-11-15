"""Run the complete 11-setting, 10-seed, 20-query evaluation.

Examples:
    python full_evaluation.py --mode pilot --out results/runtime_pilot
    python full_evaluation.py --mode full --out results/full_2026-11-14
    python full_evaluation.py --mode summarize --out results/full_2026-11-14
"""
from __future__ import annotations
import argparse
import csv
import gc
import hashlib
import json
import os
from pathlib import Path
import platform
import random
import statistics as st
import sys
import time
import tracemalloc
from dataclasses import dataclass, asdict, replace
from datetime import datetime, timezone
from fractions import Fraction as F
from unittest.mock import patch

import reference_experiment as reference
from reference_experiment import Request
import reservation_solver as solver
from workloads import build_dataset, query_pairs, archive_record, original_schedule_validate

ROOT = Path(__file__).resolve().parent
METHODS = ('dp', 'bfs', 'unconstrained')
SOURCE_FILES = ('reference_experiment.py', 'reservation_solver.py', 'workloads.py', 'full_evaluation.py')


@dataclass(frozen=True)
class Setting:
    name: str
    factor: str = 'default'
    value: str = 'default'
    n: int = 50
    degree: int = 4
    background: int = 25
    volume: int = 200
    hops: int = 4


def settings():
    base = Setting('default')
    return [base, replace(base, name='nodes_20', factor='nodes', value='20', n=20),
            replace(base, name='nodes_100', factor='nodes', value='100', n=100),
            replace(base, name='degree_8', factor='degree', value='8', degree=8),
            replace(base, name='background_0', factor='background', value='0', background=0),
            replace(base, name='background_100', factor='background', value='100', background=100),
            replace(base, name='volume_50', factor='volume', value='50', volume=50),
            replace(base, name='volume_500', factor='volume', value='500', volume=500),
            replace(base, name='hops_2', factor='hops', value='2', hops=2),
            replace(base, name='hops_6', factor='hops', value='6', hops=6),
            replace(base, name='hops_unbounded', factor='hops', value='n-1', hops=49)]


def hashes():
    return {f: hashlib.sha256((ROOT / f).read_bytes()).hexdigest() for f in SOURCE_FILES}


def protocol():
    return {'settings': [asdict(s) for s in settings()], 'seeds': list(range(10)),
            'queries_per_setting_and_seed': 20, 'timed_repeats': 3, 'warmups': 1,
            'memory_calls_per_query_method': 1, 'horizon': [0, 100], 'Mmax': 20,
            'physical_capacities': [10, 20, 40], 'background_rates': [5, 10, 20],
            'background_durations': [10, 20, 30], 'background_start_range': [0, 89],
            'background_attempt_limit': 'max(100, 50 * target)',
            'timed_scope': 'solver only, check_inputs=False; generation, audits, and memory instrumentation excluded',
            'memory_scope': 'tracemalloc peak additional Python allocations during a warmed solver call; inputs already allocated',
            'method_order': 'cyclic rotations across seed, query, and timing repeat',
            'source_sha256': hashes()}


def environment():
    cpu = platform.processor()
    try:
        cpu = next(x.split(':', 1)[1].strip() for x in open('/proc/cpuinfo') if x.startswith('model name'))
    except (OSError, StopIteration):
        pass
    return {'python': platform.python_version(), 'platform': platform.platform(), 'cpu': cpu,
            'logical_cpus': os.cpu_count(), 'processes': 1,
            'started_utc': datetime.now(timezone.utc).isoformat(), 'gc_enabled': gc.isenabled()}


def validate_reference():
    def adapter(*args, **kwargs):
        try:
            return solver.solve(*args, **kwargs)
        except ValueError as exc:
            raise AssertionError(str(exc)) from exc
    with patch.object(reference, 'solve', adapter):
        targeted = reference.deterministic_tests()
        random_checks = reference.randomized_validation()
    return {'targeted_cases': len(targeted), 'cycle_cases': 3, 'invalid_input_cases': 4,
            'random_validation': random_checks,
            'interpretation': 'The optimized solvers are checked against expected outcomes and the original independent path oracle.'}


def ordered_methods(offset):
    names = list(METHODS)
    return names[offset % 3:] + names[:offset % 3]


def measure(ds, q, offset):
    g = ds.network
    solver.check(g, q)
    qs = {name: q if name != 'unconstrained' else replace(q, H=g.n - 1) for name in METHODS}
    def call(name):
        return solver.solve(g, qs[name], 'bfs' if name == 'bfs' else 'dp', check_inputs=False)
    answers = {name: call(name) for name in ordered_methods(offset)}
    samples = {name: [] for name in METHODS}
    for repeat in range(3):
        for name in ordered_methods(offset + repeat):
            begin = time.perf_counter_ns()
            answer = call(name)
            elapsed = time.perf_counter_ns() - begin
            if answer != answers[name]:
                raise RuntimeError('Nondeterministic solver output')
            samples[name].append(elapsed)
    peaks = {}
    for name in ordered_methods(offset + 1):
        gc.collect()
        tracemalloc.start()
        answer = call(name)
        _, peaks[name] = tracemalloc.get_traced_memory()
        tracemalloc.stop()
        if answer != answers[name]:
            raise RuntimeError('Instrumentation changed the numerical result')
        original_schedule_validate(ds, qs[name], answer)
    finish = lambda a: None if a is None else a.finish
    if finish(answers['dp']) != finish(answers['bfs']):
        raise RuntimeError('Constrained methods disagree')
    if answers['dp'] and (answers['unconstrained'] is None or answers['dp'].finish < answers['unconstrained'].finish):
        raise RuntimeError('Relaxed optimum lower bound failed')
    return answers, samples, peaks


def rows_for(ds, setting, seed, qi, q, measured):
    answers, samples, peaks = measured
    unconstrained = answers['unconstrained']
    for name in METHODS:
        a = answers[name]
        penalty = 100 * float((a.finish - unconstrained.finish) / unconstrained.finish) if a and unconstrained else ''
        yield {'setting': setting.name, 'factor': setting.factor, 'value': setting.value,
               'seed': seed, 'query': qi, 'dataset': ds.identifier, 'n': setting.n,
               'degree': setting.degree, 'requested_background': setting.background,
               'realized_background': len(ds.bookings), 'background_attempts': ds.attempts,
               'K': len(ds.network.caps), 'utilization': f'{ds.utilization:.9f}',
               's': q.s, 'd': q.d, 'D': q.D, 'Mmax': q.cap, 'requested_H': q.H,
               'method': name, 'effective_H': ds.network.n - 1 if name == 'unconstrained' else q.H,
               'accepted': int(a is not None), 'start': str(a.start) if a else '',
               'finish': str(a.finish) if a else '', 'rate': a.rate if a else '',
               'hops': len(a.path) - 1 if a else '', 'path': '>'.join(map(str, a.path)) if a else '',
               'repeat_1_ns': samples[name][0], 'repeat_2_ns': samples[name][1],
               'repeat_3_ns': samples[name][2], 'median_ms': f'{st.median(samples[name]) / 1e6:.6f}',
               'peak_python_bytes': peaks[name], 'completion_penalty_percent': penalty}


def write_csv(path, rows):
    with path.open('w', newline='') as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def run(out, pilot=False):
    out.mkdir(parents=True, exist_ok=True)
    expected_protocol = protocol()
    manifest_path = out / 'manifest.json'
    if manifest_path.exists():
        existing = json.loads(manifest_path.read_text())
        if existing['protocol'] != expected_protocol or existing['pilot'] != pilot:
            raise RuntimeError('Output belongs to a different source/protocol; choose another --out directory')
    else:
        existing = {'protocol': expected_protocol, 'environment': environment(), 'pilot': pilot,
                    'base_repository_commit': '580d34e8296c5f1259665d8e4d3ecf02b32a0704'}
        manifest_path.write_text(json.dumps(existing, indent=2))
    validation = validate_reference()
    (out / 'validation.json').write_text(json.dumps(validation, indent=2))
    print('Validation passed:', validation, flush=True)
    started = time.perf_counter()
    totals = 0
    for seed in ([0] if pilot else range(10)):
        file = out / f'measurements_seed_{seed:02d}.csv'
        if file.exists():
            with file.open() as f:
                old_rows = list(csv.DictReader(f))
            if len(old_rows) != len(settings()) * (2 if pilot else 20) * 3:
                raise RuntimeError(f'Incomplete completed-seed file: {file}')
            print('Reusing completed seed', seed, flush=True)
            continue
        cache, records, dataset_records = {}, [], {}
        for setting in settings():
            tick = time.perf_counter()
            key = (setting.n, setting.degree, setting.background)
            if key not in cache:
                cache[key] = build_dataset(*key, seed)
            ds = cache[key]
            dataset_records[ds.identifier] = archive_record(ds)
            pairs = query_pairs(setting.n, seed, 20)
            for qi, (s, d) in enumerate(pairs[:2] if pilot else pairs):
                q = Request(s, d, setting.volume, 20, setting.hops)
                records.extend(rows_for(ds, setting, seed, qi, q, measure(ds, q, seed + qi)))
                totals += 1
            print(f'{"PILOT" if pilot else "FULL"} seed={seed} {setting.name}: R={len(ds.bookings)}/{setting.background}, K={len(ds.network.caps)}, elapsed={time.perf_counter()-tick:.2f}s, requests={totals}', flush=True)
        temporary = file.with_suffix('.partial.csv')
        write_csv(temporary, records)
        temporary.replace(file)
        (out / f'workloads_seed_{seed:02d}.json').write_text(json.dumps(list(dataset_records.values()), separators=(',', ':')))
    elapsed = time.perf_counter() - started
    all_rows = load_rows(out)
    report = summarize(out, all_rows, pilot)
    if pilot:
        report['wall_seconds_for_22_requests'] = elapsed
        report['rough_full_run_seconds'] = elapsed * 100
        report['projection_note'] = 'One seed and two queries per setting; remaining seeds may differ. Full design is unchanged.'
        (out / 'timing_projection.json').write_text(json.dumps(report, indent=2))
        print('Estimated full-run wall seconds:', round(elapsed * 100, 1), flush=True)
    print('Run complete; solver calls and memory measurements recorded. Wall seconds:', round(elapsed, 2), flush=True)


def load_rows(out):
    rows = []
    for file in sorted(out.glob('measurements_seed_*.csv')):
        with file.open() as stream:
            rows.extend(csv.DictReader(stream))
    return rows


def quartiles(values):
    return st.quantiles(values, n=4, method='inclusive')[::2] if len(values) >= 2 else [values[0], values[0]]


def summarize(out, rows, pilot=False):
    summaries, seed_summaries, paired = [], [], []
    for setting in settings():
        for name in METHODS:
            group = [r for r in rows if r['setting'] == setting.name and r['method'] == name]
            if not group:
                raise RuntimeError('Missing experiment setting or method')
            accepted = [r for r in group if r['accepted'] == '1']
            times = [float(r['median_ms']) for r in group]
            memory = [int(r['peak_python_bytes']) / 1024 for r in group]
            penalties = [float(r['completion_penalty_percent']) for r in accepted]
            seed_acceptance = []
            for seed in sorted({int(r['seed']) for r in group}):
                seed_rows = [r for r in group if int(r['seed']) == seed]
                rate = 100 * sum(int(r['accepted']) for r in seed_rows) / len(seed_rows)
                seed_acceptance.append(rate)
                seed_summaries.append({'setting': setting.name, 'method': name, 'seed': seed,
                    'requests': len(seed_rows), 'acceptance_percent': rate,
                    'median_ms': st.median(float(r['median_ms']) for r in seed_rows),
                    'median_peak_KiB': st.median(int(r['peak_python_bytes'])/1024 for r in seed_rows)})
            q1, q3 = quartiles(times)
            summaries.append({'setting': setting.name, 'method': name, 'requests': len(group),
                'accepted': len(accepted), 'acceptance_percent': 100 * len(accepted)/len(group),
                'seed_acceptance_min': min(seed_acceptance), 'seed_acceptance_max': max(seed_acceptance),
                'joint_cases': len(penalties), 'median_penalty_percent': st.median(penalties) if penalties else '',
                'max_penalty_percent': max(penalties) if penalties else '',
                'mean_penalty_percent': st.mean(penalties) if penalties else '',
                'median_finish': st.median(float(F(r['finish'])) for r in accepted) if accepted else '',
                'median_rate': st.median(int(r['rate']) for r in accepted) if accepted else '',
                'median_hops': st.median(int(r['hops']) for r in accepted) if accepted else '',
                'median_ms': st.median(times), 'q25_ms': q1, 'q75_ms': q3,
                'median_peak_KiB': st.median(memory), 'max_peak_KiB': max(memory),
                'K_min': min(int(r['K']) for r in group), 'K_max': max(int(r['K']) for r in group),
                'mean_utilization': st.mean(float(r['utilization']) for r in group)})
        lookup = {(r['seed'],r['query'],r['method']): r for r in rows if r['setting']==setting.name}
        per_seed = []
        for seed in sorted({k[0] for k in lookup}):
            ratios = [float(r['median_ms'])/float(lookup[(seed,r['query'],'bfs')]['median_ms'])
                      for r in lookup.values() if r['seed']==seed and r['method']=='dp']
            per_seed.append(st.median(ratios))
        rng=random.Random(7301)
        boot=sorted(st.median(rng.choices(per_seed,k=len(per_seed))) for _ in range(5000))
        paired.append({'setting':setting.name,'seed_count':len(per_seed),
            'median_seed_paired_DP_over_BFS':st.median(per_seed),
            'bootstrap95_low':boot[124],'bootstrap95_high':boot[4874],
            'interpretation':'ratio below 1 favors DP; bootstrap resamples whole seed summaries'})
    write_csv(out/'summary.csv',summaries)
    write_csv(out/'seed_summary.csv',seed_summaries)
    write_csv(out/'paired_runtime.csv',paired)
    numerical_checks = check_full_results(rows, pilot)
    result = {'summary':summaries,'paired_runtime':paired,'checks':numerical_checks,
              'reporting':'All settings retained; timings are medians of 3 warmed calls. Memory measured separately. Seed clusters, not timing repeats, are resampled.'}
    (out/'summary.json').write_text(json.dumps(result,indent=2))
    return result


def check_full_results(rows,pilot):
    expected=len(settings())*(1 if pilot else 10)*(2 if pilot else 20)*3
    if len(rows)!=expected:
        raise RuntimeError(f'Expected {expected} measurement rows, got {len(rows)}')
    index={(r['setting'],r['seed'],r['query'],r['method']):r for r in rows}
    if len(index)!=len(rows):raise RuntimeError('Duplicate measurement identity')
    assertions=0
    value=lambda r:float('inf') if r['accepted']=='0' else F(r['finish'])
    for setting in settings():
        for seed in range(1 if pilot else 10):
            for qi in range(2 if pilot else 20):
                key=(setting.name,str(seed),str(qi))
                d,b,u=(index[key+(m,)] for m in METHODS)
                if value(d)!=value(b) or value(u)>value(d):raise RuntimeError('Agreement or lower-bound violation')
                assertions+=2
    monotonicity=0
    for seed in range(1 if pilot else 10):
        for qi in range(2 if pilot else 20):
            def row(s):return index[(s,str(seed),str(qi),'dp')]
            hops=[row(s) for s in ('hops_2','default','hops_6','hops_unbounded')]
            volumes=[row(s) for s in ('volume_50','default','volume_500')]
            if len({r['dataset'] for r in hops+volumes})!=1:raise RuntimeError('Paired requests did not share schedule')
            if len({(r['s'],r['d']) for r in hops+volumes})!=1:raise RuntimeError('Paired requests did not share endpoints')
            for a,b in zip(hops,hops[1:]):
                if value(b)>value(a):raise RuntimeError('H monotonicity violation')
                monotonicity+=1
            for a,b in zip(volumes,volumes[1:]):
                if value(b)<value(a):raise RuntimeError('D monotonicity violation')
                monotonicity+=1
    return {'measurement_rows':len(rows),'request_setting_combinations':len(rows)//3,
            'agreement_and_lower_bound_assertions':assertions,
            'paired_monotonicity_assertions':monotonicity,'violations':0}


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--mode',choices=('pilot','full','summarize','validate'),default='full')
    p.add_argument('--out',type=Path,default=Path('results/full_2026-11-14'))
    args=p.parse_args()
    if not __debug__:raise RuntimeError('Run without -O; reference validation uses assertions')
    if args.mode=='validate':print(json.dumps(validate_reference(),indent=2))
    elif args.mode=='summarize':summarize(args.out,load_rows(args.out),json.loads((args.out/'manifest.json').read_text())['pilot'])
    else:run(args.out,args.mode=='pilot')


if __name__=='__main__':main()
