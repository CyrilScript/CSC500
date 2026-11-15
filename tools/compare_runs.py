"""Compare the exact outcomes of two main-study result directories.

Use this after reproducing the study on another computer:
    python full_evaluation.py --mode full --out reproduced_results
    python tools/compare_runs.py results/full_2026-11-14 reproduced_results
Outcomes (acceptance, start, finish, rate, path) must match exactly. Clock
times are expected to differ and are only summarized.
"""
from pathlib import Path
import argparse
import csv
import statistics as st
import sys

EXACT = ('accepted', 'start', 'finish', 'rate', 'hops', 'path', 'K', 'realized_background', 's', 'd', 'D', 'requested_H')


def load(directory):
    rows = {}
    for file in sorted(Path(directory).glob('measurements_seed_*.csv')):
        with file.open(newline='') as stream:
            for r in csv.DictReader(stream):
                rows[(r['setting'], r['seed'], r['query'], r['method'])] = r
    return rows


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument('recorded', type=Path)
    p.add_argument('reproduced', type=Path)
    args = p.parse_args()
    a, b = load(args.recorded), load(args.reproduced)
    if not a or set(a) != set(b):
        sys.exit(f'Different record sets: {len(a)} recorded, {len(b)} reproduced')
    different = [k for k in a if any(a[k][c] != b[k][c] for c in EXACT)]
    print(f'Records compared: {len(a)}')
    print(f'Outcome mismatches: {len(different)}')
    for method in ('dp', 'bfs'):
        old = st.median(float(a[k]['median_ms']) for k in a if k[0] == 'default' and k[3] == method)
        new = st.median(float(b[k]['median_ms']) for k in b if k[0] == 'default' and k[3] == method)
        print(f'Default-setting median runtime, {method}: recorded {old:.3f} ms, reproduced {new:.3f} ms')
    if different:
        sys.exit(f'First mismatch: {different[0]}')


if __name__ == '__main__':
    main()
