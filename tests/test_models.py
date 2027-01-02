"""Tests for configuration label helpers."""

from __future__ import annotations

import unittest

from app.models import short_label, short_labels, short_ranking


class ShortLabelTests(unittest.TestCase):
    def test_letter_before_colon(self) -> None:
        self.assertEqual(short_label("Configuration C: High exposure"), "C")

    def test_no_prefix_uses_first_twelve_characters(self) -> None:
        self.assertEqual(short_label("Legacy deployment of cloud"), "Legacy deplo")

    def test_duplicates_are_made_unique(self) -> None:
        self.assertEqual(short_labels(["X: a", "X: b"]), ["X", "X#2"])

    def test_short_ranking_with_tie(self) -> None:
        names = ["Configuration A: a", "Configuration B: b", "Configuration C: c"]
        ranking = (names[0], f"{names[2]} = {names[1]}")
        self.assertEqual(short_ranking(ranking, names), "A > C = B")


if __name__ == "__main__":
    unittest.main()
