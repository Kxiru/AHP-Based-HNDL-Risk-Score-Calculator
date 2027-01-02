"""Tests for anchored scoring and weighted composite calculations."""

from __future__ import annotations

import unittest

from app import ahp, scoring
from app.models import Configuration, default_configurations


class ScoringTests(unittest.TestCase):
    def test_ce_boundaries(self) -> None:
        cases = {
            0.0: 1,
            10.0: 1,
            25.0: 1,
            25.01: 2,
            50.0: 2,
            50.01: 3,
            75.0: 3,
            75.01: 4,
            100.0: 4,
        }
        for percent, expected in cases.items():
            with self.subTest(percent=percent):
                self.assertEqual(scoring.score_ce_percent(percent), expected)

    def test_ce_rejects_out_of_range(self) -> None:
        for value in (-0.1, 100.1):
            with self.subTest(value=value):
                with self.assertRaises(ValueError):
                    scoring.score_ce_percent(value)

    def test_non_finite_values_rejected(self) -> None:
        for value in (float("nan"), float("inf"), float("-inf")):
            with self.subTest(value=value):
                with self.assertRaises(ValueError):
                    scoring.score_ce_percent(value)
                with self.assertRaises(ValueError):
                    scoring.score_dl_years(value)
        self.assertEqual(scoring.score_dl_years(float("inf"), indefinite=True), 4)

    def test_mr_categories(self) -> None:
        cases = {1: 1, 2: 2, 3: 3, 4: 4}
        for stage, expected in cases.items():
            with self.subTest(stage=stage):
                self.assertEqual(scoring.score_mr_stage(stage), expected)

    def test_mr_rejects_invalid_stage(self) -> None:
        for value in (0, 5, -1):
            with self.subTest(value=value):
                with self.assertRaises(ValueError):
                    scoring.score_mr_stage(value)

    def test_dl_boundaries(self) -> None:
        cases = {
            0.0: 1,
            10.0: 1,
            10.01: 2,
            20.0: 2,
            20.01: 3,
            30.0: 3,
            30.01: 4,
            99.0: 4,
        }
        for years, expected in cases.items():
            with self.subTest(years=years):
                self.assertEqual(scoring.score_dl_years(years), expected)
        self.assertEqual(scoring.score_dl_years(None, indefinite=True), 4)

    def test_dl_rejects_invalid_input(self) -> None:
        with self.assertRaises(ValueError):
            scoring.score_dl_years(-1)
        with self.assertRaises(ValueError):
            scoring.score_dl_years(None, indefinite=False)

    def test_configuration_scoring(self) -> None:
        config = Configuration(
            name="Legacy",
            ce_percent=85.0,
            mr_stage=4,
            dl_years=None,
            dl_indefinite=True,
        )
        scores = scoring.score_configuration(config)
        self.assertEqual(scores.as_tuple(), (4, 4, 4))

    def test_composite_score_calculation(self) -> None:
        weights = (0.2857, 0.1429, 0.5714)
        result = scoring.composite_score(weights, (4, 4, 4))
        self.assertAlmostEqual(result, 4.0, places=3)
        result = scoring.composite_score(weights, (1, 1, 2))
        self.assertAlmostEqual(result, 1.5714, places=3)

    def test_composite_score_bounds(self) -> None:
        weights = (0.2857142857142857, 0.14285714285714285, 0.5714285714285714)
        self.assertAlmostEqual(scoring.composite_score(weights, (1, 1, 1)), 1.0, places=9)
        self.assertAlmostEqual(scoring.composite_score(weights, (4, 4, 4)), 4.0, places=9)
        with self.assertRaises(ValueError):
            scoring.dimension_contributions(weights, (0, 1, 1))
        with self.assertRaises(ValueError):
            scoring.dimension_contributions(weights, (1, 5, 1))
        with self.assertRaises(ValueError):
            scoring.composite_score((0.5, 0.5, 0.2), (1, 2, 3))

    def test_dimension_contributions_sum_to_composite(self) -> None:
        ahp_result = ahp.consistency(ahp.default_matrix())
        config = Configuration(name="PQC", ce_percent=20.0, mr_stage=1, dl_years=15.0)
        result = scoring.evaluate_configuration(config, ahp_result)
        self.assertAlmostEqual(sum(result.contributions), result.composite, places=9)
        self.assertAlmostEqual(result.composite, 1.5714285714285714, places=9)

    def test_composite_monotone_in_each_score_and_bounded(self) -> None:
        weights = ahp.consistency(ahp.default_matrix()).weights
        base = [(a, b, c) for a in range(1, 5) for b in range(1, 5) for c in range(1, 5)]
        for scores in base:
            self.assertTrue(1.0 <= scoring.composite_score(weights, scores) <= 4.0)
            for index in range(3):
                if scores[index] < 4:
                    raised = list(scores)
                    raised[index] += 1
                    self.assertGreaterEqual(
                        scoring.composite_score(weights, raised), scoring.composite_score(weights, scores)
                    )

    def test_default_configurations_and_ranking(self) -> None:
        weights = ahp.consistency(ahp.default_matrix())
        configs = default_configurations()
        self.assertEqual(len(configs), 4)
        results = {c.name[len("Configuration "):][0]: scoring.evaluate_configuration(c, weights) for c in configs}
        self.assertEqual({k: v.scores.as_tuple() for k, v in results.items()},
                         {"A": (4, 4, 4), "B": (1, 1, 2), "C": (4, 1, 2), "D": (2, 4, 3)})
        expected = {"A": 4.000, "D": 2.857, "C": 2.429, "B": 1.571}
        for key, value in expected.items():
            self.assertAlmostEqual(results[key].composite, value, places=3)
        ranking = sorted(results, key=lambda k: results[k].composite, reverse=True)
        self.assertEqual(ranking, ["A", "D", "C", "B"])

    def test_trade_off_defaults_are_non_dominated(self) -> None:
        by_letter = {c.name[len("Configuration ")]: scoring.score_configuration(c).as_tuple() for c in default_configurations()}
        c, d = by_letter["C"], by_letter["D"]
        self.assertFalse(all(x >= y for x, y in zip(c, d)))
        self.assertFalse(all(y >= x for x, y in zip(c, d)))


if __name__ == "__main__":
    unittest.main()
