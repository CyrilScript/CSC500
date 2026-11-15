# How the reservation algorithm works

## The problem

A request specifies a source, destination, data volume `D`, earliest start, latest
finish, maximum rate `Mmax`, and maximum number of edges `H`. A reservation uses
one fixed route and one constant rate for the whole transfer. It may wait before
starting, but it cannot pause, change its rate, or switch routes midway.

We seek the feasible reservation with the **earliest finish**, not necessarily
the earliest start or the shortest route. Capacities are known, piecewise
constant, and reservations use half-open intervals `[start, finish)`.

## Turn time into exact event windows

Let `t[0] ... t[K]` contain every capacity-change event and both request bounds.
For a candidate window `[t[i], t[j])`, replace each edge capacity by its minimum
over all intervals in that window. A rate supported by that minimum is available
throughout the transfer. The actual finish may be between events: it is the exact
rational value `t[i] + D/rate`.

The experiment generator uses integer booking times. The solver searches their
event boundaries and computes fractional finishes; it does not round a finish to
the next integer time slot.

## Method 1 — Hop-layer dynamic programming

`W[h, v]` is the largest bottleneck rate of an exactly `h`-edge walk from the
source to `v`, capped at `Mmax`. Initialize the source in layer zero to `Mmax`
and all other values to zero. For every usable edge `(u, v)`, calculate

```text
candidate = min(previous_layer[u], window_capacity[u, v])
current_layer[v] = max(current_layer[v], candidate)
```

Each layer is a separate array, so a relaxation cannot accidentally use an extra
edge in the same layer. Save predecessors, select the best destination value
over layers `1 ... min(H, n-1)`, recover the walk, and remove cycles. Removing a
cycle reduces hops and cannot lower its bottleneck.

The cap changes no attainable completion optimum: allocating more than `Mmax`
is forbidden. The implementation can stop extending hop layers when it reaches
that cap, or when an entire layer is unreachable.

## Method 2 — Threshold search with BFS

Take the distinct positive capacities in the capped window. At a candidate rate,
keep only edges supporting that rate. Breadth-first search finds the minimum
number of edges to the destination. The candidate is feasible precisely when
that number is at most `H`.

Feasibility is monotone in the rate, so binary search finds the highest feasible
threshold. This is an exact constrained comparator, not a heuristic. It shares
event-window handling with DP, but uses a different path-search procedure.

## The unconstrained baseline

Run the same refined DP solver with `H = n-1`. Any feasible walk can lose its
cycles, so this removes the active hop restriction without searching longer
walks. Its completion optimum is a lower bound on the constrained optimum.
It is **not a reproduction** of Balman et al.'s Java implementation.

## Why event enumeration is complete

Take any feasible fixed-rate reservation starting inside an elementary interval.
Shift it to that interval's left boundary while preserving its duration. The
added prefix has the same capacities as at the original start, and the removed
suffix is unnecessary. Finish is no later. Extending its checked window to the
first event at or after this new finish adds no capacity change. Therefore, an
enumerated event window supports a reservation at least as good.

A finish exactly at a capacity drop remains valid: the capacity at the finish
instant lies outside the half-open reservation interval.

## Safe pruning used in both constrained methods

For one start, expanding a window only decreases or preserves edge minima.
Its best available rate therefore cannot increase. Consequently:

1. Stop that start after the first feasible window. Later windows cannot finish
   earlier for the same start.
2. Stop when no positive-rate route exists. A larger window cannot restore one.
3. Stop when even the current candidate finish cannot improve the best result.
4. Stop considering later starts when `start + D/Mmax` cannot beat the best
   finish. That expression is a lower bound for every feasible duration.

Strict improvement retains the first tied optimum. Different exact methods may
return different routes at the same optimum finish; matching paths is not a
correctness requirement.

## Bounds and independent validation

Without pruning, there are `K(K+1)/2` windows. DP needs
`O(K² H' (n+m))` search operations, where `H' = min(H,n-1)`.
Working space is `O(H'n+n+m)`; including the supplied capacity matrix and event
times gives `O(Km+K+H'n+n+m)`. Exact rational arithmetic adds numeric bit costs.
Pruning improves instances but does not improve these worst-case bounds.

For `q` distinct positive capped capacities, the threshold/BFS comparator takes
`O((n+m) log(q+2))` per window, including threshold sorting. Its working space is
`O(n+m)`. The small number of rate levels in this study helps explain its runtime
advantage, without implying that it is best for every capacity distribution.

The original `reference_experiment.py` remains unchanged. Its simple-path oracle
uses maximal supporting time runs, not event-window enumeration or hop-layer
labels. The refined methods pass its 500-instance comparison and 16 targeted
cases. Further small cases compare the refined method, the original unpruned
solver, the oracle, and pruning disabled. Every archived accepted reservation is
also checked against the original background-reservation schedule.

Related sources: [Balman et al.](https://doi.org/10.1109/SC.2010.4),
[Bellman](https://doi.org/10.1090/qam/102435), and
[MIT's BFS notes](https://ocw.mit.edu/courses/6-006-introduction-to-algorithms-spring-2020/resources/mit6_006s20_lec9/).
