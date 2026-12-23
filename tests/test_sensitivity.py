"""Tests for deterministic OAT sensitivity analysis."""

from __future__ import annotations

import unittest

from app import ahp, scoring, sensitivity
from app.models import default_configurations


class SensitivityTests(unittest.TestCase):
    def setUp(self) -> None:
        self.ahp = ahp.consistency(ahp.default_matrix())
        self.configs = [scoring.evaluate_configuration(cfg, self.ahp) for cfg in default_configurations()]

    def test_scoring_sensitivity_respects_bounds(self) -> None:
        rows = sensitivity.scoring_sensitivity("A", (1, 4, 2), self.ahp.weights)
        perturbed = {(row.dimension, row.perturbed_score) for row in rows}
        self.assertIn(("CE", 2), perturbed)
        self.assertNotIn(("CE", 0), perturbed)
        self.assertIn(("MR", 3), perturbed)
        self.assertNotIn(("MR", 5), perturbed)
        self.assertTrue(all(1 <= row.perturbed_score <= 4 for row in rows))
        self.assertTrue(all(1.0 <= row.perturbed_composite <= 4.0 for row in rows))

    def test_scoring_sensitivity_changes_one_dimension(self) -> None:
        rows = sensitivity.scoring_sensitivity("A", (2, 3, 4), self.ahp.weights)
        for row in rows:
            self.assertIn(row.dimension, {"CE", "MR", "DL"})
            self.assertEqual(abs(row.perturbed_score - row.original_score), 1)
            self.assertAlmostEqual(
                row.delta,
                row.perturbed_composite - row.baseline_composite,
                places=9,
            )

    def test_weight_perturbation_and_renormalisation(self) -> None:
        weights = self.ahp.weights
        increased = sensitivity.perturb_weight(weights, 0, 0.10)
        decreased = sensitivity.perturb_weight(weights, 0, -0.10)
        self.assertAlmostEqual(sum(increased), 1.0, places=9)
        self.assertAlmostEqual(sum(decreased), 1.0, places=9)
        self.assertTrue(all(value > 0 for value in increased))
        self.assertTrue(all(value > 0 for value in decreased))
        self.assertGreater(increased[0], weights[0])
        self.assertLess(decreased[0], weights[0])
        # A 10% relative change must not be a +10 percentage-point change.
        self.assertAlmostEqual(increased[0], weights[0] * 1.10 / (1 + weights[0] * 0.10), places=9)

    def test_weight_sensitivity_rows(self) -> None:
        rows = sensitivity.weight_sensitivity("A", (4, 4, 4), self.ahp.weights, 0.10)
        self.assertEqual(len(rows), 6)
        for row in rows:
            self.assertAlmostEqual(sum(row.perturbed_weights), 1.0, places=9)
            self.assertTrue(all(1.0 <= row.perturbed_composite <= 4.0 for _ in [0]))

    def test_ranking_changed_helper(self) -> None:
        changed = sensitivity.ranking_changed(self.configs, sensitivity.perturb_weight(self.ahp.weights, 2, 0.10))
        self.assertFalse(changed)
        # Extreme synthetic case: swap-like emphasis should be detectable.
        extreme = sensitivity.perturb_weight((0.34, 0.33, 0.33), 0, 0.5)
        self.assertAlmostEqual(sum(extreme), 1.0, places=9)

    def test_invalid_perturbation_rejected(self) -> None:
        with self.assertRaises(ValueError):
            sensitivity.perturb_weight(self.ahp.weights, 0, -1.0)
        with self.assertRaises(ValueError):
            sensitivity.weight_sensitivity("A", (1, 1, 1), self.ahp.weights, 0.0)


if __name__ == "__main__":
    unittest.main()
