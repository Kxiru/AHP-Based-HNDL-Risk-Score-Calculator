"""Tests for deterministic OAT sensitivity analysis."""

from __future__ import annotations

import unittest

from app import ahp, scoring, sensitivity
from app.models import ConfigurationResult, DimensionScores, default_configurations


class SensitivityTests(unittest.TestCase):
    def setUp(self) -> None:
        self.ahp = ahp.consistency(ahp.default_matrix())
        self.configs = [scoring.evaluate_configuration(cfg, self.ahp) for cfg in default_configurations()]

    def test_judgement_sensitivity_matches_report_table(self) -> None:
        rows = sensitivity.judgement_sensitivity(ahp.default_matrix(), self.configs)
        self.assertEqual(len(rows), 6)
        by_change = {(r.comparison, r.original_value, r.perturbed_value): r for r in rows}
        row = by_change[("DL vs CE", 2.0, 1.0)]
        self.assertEqual([round(w, 3) for w in row.weights], [0.376, 0.149, 0.474])
        self.assertAlmostEqual(row.cr, 0.046, places=3)
        row = by_change[("DL vs MR", 4.0, 5.0)]
        self.assertEqual([round(w, 3) for w in row.weights], [0.276, 0.128, 0.595])
        self.assertFalse(any(r.ranking_changed for r in rows))
        self.assertGreater(rows[0].margin, 2.0)

    def test_judgement_sensitivity_flags_tipping_point(self) -> None:
        base = [
            ConfigurationResult(name, DimensionScores(*scores), (0.0, 0.0, 0.0), scoring.composite_score(self.ahp.weights, scores))
            for name, scores in (("A", (1, 1, 3)), ("B", (3, 3, 1)))
        ]
        rows = sensitivity.judgement_sensitivity(ahp.default_matrix(), base)
        tipping = [r for r in rows if r.ranking_changed]
        self.assertEqual([(r.comparison, r.perturbed_value) for r in tipping], [("DL vs CE", 1.0)])
        self.assertEqual(tipping[0].ranking, ("B", "A"))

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


if __name__ == "__main__":
    unittest.main()
