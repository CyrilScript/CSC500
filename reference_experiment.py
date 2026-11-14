"""AI-assisted CSC500 reference prototype and reproducible pilot.

Run with Python 3.12+: python reference_experiment.py --out results
No third-party packages. Times are exact Fractions; rates are integers.
"""
from __future__ import annotations
from collections import deque
from dataclasses import dataclass, asdict
from fractions import Fraction as F
from pathlib import Path
import argparse, csv, hashlib, json, math, os, platform, random, statistics, time

@dataclass(frozen=True)
class Network:
    n: int
    edges: tuple[tuple[int,int], ...]
    times: tuple[int, ...]
    caps: tuple[tuple[int, ...], ...]  # interval-major

@dataclass(frozen=True)
class Request:
    s: int
    d: int
    D: int
    cap: int
    H: int

@dataclass(frozen=True)
class Answer:
    path: tuple[int, ...]
    rate: int
    start: F
    finish: F

def check_input(g, q):
    assert g.n >= 2 and 0 <= q.s < g.n and 0 <= q.d < g.n
    assert q.s != q.d and q.D > 0 and q.cap > 0
    assert isinstance(q.H, int) and q.H >= 1
    assert len(g.times) >= 2 and all(a < b for a,b in zip(g.times,g.times[1:]))
    assert len(g.caps) == len(g.times)-1 and len(set(g.edges)) == len(g.edges)
    assert all(0 <= u < g.n and 0 <= v < g.n and u != v for u,v in g.edges)
    assert all(len(row) == len(g.edges) and all(x >= 0 for x in row) for row in g.caps)

def erase_cycles(walk):
    path, pos = [], {}
    for v in walk:
        if v in pos:
            cut = pos[v] + 1
            for old in path[cut:]: del pos[old]
            del path[cut:]
        else:
            pos[v] = len(path); path.append(v)
    return tuple(path)

def hop_layers(g, c, q):
    """Exactly-h-edge walks; previous and current scores never alias."""
    H = min(q.H, g.n-1)
    prev = [0]*g.n; prev[q.s] = math.inf
    parent = [[None]*g.n for _ in range(H+1)]
    best, layer = 0, None
    for h in range(1,H+1):
        curr = [0]*g.n
        for e,(u,v) in enumerate(g.edges):
            if prev[u] > 0 and c[e] > 0:
                value = min(prev[u],c[e])
                if value > curr[v]:
                    curr[v] = value; parent[h][v] = u
        if curr[q.d] > best: best,layer = curr[q.d],h
        prev = curr
    if not best: return None
    v=q.d; walk=[v]
    for h in range(layer,0,-1):
        v=parent[h][v]; walk.append(v)
    return best, erase_cycles(reversed(walk))

def threshold_bfs(g, c, q):
    """Independent fixed-window method: binary search rates, then BFS."""
    rates=sorted({min(x,q.cap) for x in c if x>0})
    adj=[[] for _ in range(g.n)]
    for e,(u,v) in enumerate(g.edges): adj[u].append((v,e))
    def find(rate):
        parent=[None]*g.n; dist=[-1]*g.n
        dist[q.s]=0; todo=deque([q.s])
        while todo:
            u=todo.popleft()
            if dist[u] >= q.H: continue
            for v,e in adj[u]:
                if c[e]>=rate and dist[v]<0:
                    dist[v]=dist[u]+1; parent[v]=u
                    if v==q.d:
                        path=[v]
                        while path[-1]!=q.s: path.append(parent[path[-1]])
                        return tuple(reversed(path))
                    todo.append(v)
        return None
    lo,hi=0,len(rates)-1; result=None
    while lo<=hi:
        mid=(lo+hi)//2; path=find(rates[mid])
        if path: result=(rates[mid],path); lo=mid+1
        else: hi=mid-1
    return result

def solve(g,q,method='dp'):
    check_input(g,q)
    best=None
    for i in range(len(g.times)-1):
        c=[math.inf]*len(g.edges)
        for j in range(i+1,len(g.times)):
            c=[min(a,b) for a,b in zip(c,g.caps[j-1])]
            found=(hop_layers if method=='dp' else threshold_bfs)(g,c,q)
            if found is None: continue
            width,path=found; rate=min(q.cap,width)
            finish=F(g.times[i])+F(q.D,rate)
            if finish<=g.times[j] and (best is None or finish<best.finish):
                best=Answer(path,rate,F(g.times[i]),finish)
    return best

def oracle(g,q):
    """No event-window enumeration and no hop DP: enumerate simple paths,
    then scan contiguous supporting intervals at every possible path rate.
    """
    adj=[[] for _ in range(g.n)]
    for e,(u,v) in enumerate(g.edges): adj[u].append((v,e))
    best=None
    def paths(u,vertices,edges):
        nonlocal best
        if u==q.d:
            rates={min(g.caps[k][e],q.cap) for k in range(len(g.caps)) for e in edges}
            for rate in sorted(rates-{0}):
                run=None
                for k,row in enumerate(g.caps):
                    supports=all(row[e]>=rate for e in edges)
                    if supports and run is None: run=g.times[k]
                    if run is not None:
                        end=g.times[k+1] if supports else g.times[k]
                        finish=F(run)+F(q.D,rate)
                        if finish<=end and (best is None or finish<best.finish):
                            best=Answer(tuple(vertices),rate,F(run),finish)
                    if not supports: run=None
            return
        if len(edges)>=min(q.H,g.n-1): return
        for v,e in adj[u]:
            if v not in vertices: paths(v,vertices+[v],edges+[e])
    paths(q.s,[q.s],[])
    return best

def validate(g,q,a):
    if a is None: return
    assert a.path[0]==q.s and a.path[-1]==q.d and len(a.path)==len(set(a.path))
    assert len(a.path)-1<=q.H and 0<a.rate<=q.cap
    assert g.times[0]<=a.start<a.finish<=g.times[-1]
    assert a.rate*(a.finish-a.start)==q.D
    index={e:i for i,e in enumerate(g.edges)}
    for edge in zip(a.path,a.path[1:]):
        e=index[edge]
        for k,row in enumerate(g.caps):
            if max(a.start,g.times[k])<min(a.finish,g.times[k+1]): assert a.rate<=row[e]

def finish(a): return a.finish if a else None
def make(n,edges,times,caps): return Network(n,tuple(edges),tuple(times),tuple(tuple(x) for x in caps))

def deterministic_tests():
    example=make(4,[(0,1),(0,2),(1,3),(2,1)],[0,2,10],[[4,10,10,10],[8,10,10,10]])
    cases=[
        ('Report 1 H2',example,Request(0,3,24,10,2),F(5)),
        ('Report 1 H3',example,Request(0,3,24,10,3),F(12,5)),
        ('Binding cap',example,Request(0,3,24,2,2),None),
        ('Insufficient hops',example,Request(0,3,24,10,1),None),
        ('Finish at event before drop',make(2,[(0,1)],[0,2,4],[[5],[0]]),Request(0,1,10,5,1),F(2)),
        ('Finish exactly at deadline',make(2,[(0,1)],[0,3],[[4]]),Request(0,1,12,4,1),F(3)),
        ('Just beyond deadline',make(2,[(0,1)],[0,3],[[4]]),Request(0,1,13,4,1),None),
        ('All zero',make(2,[(0,1)],[0,4],[[0]]),Request(0,1,1,10,1),None),
        ('Disconnected',make(3,[(0,1)],[0,4],[[8]]),Request(0,2,1,10,2),None),
        ('Cannot bridge outage',make(2,[(0,1)],[0,1,2,3],[[5],[0],[5]]),Request(0,1,6,5,1),None),
        ('Supports multiple intervals',make(2,[(0,1)],[0,1,2,4],[[6],[4],[5]]),Request(0,1,12,6,1),F(3)),
        ('Wait for capacity',make(2,[(0,1)],[0,2,6],[[0],[4]]),Request(0,1,8,4,1),F(4)),
        ('Cap limits positive result',make(2,[(0,1)],[0,10],[[10]]),Request(0,1,12,3,1),F(4)),
        ('Tied diamond paths',make(4,[(0,1),(0,2),(1,3),(2,3)],[0,8],[[4,4,4,4]]),Request(0,3,12,10,2),F(3)),
        ('Cycles and excess H',make(4,[(0,1),(1,2),(2,1),(2,3)],[0,8],[[5,5,5,5]]),Request(0,3,10,10,99),F(2)),
        ('Nonzero earliest time',make(2,[(0,1)],[7,9,12],[[0],[4]]),Request(0,1,8,4,1),F(11)),
    ]
    rows=[]
    for name,g,q,expected in cases:
        answers=[solve(g,q),solve(g,q,'bfs'),oracle(g,q)]
        assert all(finish(a)==expected for a in answers),(name,expected,answers)
        for a in answers: validate(g,q,a)
        rows.append({'case':name,'expected_finish':str(expected),'dp_finish':str(finish(answers[0])),'pass':True})
    for walk,want in [([0,1,2,1,3],(0,1,3)),([0,1,0,2,3],(0,2,3)),([0,1,2,1,2,3],(0,1,2,3))]:
        assert erase_cycles(walk)==want
    bad=[Request(0,0,1,1,1),Request(0,1,0,1,1),Request(0,1,1,0,1),Request(0,1,1,1,0)]
    for q in bad:
        try: solve(example,q)
        except AssertionError: pass
        else: raise AssertionError('Bad input was not rejected')
    return rows

def randomized_validation():
    count=0; accepted=0; property_checks=0
    for n in range(4,9):
        for seed in range(10):
            rng=random.Random(10000*n+seed)
            edges=[(u,v) for u in range(n) for v in range(n) if u!=v and rng.random()<.30]
            K=rng.choice([1,2,4,6]); times=[0]+sorted(rng.sample(range(1,12),K-1))+[12]
            g=make(n,edges,times,[[rng.choice([0,2,4,6,10]) for _ in edges] for _ in range(K)])
            for query in range(10):
                s,d=rng.sample(range(n),2)
                q=Request(s,d,rng.choice([1,6,12,24,48,96]),rng.choice([2,4,10]),rng.choice([1,2,3,n-1]))
                a=solve(g,q); b=solve(g,q,'bfs'); o=oracle(g,q)
                assert finish(a)==finish(b)==finish(o),(n,seed,query,q,a,b,o)
                for x in [a,b,o]: validate(g,q,x)
                count+=1; accepted+=a is not None
                if query<2:
                    value=lambda x: math.inf if x is None else x.finish
                    assert value(solve(g,Request(s,d,q.D,q.cap,q.H+1)))<=value(a)
                    assert value(solve(g,Request(s,d,q.D,q.cap+2,q.H)))<=value(a)
                    assert value(solve(g,Request(s,d,q.D+1,q.cap,q.H)))>=value(a)
                    assert value(solve(g,Request(s,d,q.D,q.cap,n-1)))<=value(a)
                    property_checks+=4
    return {'oracle_instances':count,'accepted':accepted,'mismatches':0,'monotonicity_assertions':property_checks,'property_violations':0}

def pilot_network(n,K,seed):
    rng=random.Random(seed)
    links={tuple(sorted((v,rng.randrange(v)))) for v in range(1,n)}
    while len(links)<2*n:
        links.add(tuple(sorted(rng.sample(range(n),2))))
    edges=sorted([edge for u,v in links for edge in [(u,v),(v,u)]])
    times=[100*k//K for k in range(K+1)]
    caps=[[rng.choice([0,5,10,20]) for _ in edges] for _ in range(K)]
    request_rng=random.Random(seed+500000)
    requests=[(*request_rng.sample(range(n),2),200,20) for _ in range(10)]
    return make(n,edges,times,caps),requests

def timed(g,q,method):
    a=solve(g,q,method)  # warm up
    vals=[]
    for _ in range(3):
        start=time.perf_counter_ns(); a2=solve(g,q,method); end=time.perf_counter_ns()
        assert a2==a
        vals.append((end-start)/1e6)
    validate(g,q,a)
    return a,statistics.median(vals)

def run_pilot():
    rows=[]
    # Size pilot and H sweep share n=50, K=10 instances exactly.
    for n in [20,50,100]:
        for seed in range(5):
            g,requests=pilot_network(n,10,seed)
            for qi,(s,d,D,cap) in enumerate(requests):
                u,ut=timed(g,Request(s,d,D,cap,n-1),'dp')
                for H in ([2,4,6] if n==50 else [4]):
                    q=Request(s,d,D,cap,H)
                    if (seed+qi)%2:
                        b,bt=timed(g,q,'bfs'); a,dt=timed(g,q,'dp')
                    else:
                        a,dt=timed(g,q,'dp'); b,bt=timed(g,q,'bfs')
                    assert finish(a)==finish(b)
                    assert a is None or (u is not None and a.finish>=u.finish)
                    rows.append({'n':n,'m':len(g.edges),'K':10,'H':H,'seed':seed,'query':qi,
                        'accepted':int(a is not None),'unconstrained_accepted':int(u is not None),
                        'finish':float(a.finish) if a else None,'unconstrained_finish':float(u.finish) if u else None,
                        'delay_percent':100*float((a.finish-u.finish)/u.finish) if a and u else None,
                        'rate':a.rate if a else None,'hops':len(a.path)-1 if a else None,
                        'dp_ms':dt,'bfs_ms':bt,'unconstrained_ms':ut})
    krows=[]
    for K in [1,5,10,20]:
        for seed in range(5):
            g,requests=pilot_network(50,K,seed)
            for qi,(s,d,D,cap) in enumerate(requests[:3]):
                a,t=timed(g,Request(s,d,D,cap,4),'dp')
                krows.append({'n':50,'m':len(g.edges),'K':K,'H':4,'seed':seed,'query':qi,'dp_ms':t,'windows':K*(K+1)//2})
    return rows,krows

def summarize(rows):
    groups={}
    for r in rows: groups.setdefault((r['n'],r['H']),[]).append(r)
    out=[]
    for (n,H),rs in sorted(groups.items()):
        q1,q3=statistics.quantiles([r['dp_ms'] for r in rs],n=4,method='inclusive')[::2]
        delay=[r['delay_percent'] for r in rs if r['delay_percent'] is not None]
        seed_rates=[statistics.mean(r['accepted'] for r in rs if r['seed']==s)*100 for s in range(5)]
        out.append({'n':n,'H':H,'requests':len(rs),'accepted':sum(r['accepted'] for r in rs),
            'unconstrained_accepted':sum(r['unconstrained_accepted'] for r in rs),
            'acceptance_percent':100*statistics.mean(r['accepted'] for r in rs),
            'seed_acceptance_range':[min(seed_rates),max(seed_rates)],
            'jointly_accepted':len(delay),'median_delay_percent':statistics.median(delay) if delay else None,
            'max_delay_percent':max(delay) if delay else None,
            'dp_median_ms':statistics.median(r['dp_ms'] for r in rs),'dp_IQR_ms':[q1,q3],
            'bfs_median_ms':statistics.median(r['bfs_ms'] for r in rs),
            'unconstrained_median_ms':statistics.median(r['unconstrained_ms'] for r in rs)})
    return out

def main():
    ap=argparse.ArgumentParser();ap.add_argument('--out',default='results');args=ap.parse_args()
    dest=Path(args.out);dest.mkdir(parents=True,exist_ok=True)
    fixed=deterministic_tests(); print('Deterministic cases passed:',len(fixed),flush=True)
    validation=randomized_validation();print('Validation:',validation,flush=True)
    rows,krows=run_pilot(); summary=summarize(rows)
    ksummary=[{'K':K,'windows':K*(K+1)//2,'requests':15,'median_ms':statistics.median(r['dp_ms'] for r in krows if r['K']==K)} for K in [1,5,10,20]]
    result={'run_date':'2026-11-14','environment':{'python':platform.python_version(),'platform':platform.platform(),
        'CPU':next(line.split(':',1)[1].strip() for line in open('/proc/cpuinfo') if line.startswith('model name')),
        'logical_cpus':os.cpu_count(),'timing':'perf_counter_ns, warm-up + 3 repeats, median per query'},
        'deterministic':fixed,'cycle_unit_tests':3,'invalid_input_tests':4,'validation':validation,
        'pilot_summary':summary,'K_summary':ksummary,
        'source_sha256':hashlib.sha256(Path(__file__).read_bytes()).hexdigest()}
    (dest/'results.json').write_text(json.dumps(result,indent=2))
    for name,records in [('pilot.csv',rows),('K_pilot.csv',krows),('deterministic.csv',fixed)]:
        with open(dest/name,'w',newline='') as f:
            w=csv.DictWriter(f,fieldnames=records[0]);w.writeheader();w.writerows(records)
    print(json.dumps({'pilot_summary':summary,'K_summary':ksummary},indent=2),flush=True)

if __name__=='__main__': main()
