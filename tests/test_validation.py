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


if __name__ == "__main__":
    unittest.main()
