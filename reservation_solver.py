"""Exact earliest-completion solvers with justified pruning.

The original unpruned reference remains in reference_experiment.py.
All returned times are Fractions. No third-party dependencies are required.
"""
from collections import deque
from fractions import Fraction as F

from reference_experiment import Network, Request, Answer, check_input, erase_cycles


def check(g, q):
    try:
        check_input(g, q)
        assert all(isinstance(t, int) for t in g.times)
        assert all(isinstance(x, int) for row in g.caps for x in row)
        assert isinstance(q.D, int) and isinstance(q.cap, int)
    except (AssertionError, TypeError) as exc:
        raise ValueError('Expected a valid integer-capacity network and positive, distinct-endpoint request') from exc


def hop_layers(g, capacities, q):
    """Find the widest capped walk within H, then remove any cycles."""
    limit = min(q.H, g.n - 1)
    prev = [0] * g.n
    prev[q.s] = q.cap
    parents = [None]
    width, best_layer = 0, 0
    for h in range(1, limit + 1):
        curr, pred = [0] * g.n, [-1] * g.n
        for e, (u, v) in enumerate(g.edges):
            if prev[u] and capacities[e]:
                value = min(prev[u], capacities[e])
                if value > curr[v]:
                    curr[v], pred[v] = value, u
        parents.append(pred)
        if curr[q.d] > width:
            width, best_layer = curr[q.d], h
        # No feasible rate can exceed the request cap. Empty layers cannot grow.
        if width == q.cap or not any(curr):
            break
        prev = curr
    if not width:
        return None
    v, walk = q.d, [q.d]
    for h in range(best_layer, 0, -1):
        v = parents[h][v]
        walk.append(v)
    return width, erase_cycles(reversed(walk))


def threshold_bfs(g, capacities, q, adjacency):
    rates = sorted({x for x in capacities if x > 0})
    def reachable(rate):
        depth, pred = [-1] * g.n, [-1] * g.n
        depth[q.s] = 0
        todo = deque([q.s])
        while todo:
            u = todo.popleft()
            if depth[u] >= q.H:
                continue
            for v, e in adjacency[u]:
                if capacities[e] >= rate and depth[v] < 0:
                    depth[v], pred[v] = depth[u] + 1, u
                    if v == q.d:
                        path = [v]
                        while path[-1] != q.s:
                            path.append(pred[path[-1]])
                        return tuple(reversed(path))
                    todo.append(v)
        return None
    lo, hi, result = 0, len(rates) - 1, None
    while lo <= hi:
        mid = (lo + hi) // 2
        path = reachable(rates[mid])
        if path:
            result, lo = (rates[mid], path), mid + 1
        else:
            hi = mid - 1
    return result


def solve(g, q, method='dp', *, check_inputs=True, prune=True):
    """Return an optimal Answer or None.

    With validated immutable inputs, benchmarking uses check_inputs=False.
    prune=False disables time-window pruning, for validation experiments.
    Capping and the DP cap stop are exact even when pruning is disabled.
    """
    if check_inputs:
        check(g, q)
    if method not in ('dp', 'bfs'):
        raise ValueError('method must be dp or bfs')
    adjacency = [[] for _ in range(g.n)] if method == 'bfs' else None
    if adjacency is not None:
        for e, (u, v) in enumerate(g.edges):
            adjacency[u].append((v, e))
    best = None
    shortest_duration = F(q.D, q.cap)
    for i, start in enumerate(g.times[:-1]):
        # All later starts have the same minimum possible duration.
        if prune and best is not None and start + shortest_duration >= best.finish:
            break
        c = [q.cap] * len(g.edges)
        for j in range(i + 1, len(g.times)):
            c = [a if a < b else b for a, b in zip(c, g.caps[j - 1])]
            found = hop_layers(g, c, q) if method == 'dp' else threshold_bfs(g, c, q, adjacency)
            if found is None:
                if prune:  # Extending the window cannot restore lost capacity.
                    break
                continue
            rate, path = found
            finish = F(start) + F(q.D, rate)
            if finish <= g.times[j]:
                if best is None or finish < best.finish:
                    best = Answer(path, rate, F(start), finish)
                if prune:  # Later windows cannot offer a higher rate for this start.
                    break
            elif prune and best is not None and finish >= best.finish:
                break
    return best
