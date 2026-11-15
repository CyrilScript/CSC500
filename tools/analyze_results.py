"""Produce paired-cohort summaries and untimed window-count diagnostics."""
from pathlib import Path
from fractions import Fraction as F
from unittest.mock import patch
import argparse
import json
import statistics as st
import sys

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from reference_experiment import Request
import reservation_solver as solver
from full_evaluation import load_rows, write_csv
from verify_results import restore


def analyze(out):
    rows=load_rows(out)
    indexed={(r['setting'],r['seed'],r['query'],r['method']):r for r in rows}
    names=('hops_2','default','hops_6','hops_unbounded')
    common=[]
    for seed in range(10):
        for qi in range(20):
            if all(indexed[(name,str(seed),str(qi),'dp')]['accepted']=='1' for name in names):
                common.append((seed,qi))
    cohort=[]
    for H,name in zip((2,4,6,49),names):
        finishes=[F(indexed[(name,str(seed),str(qi),'dp')]['finish']) for seed,qi in common]
        cohort.append({'H':H,'common_accepted_requests':len(common),
                       'mean_finish':float(st.mean(finishes)), 'median_finish':float(st.median(finishes))})
    datasets={}
    positive=set()
    for file in sorted(out.glob('workloads_seed_*.json')):
        for record in json.loads(file.read_text()):
            ds=restore(record);datasets[ds.identifier]=ds
            positive.update(min(c,20) for row in ds.network.caps for c in row if c>0)
    diagnostic=[]
    original=solver.hop_layers
    for seed in range(10):
        for H,name in zip((2,4,6,49),names):
            for qi in range(20):
                row=indexed[(name,str(seed),str(qi),'dp')]
                ds=datasets[row['dataset']]
                count=[0,0]
                def counted(*args):
                    count[0]+=1
                    found=original(*args)
                    if found is not None and found[0]==20:count[1]+=1
                    return found
                q=Request(int(row['s']),int(row['d']),200,20,H)
                with patch.object(solver,'hop_layers',counted):
                    a=solver.solve(ds.network,q,check_inputs=False)
                actual='' if a is None else str(a.finish)
                if actual!=row['finish']:raise RuntimeError('Diagnostics changed result')
                diagnostic.append({'seed':seed,'query':qi,'H':H,'windows_searched':count[0],
                                   'windows_reaching_rate_cap':count[1],'finish':actual})
    write_csv(out/'window_diagnostics.csv',diagnostic)
    means=[]
    for H in (2,4,6,49):
        vals=[r['windows_searched'] for r in diagnostic if r['H']==H]
        means.append({'H':H,'requests':len(vals),'median_windows':st.median(vals),
                      'mean_windows':st.mean(vals),'max_windows':max(vals)})
    result={'shared_accepted_cohort':cohort,'window_diagnostics':means,
            'positive_capped_capacity_levels':sorted(positive),
            'note':'Diagnostics rerun the same numerical queries without timing them; measured runtimes are unchanged.'}
    (out/'additional_analysis.json').write_text(json.dumps(result,indent=2))
    return result


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--results',type=Path,default=Path('results/full_2026-11-14'))
    args=p.parse_args();print(json.dumps(analyze(args.results),indent=2))
