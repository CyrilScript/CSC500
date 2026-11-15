"""Correctness tests for the extension study's extra method and baselines."""
from dataclasses import replace
from pathlib import Path
import random
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import reference_experiment as reference
import reservation_solver as solver
import extension_study as ext
from workloads import audit


def finish(a):
    return None if a is None else a.finish


class ExtensionTests(unittest.TestCase):
    def test_all_exact_methods_match_the_independent_oracle(self):
        """Fresh random instances, wider ranges than the frozen validation."""
        cases = feasible = 0
        for trial in range(600):
            rng = random.Random(424242 + trial)
            n = rng.randint(2, 7)
            edges = [(u, v) for u in range(n) for v in range(n)
                     if u != v and rng.random() < rng.choice([0.2, 0.4, 0.7])]
            if not edges:
                continue
            horizon = rng.choice([5, 12, 30])
            K = rng.randint(1, min(8, horizon))
            t0 = rng.choice([0, 3])
            times = [t0] + sorted(rng.sample(range(t0 + 1, t0 + horizon), K - 1)) + [t0 + horizon]
            levels = rng.choice([[0, 1, 2, 3, 5, 7, 11, 13], [0, 4, 4, 9], list(range(1, 10))])
            g = reference.make(n, edges, times, [[rng.choice(levels) for _ in edges] for _ in range(K)])
            for _ in range(3):
                s, d = rng.sample(range(n), 2)
                q = reference.Request(s, d, rng.randint(1, 60), rng.randint(1, 14), rng.randint(1, n + 1))
                expected = reference.oracle(g, q)
                for method in ext.EXACT:
                    for prune in (True, False):
                        answer = ext.solve(g, q, method, prune=prune)
                        self.assertEqual(finish(answer), finish(expected), (trial, q, method, prune))
                        reference.validate(g, q, answer)   # path, hop bound, capacity, volume
                self.assertEqual(finish(solver.solve(g, q)), finish(expected))
                cases += 1
                feasible += expected is not None
        self.assertGreater(cases, 1500)
        self.assertGreater(feasible, 300)

    def test_report_example_with_frontier_method(self):
        g = reference.make(4, [(0, 1), (0, 2), (1, 3), (2, 1)], [0, 2, 10], [[4, 10, 10, 10], [8, 10, 10, 10]])
        two = ext.solve(g, reference.Request(0, 3, 24, 10, 2), 'dp_frontier')
        three = ext.solve(g, reference.Request(0, 3, 24, 10, 3), 'dp_frontier')
        self.assertEqual((two.path, two.rate, two.start, two.finish), ((0, 1, 3), 8, 2, 5))
        self.assertEqual((three.path, three.rate, three.finish), ((0, 2, 1, 3), 10, reference.F(12, 5)))

    def test_heuristics_can_return_overlong_routes_on_the_report_example(self):
        """All four vertices are within two hops of s, yet the widest route needs three."""
        g = reference.make(4, [(0, 1), (0, 2), (1, 3), (2, 1)], [0, 2, 10], [[4, 10, 10, 10], [8, 10, 10, 10]])
        q = reference.Request(0, 3, 24, 10, 2)
        self.assertEqual(ext.nodes_within(g, 0, 2), {0, 1, 2, 3})
        for heuristic in (ext.reachable_filter, ext.widest_then_reject):
            self.assertEqual(len(heuristic(g, q).path) - 1, 3)
        self.assertEqual(len(solver.solve(g, q).path) - 1, 2)

    def test_reachable_filter_removes_far_vertices(self):
        chain = reference.make(4, [(0, 1), (1, 2), (2, 3)], [0, 10], [[5, 5, 5]])
        self.assertEqual(ext.nodes_within(chain, 0, 2), {0, 1, 2})
        self.assertIsNone(ext.reachable_filter(chain, reference.Request(0, 3, 10, 5, 2)))

    def test_custom_workloads_are_audited_reproducible_and_change_only_what_they_claim(self):
        coarse = ext.build_custom(20, 4, 25, 1, granularity=10)
        again = ext.build_custom(20, 4, 25, 1, granularity=10)
        fine = ext.build_custom(20, 4, 25, 1, fine_rates=True)
        self.assertEqual(coarse, again)
        self.assertTrue(audit(coarse) and audit(fine))
        self.assertTrue(all(b.start % 10 == 0 for b in coarse.bookings))
        self.assertEqual(coarse.network.edges, fine.network.edges)
        self.assertGreater(ext.capped_levels(fine, 20), ext.capped_levels(coarse, 20))
        with self.assertRaises(ValueError):
            audit(replace(fine, bookings=(replace(fine.bookings[0], rate=10000),) + fine.bookings[1:]))


if __name__ == '__main__':
    unittest.main()
