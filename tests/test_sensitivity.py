"""Tests for deterministic OAT sensitivity analysis."""

from __future__ import annotations

import unittest

from app import ahp, scoring, sensitivity
from app.models import ConfigurationResult, DimensionScores, default_configurations


class SensitivityTests(unittest.TestCase):
    def setUp(self) -> None:
        self.ahp = ahp.consistency(ahp.default_matrix())
        self.configs = [scoring.evaluate_configuration(cfg, self.ahp) for cfg in default_configurations()[:2]]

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

    def _result(self, name: str, scores: tuple) -> ConfigurationResult:
        return ConfigurationResult(
            name, DimensionScores(*scores), (0.0, 0.0, 0.0), scoring.composite_score(self.ahp.weights, scores)
        )

    def test_scoring_sensitivity_respects_bounds(self) -> None:
        rows = sensitivity.scoring_sensitivity([self._result("A", (1, 4, 2))], self.ahp.weights)
        perturbed = {(row.dimension, row.perturbed_score) for row in rows}
        self.assertIn(("CE", 2), perturbed)
        self.assertNotIn(("CE", 0), perturbed)
        self.assertIn(("MR", 3), perturbed)
        self.assertNotIn(("MR", 5), perturbed)
        self.assertTrue(all(1 <= row.perturbed_score <= 4 for row in rows))
        self.assertTrue(all(1.0 <= row.perturbed_composite <= 4.0 for row in rows))

    def test_scoring_sensitivity_boundary_has_single_perturbation(self) -> None:
        rows = sensitivity.scoring_sensitivity([self._result("A", (1, 4, 2))], self.ahp.weights)
        self.assertEqual([r.perturbed_score for r in rows if r.dimension == "CE"], [2])
        self.assertEqual([r.perturbed_score for r in rows if r.dimension == "MR"], [3])
        self.assertEqual(sorted(r.perturbed_score for r in rows if r.dimension == "DL"), [1, 3])

    def test_scoring_sensitivity_changes_one_dimension(self) -> None:
        rows = sensitivity.scoring_sensitivity([self._result("A", (2, 3, 4))], self.ahp.weights)
        for row in rows:
            self.assertIn(row.dimension, {"CE", "MR", "DL"})
            self.assertEqual(abs(row.perturbed_score - row.original_score), 1)
            self.assertAlmostEqual(
                row.delta,
                row.perturbed_composite - row.baseline_composite,
                places=9,
            )
        self.assertTrue(all(row.margin is None and not row.ranking_changed for row in rows))

    def test_scoring_sensitivity_ranking_fields_and_tipping_point(self) -> None:
        configs = [self._result("C", (4, 1, 2)), self._result("D", (2, 4, 3))]
        rows = sensitivity.scoring_sensitivity(configs, self.ahp.weights)
        self.assertTrue(all(r.baseline_ranking == ("D", "C") for r in rows))
        tipping = [r for r in rows if r.ranking_changed]
        self.assertEqual(
            sorted((r.configuration_name, r.dimension, r.perturbed_score) for r in tipping),
            [("C", "DL", 3), ("D", "DL", 2)],
        )
        c_row = next(r for r in tipping if r.configuration_name == "C")
        self.assertEqual(c_row.new_ranking, ("C", "D"))
        self.assertAlmostEqual(c_row.perturbed_composite, 3.0, places=3)
        self.assertAlmostEqual(c_row.margin, 3.0 - 2.857142857, places=6)

    def test_identical_configurations_are_tied_not_reordered(self) -> None:
        configs = [self._result("A", (2, 2, 2)), self._result("B", (2, 2, 2))]
        rows = sensitivity.scoring_sensitivity(configs, self.ahp.weights)
        self.assertTrue(all(r.baseline_ranking == ("A = B",) for r in rows))
        self.assertFalse(any(r.ranking_changed for r in rows))
        judgement = sensitivity.judgement_sensitivity(ahp.default_matrix(), configs)
        self.assertTrue(all(r.ranking == ("A = B",) and not r.ranking_changed for r in judgement))

    def test_single_score_change_reverses_default_ranking(self) -> None:
        configs = [scoring.evaluate_configuration(cfg, self.ahp) for cfg in default_configurations()]
        rows = sensitivity.scoring_sensitivity(configs, self.ahp.weights)
        tipping = {(r.configuration_name[:15], r.dimension, r.perturbed_score): r for r in rows if r.ranking_changed}
        c_row = tipping[("Configuration C", "DL", 3)]
        self.assertAlmostEqual(c_row.perturbed_composite, 3.0, places=3)
        d_row = tipping[("Configuration D", "DL", 2)]
        self.assertAlmostEqual(d_row.perturbed_composite, 2.286, places=3)

    def test_margin_is_smallest_gap_between_adjacent_ranks(self) -> None:
        configs = [scoring.evaluate_configuration(cfg, self.ahp) for cfg in default_configurations()]
        rows = sensitivity.scoring_sensitivity(configs, self.ahp.weights)
        baseline_like = next(r for r in rows if r.configuration_name.startswith("Configuration A") and r.dimension == "CE")
        self.assertAlmostEqual(baseline_like.margin, 0.429, places=3)
        judgement = sensitivity.judgement_sensitivity(ahp.default_matrix(), configs)
        self.assertTrue(all(r.margin is not None and r.margin > 0 for r in judgement))

    def test_margin_with_tie_uses_adjacent_rank_groups(self) -> None:
        composites = (("A", 4.0), ("B", 2.0), ("C", 2.0), ("D", 1.0))
        self.assertEqual(sensitivity._rank_entries(composites), ("A", "B = C", "D"))
        self.assertAlmostEqual(sensitivity._margin(composites), 1.0)
        self.assertIsNone(sensitivity._margin((("A", 2.0), ("B", 2.0))))
        self.assertIsNone(sensitivity._margin((("A", 2.0),)))

    def test_moving_from_tied_to_ordered_is_not_a_tipping_point(self) -> None:
        configs = [self._result("A", (2, 2, 2)), self._result("B", (2, 2, 2))]
        rows = sensitivity.scoring_sensitivity(configs, self.ahp.weights)
        self.assertTrue(any(r.new_ranking != ("A = B",) for r in rows))
        self.assertFalse(any(r.ranking_changed for r in rows))

class JudgementSweepTests(unittest.TestCase):
    def setUp(self) -> None:
        self.matrix = ahp.default_matrix()
        self.ahp = ahp.consistency(self.matrix)
        self.results = [scoring.evaluate_configuration(c, self.ahp) for c in default_configurations()]
        self.rows = sensitivity.judgement_sweep(self.matrix, self.results)
        self.summary = {s.comparison: s for s in sensitivity.sweep_summary(self.matrix, self.rows)}

    def test_three_judgements_by_seventeen_values(self) -> None:
        self.assertEqual(len(self.rows), 51)
        for name in ("CE vs MR", "DL vs CE", "DL vs MR"):
            values = [r.value for r in self.rows if r.comparison == name]
            self.assertEqual(len(values), 17)
            self.assertAlmostEqual(min(values), 1 / 9)
            self.assertAlmostEqual(max(values), 9.0)

    def test_first_reversals_and_cr(self) -> None:
        ce_mr = self.summary["CE vs MR"]
        self.assertIsNone(ce_mr.reversal_down)
        self.assertEqual(ce_mr.reversal_up.value, 7.0)
        self.assertAlmostEqual(ce_mr.reversal_up.cr, 0.153, places=3)
        self.assertEqual(ce_mr.holds_to, 6.0)
        dl_ce = self.summary["DL vs CE"]
        self.assertIsNone(dl_ce.reversal_up)
        self.assertEqual(dl_ce.reversal_down.value, 0.5)
        self.assertAlmostEqual(dl_ce.reversal_down.cr, 0.187, places=3)
        self.assertEqual(dl_ce.holds_from, 1.0)
        dl_mr = self.summary["DL vs MR"]
        self.assertIsNone(dl_mr.reversal_down)
        self.assertIsNone(dl_mr.reversal_up)

    def test_every_reversal_exceeds_cr_limit(self) -> None:
        reversing = [r for r in self.rows if r.ranking_changed]
        self.assertTrue(reversing)
        self.assertTrue(all(r.cr > 0.10 and not r.within_cr_limit for r in reversing))
        self.assertFalse(any(s.reversal_within_cr_limit for s in self.summary.values()))
        self.assertTrue(all(s.holds_within_cr_limit for s in self.summary.values()))
        for r in self.rows:
            if r.within_cr_limit:
                self.assertEqual(r.ranking, tuple(c.configuration_name for c in sorted(self.results, key=lambda x: -x.composite)))

    def test_baseline_value_reproduces_baseline_ranking(self) -> None:
        baseline = tuple(c.configuration_name for c in sorted(self.results, key=lambda x: -x.composite))
        for name, index in (("CE vs MR", (0, 1)), ("DL vs CE", (2, 0)), ("DL vs MR", (2, 1))):
            row = next(r for r in self.rows if r.comparison == name and abs(r.value - self.matrix[index[0]][index[1]]) < 1e-9)
            self.assertEqual(row.ranking, baseline)
            self.assertFalse(row.ranking_changed)

    def test_step_rows_are_subset_of_sweep(self) -> None:
        for step in sensitivity.judgement_sensitivity(self.matrix, self.results):
            match = next(r for r in self.rows if r.comparison == step.comparison and abs(r.value - step.perturbed_value) < 1e-9)
            self.assertEqual(match.weights, step.weights)
            self.assertEqual(match.cr, step.cr)
            self.assertEqual(match.composites, step.composites)
            self.assertEqual(match.ranking_changed, step.ranking_changed)

    def test_identical_configurations_are_tied_in_sweep(self) -> None:
        twins = [
            ConfigurationResult(name, DimensionScores(2, 2, 2), (0.0, 0.0, 0.0), scoring.composite_score(self.ahp.weights, (2, 2, 2)))
            for name in ("A", "B")
        ]
        rows = sensitivity.judgement_sweep(self.matrix, twins)
        self.assertTrue(all(r.ranking == ("A = B",) and not r.ranking_changed and r.margin is None for r in rows))


if __name__ == "__main__":
    unittest.main()
