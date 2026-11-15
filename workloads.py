"""Generate and independently audit feasible background reservations."""
from collections import deque
from dataclasses import dataclass, asdict
from fractions import Fraction
import hashlib
import json
import random

from reference_experiment import Network, Request

HORIZON = 100


@dataclass(frozen=True)
class Booking:
    path: tuple[int, ...]
    rate: int
    start: int
    finish: int


@dataclass(frozen=True)
class Dataset:
    network: Network
    base_rates: tuple[int, ...]
    bookings: tuple[Booking, ...]
    dense: tuple[tuple[int, ...], ...]
    requested: int
    attempts: int
    utilization: float
    identifier: str


def physical_network(n, degree, seed):
    if not (2 <= degree < n) or (n * degree) % 2:
        raise ValueError('Use an achievable integer mean physical degree')
    rng = random.Random(seed)
    links = {tuple(sorted((v, rng.randrange(v)))) for v in range(1, n)}
    while len(links) < n * degree // 2:
        links.add(tuple(sorted(rng.sample(range(n), 2))))
    edges = tuple(sorted(edge for u, v in links for edge in ((u, v), (v, u))))
    # Shared physical links retain the same capacity in the degree comparison.
    rates = tuple(random.Random(f'capacity|{seed}|{min(u,v)}|{max(u,v)}').choice((10, 20, 40)) for u, v in edges)
    return edges, rates


def supporting_path(n, adjacency, capacities, s, d, rate):
    pred = [-1] * n
    pred[s] = s
    todo = deque([s])
    while todo:
        u = todo.popleft()
        for v, e in adjacency[u]:
            if pred[v] < 0 and capacities[e] >= rate:
                pred[v] = u
                if v == d:
                    path = [d]
                    while path[-1] != s:
                        path.append(pred[path[-1]])
                    return tuple(reversed(path))
                todo.append(v)
    return None


def build_dataset(n, degree, target, seed):
    edges, base = physical_network(n, degree, seed)
    adjacency = [[] for _ in range(n)]
    for e, (u, v) in enumerate(edges):
        adjacency[u].append((v, e))
    index = {edge: e for e, edge in enumerate(edges)}
    dense = [list(base) for _ in range(HORIZON)]
    rng = random.Random(1000000 + seed)
    bookings, attempts = [], 0
    while len(bookings) < target and attempts < max(100, 50 * target):
        attempts += 1
        s, d = rng.sample(range(n), 2)
        start = rng.randrange(90)
        end = min(HORIZON, start + rng.choice((10, 20, 30)))
        rate = rng.choice((5, 10, 20))
        available = [min(dense[t][e] for t in range(start, end)) for e in range(len(edges))]
        path = supporting_path(n, adjacency, available, s, d, rate)
        if path is None:
            continue
        for edge in zip(path, path[1:]):
            e = index[edge]
            for t in range(start, end):
                dense[t][e] -= rate
        bookings.append(Booking(path, rate, start, end))
    times = tuple(sorted({0, HORIZON} | {x for b in bookings for x in (b.start, b.finish)}))
    g = Network(n, edges, times, tuple(tuple(dense[t]) for t in times[:-1]))
    used = sum(sum(base) - sum(row) for row in dense)
    dataset = Dataset(g, base, tuple(bookings), tuple(tuple(r) for r in dense), target,
                      attempts, used / (HORIZON * sum(base)), f'n{n}_degree{degree}_R{target}_seed{seed:02d}')
    audit(dataset)
    return dataset


def audit(ds):
    """Rebuild loads using event differences, independently of the generator."""
    g = ds.network
    index = {edge: e for e, edge in enumerate(g.edges)}
    changes = [[0] * len(g.edges) for _ in range(HORIZON + 1)]
    for b in ds.bookings:
        if not (0 <= b.start < b.finish <= HORIZON and b.rate > 0 and len(b.path) == len(set(b.path))):
            raise ValueError('Invalid background reservation')
        for edge in zip(b.path, b.path[1:]):
            e = index[edge]
            changes[b.start][e] += b.rate
            changes[b.finish][e] -= b.rate
    used = [0] * len(g.edges)
    for t in range(HORIZON):
        for e, maximum in enumerate(ds.base_rates):
            used[e] += changes[t][e]
            expected = maximum - used[e]
            if not (0 <= expected <= maximum) or expected != ds.dense[t][e]:
                raise ValueError('Capacity conservation or no-overbooking check failed')
    for k, (a, b) in enumerate(zip(g.times, g.times[1:])):
        if any(ds.dense[t] != g.caps[k] for t in range(a, b)):
            raise ValueError('Compressed event schedule differs from original schedule')
    for e in range(len(g.edges)):
        if used[e] + changes[HORIZON][e] != 0:
            raise ValueError('Background reservation load did not close')
    return True


def original_schedule_validate(ds, q, answer):
    if answer is None:
        return
    if not (answer.path[0] == q.s and answer.path[-1] == q.d and
            len(set(answer.path)) == len(answer.path) and len(answer.path) - 1 <= q.H and
            0 < answer.rate <= q.cap and 0 <= answer.start < answer.finish <= HORIZON and
            answer.rate * (answer.finish - answer.start) == q.D):
        raise ValueError('Invalid query reservation')
    index = {edge: e for e, edge in enumerate(ds.network.edges)}
    for edge in zip(answer.path, answer.path[1:]):
        e = index[edge]
        for t in range(HORIZON):
            if max(answer.start, t) < min(answer.finish, t + 1) and answer.rate > ds.dense[t][e]:
                raise ValueError('Query reservation exceeds original residual capacity')


def query_pairs(n, seed, count=20):
    rng = random.Random(500000 + seed)
    pairs = []
    while len(pairs) < count:
        pair = tuple(rng.sample(range(n), 2))
        if pair not in pairs:
            pairs.append(pair)
    return pairs


def archive_record(ds):
    g = ds.network
    schedule_payload = json.dumps([g.n, g.edges, g.times, g.caps], separators=(',', ':')).encode()
    return {'id': ds.identifier, 'n': g.n, 'edges': g.edges, 'physical_rates': ds.base_rates,
            'bookings': [asdict(b) for b in ds.bookings], 'requested_bookings': ds.requested,
            'realized_bookings': len(ds.bookings), 'attempts': ds.attempts, 'K': len(g.caps),
            'utilization': ds.utilization, 'schedule_sha256': hashlib.sha256(schedule_payload).hexdigest()}
