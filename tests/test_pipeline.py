"""Correctness tests for the solvers, generated schedules, and study design."""
from dataclasses import replace
from fractions import Fraction as F
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import reference_experiment as reference
import reservation_solver as solver
from full_evaluation import settings, protocol, validate_reference
from workloads import build_dataset, audit, original_schedule_validate


class PipelineTests(unittest.TestCase):
    def test_optimized_solvers_against_independent_oracle_and_boundaries(self):
        result = validate_reference()
        self.assertEqual(result['targeted_cases'], 16)
        self.assertEqual(result['random_validation']['oracle_instances'], 500)
        self.assertEqual(result['random_validation']['mismatches'], 0)

    def test_optimized_pruning_preserves_original_unpruned_optimum(self):
        for seed in range(5):
            g = build_dataset(5, 2, 3, seed).network
            for volume in (6, 24, 60):
                for hops in (1, 2, 4):
                    q = reference.Request(0, 4, volume, 20, hops)
                    answers = [reference.solve(g, q), reference.oracle(g, q),
                               solver.solve(g, q), solver.solve(g, q, 'bfs'),
                               solver.solve(g, q, prune=False)]
                    self.assertEqual(len({None if a is None else a.finish for a in answers}), 1)

    def test_reservations_are_reproducible_and_nested_across_load_targets(self):
        small = build_dataset(20, 4, 25, 3)
        repeated = build_dataset(20, 4, 25, 3)
        large = build_dataset(20, 4, 100, 3)
        self.assertEqual(small, repeated)
        self.assertEqual(small.bookings, large.bookings[:25])
        self.assertTrue(audit(large))
        self.assertEqual(len(large.bookings), 100)

    def test_audit_rejects_corrupted_background_booking(self):
        ds = build_dataset(5, 2, 3, 0)
        bad = replace(ds, bookings=(replace(ds.bookings[0], rate=10000),) + ds.bookings[1:])
        with self.assertRaises(ValueError):
            audit(bad)

    def test_original_schedule_validator_rejects_infeasible_query(self):
        ds = build_dataset(5, 2, 0, 0)
        u, v = ds.network.edges[0]
        q = reference.Request(u, v, 100, 100, 1)
        bad = reference.Answer((u, v), 100, F(0), F(1))
        with self.assertRaises(ValueError):
            original_schedule_validate(ds, q, bad)

    def test_all_requested_factor_ranges_and_replication_are_retained(self):
        cases = settings()
        self.assertEqual(len(cases), 11)
        self.assertEqual({s.n for s in cases}, {20, 50, 100})
        self.assertEqual({s.degree for s in cases}, {4, 8})
        self.assertEqual({s.background for s in cases}, {0, 25, 100})
        self.assertEqual({s.volume for s in cases}, {50, 200, 500})
        self.assertEqual({s.hops for s in cases}, {2, 4, 6, 49})
        self.assertEqual(protocol()['seeds'], list(range(10)))
        self.assertEqual(protocol()['queries_per_setting_and_seed'], 20)

    def test_bad_request_has_an_explicit_error(self):
        g = build_dataset(5, 2, 0, 0).network
        with self.assertRaises(ValueError):
            solver.solve(g, reference.Request(0, 0, 10, 20, 4))


if __name__ == '__main__':
    unittest.main()
