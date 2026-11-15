"""Audit archived inputs and every recorded reservation without rerunning timings."""
from pathlib import Path
from fractions import Fraction as F
import argparse
import hashlib
import json
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from reference_experiment import Network, Request, Answer
from workloads import Dataset, Booking, audit, original_schedule_validate, archive_record
from full_evaluation import load_rows, check_full_results


def restore(record):
    edges = tuple(tuple(e) for e in record['edges'])
    base = tuple(record['physical_rates'])
    bookings = tuple(Booking(tuple(b['path']), b['rate'], b['start'], b['finish']) for b in record['bookings'])
    dense = [list(base) for _ in range(100)]
    index = {edge: e for e, edge in enumerate(edges)}
    for b in bookings:
        for edge in zip(b.path, b.path[1:]):
            e = index[edge]
            for t in range(b.start, b.finish):
                dense[t][e] -= b.rate
    times = tuple(sorted({0, 100} | {v for b in bookings for v in (b.start, b.finish)}))
    network = Network(record['n'], edges, times, tuple(tuple(dense[t]) for t in times[:-1]))
    ds = Dataset(network, base, bookings, tuple(tuple(r) for r in dense), record['requested_bookings'],
                 record['attempts'], record['utilization'], record['id'])
    audit(ds)
    if archive_record(ds)['schedule_sha256'] != record['schedule_sha256']:
        raise ValueError('Archived schedule checksum differs')
    if record['realized_bookings'] != len(bookings) or record['K'] != len(network.caps):
        raise ValueError('Archived workload metadata differs')
    expected_utilization = sum(sum(base)-sum(row) for row in dense)/(100*sum(base))
    if expected_utilization != record['utilization']:
        raise ValueError('Archived utilization differs')
    return ds


def verify(out):
    manifest = json.loads((out/'manifest.json').read_text())
    for name, expected in manifest['protocol']['source_sha256'].items():
        if hashlib.sha256((ROOT/name).read_bytes()).hexdigest() != expected:
            raise ValueError(f'Source differs from recorded experiment: {name}')
    datasets = {}
    for file in sorted(out.glob('workloads_seed_*.json')):
        for record in json.loads(file.read_text()):
            if record['id'] in datasets:
                raise ValueError('Duplicate workload ID')
            datasets[record['id']] = restore(record)
    rows = load_rows(out)
    for row in rows:
        ds = datasets[row['dataset']]
        q = Request(int(row['s']), int(row['d']), int(row['D']), int(row['Mmax']), int(row['effective_H']))
        a = None
        if row['accepted'] == '1':
            a = Answer(tuple(map(int,row['path'].split('>'))), int(row['rate']), F(row['start']), F(row['finish']))
        original_schedule_validate(ds, q, a)
    checks = check_full_results(rows,manifest['pilot'])
    lookup = {(r['setting'],r['seed'],r['query'],r['method']):r for r in rows}
    load_checks = 0
    value = lambda r: float('inf') if r['accepted']=='0' else F(r['finish'])
    for seed in range(1 if manifest['pilot'] else 10):
        for qi in range(2 if manifest['pilot'] else 20):
            same = [lookup[(s,str(seed),str(qi),'dp')] for s in ('background_0','default','background_100')]
            for first,second in zip(same,same[1:]):
                earlier,later = datasets[first['dataset']],datasets[second['dataset']]
                if earlier.network.edges!=later.network.edges or earlier.base_rates!=later.base_rates or earlier.bookings!=later.bookings[:len(earlier.bookings)]:
                    raise ValueError('Load comparison did not use nested reservations')
                if value(second)<value(first):
                    raise ValueError('Adding background reservations improved the optimum')
                load_checks+=1
    return {'source_hashes_checked':len(manifest['protocol']['source_sha256']),
            'independently_rebuilt_schedules':len(datasets),'recorded_reservations_checked':len(rows),
            'accepted_reservations_checked':sum(int(r['accepted']) for r in rows),
            'paired_load_monotonicity_assertions':load_checks, **checks}


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--results',type=Path,default=Path('results/full_2026-11-14'))
    p.add_argument('--write-summary',action='store_true',help='Save the audit to verification.json')
    args=p.parse_args()
    result=verify(args.results)
    if args.write_summary:
        (args.results/'verification.json').write_text(json.dumps(result,indent=2))
    print(json.dumps(result,indent=2))
