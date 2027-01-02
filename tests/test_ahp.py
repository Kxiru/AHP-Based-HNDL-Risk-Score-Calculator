"""Tests for AHP matrix handling, eigenvector weighting and consistency."""

from __future__ import annotations

import unittest

from app import ahp


class AhpTests(unittest.TestCase):
    def test_default_matrix_weights_and_consistency(self) -> None:
        result = ahp.consistency(ahp.default_matrix())
        self.assertAlmostEqual(result.weights[0], 0.2857, places=4)
        self.assertAlmostEqual(result.weights[1], 0.1429, places=4)
        self.assertAlmostEqual(result.weights[2], 0.5714, places=4)
        self.assertAlmostEqual(sum(result.weights), 1.0, places=9)
        self.assertAlmostEqual(result.lambda_max, 3.0, places=3)
        self.assertAlmostEqual(result.ci, 0.0, places=3)
        self.assertAlmostEqual(result.ri, 0.58, places=2)
        self.assertAlmostEqual(result.cr, 0.0, places=3)
        self.assertTrue(result.is_consistent)

    def test_eigenvector_is_normalised_and_positive(self) -> None:
        weights = ahp.principal_eigenvector(ahp.default_matrix())
        self.assertEqual(len(weights), 3)
        self.assertTrue(all(weight > 0 for weight in weights))
        self.assertAlmostEqual(sum(weights), 1.0, places=9)

    def test_matrix_reciprocity_enforced(self) -> None:
        matrix = ahp.default_matrix()
        ahp.set_comparison(matrix, 0, 2, 3)
        self.assertAlmostEqual(matrix[0][2], 3.0, places=9)
        self.assertAlmostEqual(matrix[2][0], 1.0 / 3.0, places=9)
        ahp.validate_matrix(matrix)

    def test_invalid_reciprocal_detected(self) -> None:
        matrix = ahp.default_matrix()
        matrix[2][0] = 1.0
        with self.assertRaises(ahp.AhpError):
            ahp.validate_matrix(matrix)

    def test_invalid_values_rejected(self) -> None:
        matrix = ahp.default_matrix()
        matrix[0][1] = 0
        with self.assertRaises(ahp.AhpError):
            ahp.validate_matrix(matrix)
        with self.assertRaises(ahp.AhpError):
            ahp.parse_saaty("10")
        with self.assertRaises(ahp.AhpError):
            ahp.parse_saaty("0")
        with self.assertRaises(ahp.AhpError):
            ahp.parse_saaty("abc")

    def test_ce_vs_mr_three_reference_values(self) -> None:
        matrix = ahp.default_matrix()
        ahp.set_comparison(matrix, 0, 1, 3)
        result = ahp.consistency(matrix)
        for actual, expected in zip(result.weights, (0.320, 0.122, 0.558)):
            self.assertAlmostEqual(actual, expected, places=3)
        self.assertAlmostEqual(result.cr, 0.016, places=3)

    def test_single_inconsistent_triad_exceeds_threshold(self) -> None:
        matrix = ahp.default_matrix()
        ahp.set_comparison(matrix, 0, 1, 9)
        self.assertGreater(ahp.consistency(matrix).cr, 0.10)

    def test_weights_sum_to_one_and_lie_in_open_unit_interval(self) -> None:
        for value in (1.0 / 9.0, 1.0 / 3.0, 1, 3, 9):
            matrix = ahp.default_matrix()
            ahp.set_comparison(matrix, 1, 2, value)
            weights = ahp.consistency(matrix).weights
            with self.subTest(value=value):
                self.assertAlmostEqual(sum(weights), 1.0, places=9)
                self.assertTrue(all(0.0 < weight < 1.0 for weight in weights))

    def test_inconsistent_matrix_detected(self) -> None:
        matrix = ahp.default_matrix()
        ahp.set_comparison(matrix, 0, 1, 9)
        ahp.set_comparison(matrix, 0, 2, 9)
        ahp.set_comparison(matrix, 1, 2, 1.0 / 9.0)
        result = ahp.consistency(matrix)
        self.assertGreater(result.cr, 0.10)
        self.assertFalse(result.is_consistent)

    def test_convergence_error_for_impossible_case(self) -> None:
        # The implementation checks convergence; a zero-iteration limit forces it.
        with self.assertRaises(ahp.ConvergenceError):
            ahp.principal_eigenvector(ahp.default_matrix(), max_iterations=0)


if __name__ == "__main__":
    unittest.main()
