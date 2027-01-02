"""Tests for user-facing input parsing and validation."""

from __future__ import annotations

import unittest

from app import validation


class NonFiniteInputTests(unittest.TestCase):
    def test_nan_and_inf_rejected(self) -> None:
        for text in ("nan", "NaN", "inf", "-inf", "Infinity", "1e999"):
            with self.subTest(text=text):
                with self.assertRaisesRegex(validation.InputError, "finite number"):
                    validation.parse_ce(text)
                with self.assertRaisesRegex(validation.InputError, "finite number"):
                    validation.parse_dl(text, indefinite=False)

    def test_indefinite_is_the_only_unbounded_lifetime(self) -> None:
        self.assertIsNone(validation.parse_dl("inf", indefinite=True))


MR_LABEL = validation.MR_STAGES[0][1]


class ConfigurationInputTests(unittest.TestCase):
    def test_blank_name_rejected(self) -> None:
        with self.assertRaisesRegex(validation.InputError, "configuration name"):
            validation.build_configuration("   ", "50", MR_LABEL, "10", False)

    def test_bad_ce_values_rejected(self) -> None:
        for text, pattern in (("", "must be a number"), ("abc", "must be a number"),
                              ("-1", "between 0 and 100"), ("100.5", "between 0 and 100"),
                              ("nan", "finite"), ("inf", "finite")):
            with self.subTest(text=text):
                with self.assertRaisesRegex(validation.InputError, pattern):
                    validation.parse_ce(text)

    def test_bad_dl_values_rejected(self) -> None:
        for text, pattern in (("", "must be a number"), ("abc", "must be a number"),
                              ("-1", "cannot be negative"), ("nan", "finite"), ("inf", "finite")):
            with self.subTest(text=text):
                with self.assertRaisesRegex(validation.InputError, pattern):
                    validation.parse_dl(text, indefinite=False)

    def test_indefinite_with_empty_dl_box(self) -> None:
        config = validation.build_configuration("A", "50", MR_LABEL, "", True)
        self.assertTrue(config.dl_indefinite)
        self.assertIsNone(config.dl_years)

    def test_unknown_mr_label_rejected(self) -> None:
        with self.assertRaisesRegex(validation.InputError, "Migration Readiness"):
            validation.build_configuration("A", "50", "Not a stage", "10", False)

    def test_build_configuration_happy_path(self) -> None:
        config = validation.build_configuration(" Config ", "42.5", validation.MR_STAGES[3][1], "12", False)
        self.assertEqual((config.name, config.ce_percent, config.mr_stage, config.dl_years, config.dl_indefinite),
                         ("Config", 42.5, 4, 12.0, False))
        self.assertTrue(config.is_complete)


if __name__ == "__main__":
    unittest.main()
