"""Write a readable README for an extension-study results directory."""
from pathlib import Path
import argparse
import json


def build(out):
    s = json.loads((out / 'summary.json').read_text())
    m = json.loads((out / 'manifest.json').read_text())
    env = m['environment']
    lines = ['# Extension study results', '',
             f"Mode `{m['mode']}`: seeds {m['seeds'][0]}–{m['seeds'][-1]}, {m['queries_per_setting_and_seed']} endpoint pairs per seed. "
             f"Run started {env['started_utc'][:10]} on CPython {env['python']}, {env['cpu']}; wall time {m['wall_seconds']} s.", '',
             'These measurements come from a different machine and Python version than `results/full_2026-11-14`. '
             'Compare ratios within this directory; do not compare absolute times across the two studies.', '',
             'Every request was solved by all three exact methods (`dp`, `bfs`, `dp_frontier`) and by the frozen main-study solver; '
             'a completed run means they agreed on every optimum.', '',
             '## Heuristic baselines against the exact method', '',
             '| Setting | Requests | Exact accepts | Filter within H | Filter too long | of which exact feasible | Widest within H | Widest too long | of which exact feasible |',
             '| --- | --- | --- | --- | --- | --- | --- | --- | --- |']
    for b in s['baselines']:
        f, w = b['filter'], b['widest']
        lines.append(f"| {b['setting']} | {b['requests']} | {b['exact_accepted']} | {f['valid_within_H']} | {f['too_long']} | "
                     f"{f['too_long_but_exact_feasible']} | {w['valid_within_H']} | {w['too_long']} | {w['too_long_but_exact_feasible']} |")
    lines += ['', '"Filter" keeps only nodes within H physical hops of the source, then runs the unconstrained search. '
              '"Widest" runs the unconstrained search on the whole graph. "Too long" means the returned route has more than H edges. '
              'Every heuristic answer that satisfied H had the optimal finish.', '',
              '## Runtime of the exact methods (median ms per request)', '',
              '| Experiment | Setting | Accepted | K | Levels | Windows examined / possible | DP | BFS | DP-F | DP/BFS | DP-F/BFS | Unpruned DP |',
              '| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |']
    for t in s['timed']:
        r = t['paired_ratios']
        span = lambda a, b: str(a) if a == b else f'{a}–{b}'
        ratio = lambda k: f"{r[k]['median_of_seed_medians']:.2f} ({r[k]['seed_min']:.2f}–{r[k]['seed_max']:.2f})"
        unpruned = '' if t['unpruned_dp_median_ms'] is None else f"{t['unpruned_dp_median_ms']:.2f}"
        lines.append(f"| {t['experiment']} | {t['setting']} | {t['accepted']}/{t['requests']} | {span(t['K_min'], t['K_max'])} | "
                     f"{span(t['capped_levels_min'], t['capped_levels_max'])} | {t['median_windows_examined']:.0f} / {t['median_possible_windows']:.0f} | "
                     f"{t['dp_median_ms']:.3f} | {t['bfs_median_ms']:.3f} | {t['dp_frontier_median_ms']:.3f} | "
                     f"{ratio('dp_over_bfs')} | {ratio('frontier_over_bfs')} | {unpruned} |")
    lines += ['', 'Ratios are the median of seed-level medians of per-request paired ratios, with the range across seeds in parentheses; '
              'below 1 favors the first method. Levels counts distinct positive capped capacities. '
              'Unpruned DP uses the first five requests of each seed, one call each.', '',
              '## Files', '',
              '- `timed_records.csv`: one row per request with exact outcome, window counts, and per-method median times.',
              '- `baseline_records.csv`: one row per request with the exact and heuristic answers.',
              '- `summary.json`: the tables above in machine-readable form.',
              '- `manifest.json`: environment, protocol, and SHA-256 hashes of the sources used.', '']
    (out / 'README.md').write_text('\n'.join(lines))


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--results', type=Path, default=Path('results/extensions_2026-11-15'))
    build(p.parse_args().results)
