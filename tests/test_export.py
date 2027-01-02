import csv
import io
import unittest
from datetime import datetime

from app import ahp, export, scoring, sensitivity
from app.models import LIMITATION_NOTICE, default_configurations


class ExportTests(unittest.TestCase):
    def setUp(self) -> None:
        self.matrix = ahp.default_matrix()
        self.ahp = ahp.consistency(self.matrix)
        self.configs = default_configurations()
        self.results = [scoring.evaluate_configuration(c, self.ahp) for c in self.configs]
        self.data = export.ReportData(
            matrix=self.matrix,
            ahp_result=self.ahp,
            configurations=self.configs,
            results=self.results,
            judgement_rows=sensitivity.judgement_sensitivity(self.matrix, self.results),
            score_rows=sensitivity.scoring_sensitivity(self.results, self.ahp.weights),
            sweep_rows=sensitivity.judgement_sweep(self.matrix, self.results),
            version="9.9.9 (abc1234)",
            timestamp=datetime(2025, 1, 2, 3, 4, 5),
        )

    def _rows(self):
        return list(csv.reader(io.StringIO(export.build_csv(self.data))))

    def test_csv_contains_weights_composites_and_cr(self) -> None:
        rows = self._rows()
        weights = next(r for r in rows if r and r[0].startswith("Weights"))
        self.assertEqual(weights[1:], ["0.2857", "0.1429", "0.5714"])
        self.assertIn(["CR", "0.000000"], rows)
        composites = {r[0][14]: (r[-2], r[-1]) for r in rows if r and r[0].startswith("Configuration ") and r[0][14:15] in "ABCD" and len(r) == 12}
        self.assertEqual(composites, {"A": ("4.000", "1"), "D": ("2.857", "2"), "C": ("2.429", "3"), "B": ("1.571", "4")})

    def test_csv_has_version_timestamp_notice_and_sensitivity(self) -> None:
        text = export.build_csv(self.data)
        self.assertIn("9.9.9 (abc1234)", text)
        self.assertIn("2025-01-02T03:04:05", text)
        self.assertIn("semi-quantitative prioritisation index", text)
        self.assertIn("TIPPING POINT", text)
        self.assertIn("Ranking changed", text)
        self.assertIn("Margin", text)
        self.assertIn(LIMITATION_NOTICE, text)

    def test_sweep_table_has_all_51_rows(self) -> None:
        rows = self._rows()
        start = next(i for i, r in enumerate(rows) if r and r[0].startswith("Judgement sweep"))
        header, body = rows[start + 1], []
        for row in rows[start + 2:]:
            if not row:
                break
            body.append(row)
        self.assertEqual(len(body), 51)
        self.assertIn("CR <= 0.10", header)
        reversing = [r for r in body if r[-1] == "TIPPING POINT"]
        self.assertTrue(reversing)
        self.assertTrue(all(r[-2] == "No" for r in reversing))
        self.assertIn("Judgement sweep", export.build_text_report(self.data))

    def test_text_report_contains_sections(self) -> None:
        text = export.build_text_report(self.data)
        for title in ("Pairwise comparison matrix", "Configurations", "Judgement sensitivity", "Scoring sensitivity"):
            self.assertIn(title, text)
        self.assertIn("Indefinite", text)

    def test_ties_share_a_rank(self) -> None:
        import dataclasses

        twin = dataclasses.replace(self.results[2], configuration_name="Twin")
        ranks = export.competition_ranks([self.results[0], self.results[2], twin])
        self.assertEqual(ranks[self.results[2].configuration_name], 2)
        self.assertEqual(ranks["Twin"], 2)


if __name__ == "__main__":
    unittest.main()
