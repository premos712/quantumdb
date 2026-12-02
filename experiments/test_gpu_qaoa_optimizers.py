#!/usr/bin/env python3
"""Focused tests for GPU-runner objectives, dispatch, and reproducibility."""

import unittest

import numpy as np

from qiskit.quantum_info import SparsePauliOp

from experiments.gpu_qaoa_refinement import (
    DEFAULT_SHOTS,
    OBJECTIVE_MODES,
    OPTIMIZERS,
    _budget_kind,
    _diagonal_ising_terms,
    _run_optimizer,
    _sampled_qubo_energy,
)


def quadratic(point):
    point = np.asarray(point, dtype=float)
    return float(np.sum((point - 0.25) ** 2))


class OptimizerDispatchTest(unittest.TestCase):
    def test_shot_objective_is_the_default_interface(self):
        self.assertEqual(OBJECTIVE_MODES[0], "shot")
        self.assertEqual(DEFAULT_SHOTS, 10_240)

    def test_counts_use_qiskit_bit_order_and_add_qubo_offset(self):
        operator = SparsePauliOp.from_list(
            [("ZI", 1.0), ("IZ", 2.0), ("ZZ", 3.0)]
        )
        terms = _diagonal_ising_terms(operator)
        counts = {"00": 1, "01": 2, "10": 3, "11": 4}

        # Per-state energies including offset 5 are 11, 1, 3, and 5.
        expected = (11 + 2 * 1 + 3 * 3 + 4 * 5) / 10
        self.assertEqual(_sampled_qubo_energy(counts, terms, 5.0), expected)

    def test_shot_objective_rejects_non_diagonal_operator(self):
        operator = SparsePauliOp.from_list([("XI", 1.0)])
        with self.assertRaisesRegex(ValueError, "diagonal Ising"):
            _diagonal_ising_terms(operator)

    def test_all_supported_optimizers_return_finite_results(self):
        budgets = {"cobyla": 8, "nft": 8, "spsa": 1, "aqgd": 1}
        initial = np.asarray([0.5, -0.5], dtype=float)

        for name in OPTIMIZERS:
            with self.subTest(optimizer=name):
                result = _run_optimizer(
                    name, quadratic, initial, budgets[name], seed=7
                )
                self.assertTrue(np.isfinite(result.fun))
                self.assertEqual(np.asarray(result.x).shape, initial.shape)

    def test_budget_kind_distinguishes_calls_from_iterations(self):
        self.assertEqual(_budget_kind("cobyla"), "function_evaluations")
        self.assertEqual(_budget_kind("nft"), "function_evaluations")
        self.assertEqual(_budget_kind("spsa"), "iterations")
        self.assertEqual(_budget_kind("aqgd"), "iterations")

    def test_spsa_seed_is_reproducible(self):
        initial = np.asarray([0.5, -0.5], dtype=float)
        first = _run_optimizer("spsa", quadratic, initial, 2, seed=19)
        second = _run_optimizer("spsa", quadratic, initial, 2, seed=19)
        np.testing.assert_allclose(first.x, second.x, rtol=0.0, atol=0.0)
        self.assertEqual(first.fun, second.fun)


if __name__ == "__main__":
    unittest.main()
