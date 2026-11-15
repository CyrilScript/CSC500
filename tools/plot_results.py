"""Generate figures from the recorded full evaluation (requires matplotlib)."""
from pathlib import Path
import argparse
import json
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt


def plot(out):
    data=json.loads((out/'summary.json').read_text())
    extra=json.loads((out/'additional_analysis.json').read_text())
    by={(r['setting'],r['method']):r for r in data['summary']}
    dest=out/'figures';dest.mkdir(exist_ok=True)
    plt.rcParams.update({'font.family':'DejaVu Sans','font.size':10,'axes.spines.top':False,'axes.spines.right':False})
    names=('hops_2','default','hops_6','hops_unbounded')
    labels=['2','4','6','49 (unconstrained)']
    fig,axes=plt.subplots(1,2,figsize=(9,3.5),dpi=220,layout='constrained')
    axes[0].bar(labels,[by[(s,'dp')]['acceptance_percent'] for s in names],color='#555555',width=.6)
    axes[0].set(ylim=(0,110),ylabel='Accepted requests (%)',xlabel='Maximum edges H',title='All 200 matched requests')
    for i,s in enumerate(names):
        a=by[(s,'dp')]['accepted'];axes[0].text(i,100*a/200+2,f'{a}/200',ha='center',fontsize=9)
    c=extra['shared_accepted_cohort']
    axes[1].plot(labels,[r['mean_finish'] for r in c],marker='o',color='#222222',linewidth=1.5)
    axes[1].set(ylabel='Mean finish (time units)',xlabel='Maximum edges H',title=f"Same {c[0]['common_accepted_requests']} accepted requests")
    axes[1].grid(axis='y',alpha=.2)
    fig.savefig(dest/'hop_tradeoff.png',bbox_inches='tight');plt.close(fig)
    pair=data['paired_runtime'];n=len(pair)
    pretty={'default':'Default','nodes_20':'20 vertices','nodes_100':'100 vertices','degree_8':'Degree 8',
        'background_0':'0 background bookings','background_100':'100 background bookings','volume_50':'Volume 50',
        'volume_500':'Volume 500','hops_2':'H = 2','hops_6':'H = 6','hops_unbounded':'H = 49'}
    fig,ax=plt.subplots(figsize=(7.3,4.8),dpi=220,layout='constrained')
    values=[r['median_seed_paired_DP_over_BFS'] for r in pair]
    lows=[v-r['bootstrap95_low'] for v,r in zip(values,pair)]
    highs=[r['bootstrap95_high']-v for v,r in zip(values,pair)]
    ax.errorbar(values,list(range(n)),xerr=[lows,highs],fmt='o',color='#333333',capsize=3,markersize=4)
    ax.axvline(1,color='#888888',linestyle='--',linewidth=1)
    ax.set_yticks(list(range(n)),[pretty[r['setting']] for r in pair]);ax.invert_yaxis()
    ax.set(xlabel='Paired DP/BFS runtime ratio (above 1 favors BFS)',
           title='Ten seed summaries with exploratory bootstrap intervals')
    ax.grid(axis='x',alpha=.2)
    fig.savefig(dest/'paired_runtime.png',bbox_inches='tight');plt.close(fig)


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--results',type=Path,default=Path('results/full_2026-11-14'))
    args=p.parse_args();plot(args.results)
