import io
import json
import os
import tempfile
import unittest

from app import cli, pipeline
from app.models import default_configurations

EXAMPLE = os.path.join(os.path.dirname(__file__), "..", "configs", "example.json")


def run(*argv):
    out, err = io.StringIO(), io.StringIO()
    code = cli.main(list(argv), stdout=out, stderr=err)
    return code, out.getvalue(), err.getvalue()


class ConfigFileMixin:
    def write_config(self, data):
        handle = tempfile.NamedTemporaryFile("w", suffix=".json", delete=False, encoding="utf-8")
        self.addCleanup(os.unlink, handle.name)
        json.dump(data, handle)
        handle.close()
        return handle.name


class CommandTests(ConfigFileMixin, unittest.TestCase):
    def test_analyse_defaults_match_example_file(self):
        code, default_out, _ = run("analyse")
        self.assertEqual(code, 0)
        self.assertIn("0.2857  0.1429  0.5714", default_out)
        self.assertIn("Consistency Ratio (CR) = 0.000000", default_out)
        self.assertEqual(run("analyse", "--config-file", EXAMPLE)[1], default_out)
        composites = {line.split()[-2] for line in default_out.splitlines() if line.startswith("Configuration ")}
        self.assertTrue({"4.000", "2.857", "2.429", "1.571"} <= composites)

    def test_judgement_override_changes_weights_and_cr(self):
        path = self.write_config({
            "judgements": {"CE vs MR": "3"},
            "configurations": [{"name": "X", "ce": 50, "mr": 2, "dl": 10}],
        })
        code, out, _ = run("analyse", "--config-file", path)
        self.assertEqual(code, 0)
        self.assertIn("0.3196  0.1220  0.5584", out)
        self.assertIn("Consistency Ratio (CR) = 0.015771", out)

    def test_sensitivity_lists_tipping_points_and_sweep(self):
        code, out, _ = run("sensitivity")
        self.assertEqual(code, 0)
        self.assertIn("Tipping points - Judgement: none. Scoring: C, DL 2 -> 3; D, DL 3 -> 2.", out)
        self.assertIn("7 (CR 0.153)", out)
        self.assertIn("1/2 (CR 0.187)", out)

    def test_export_csv_to_file_and_stdout(self):
        directory = tempfile.mkdtemp()
        target = os.path.join(directory, "out.txt")
        self.addCleanup(lambda: (os.path.exists(target) and os.unlink(target), os.rmdir(directory)))
        code, out, _ = run("export", "-o", target)
        self.assertEqual(code, 0)
        self.assertIn("Results exported", out)
        with open(target, encoding="utf-8") as handle:
            text = handle.read()
        self.assertIn("AHP weights and consistency\n---", text)

        code, out, _ = run("export")
        self.assertEqual(code, 0)
        self.assertIn("Composite score R", out)
        self.assertIn("0.2857,0.1429,0.5714", out)

    def test_version_and_help(self):
        code, out, _ = run("version")
        self.assertEqual((code, out.strip().split()[0]), (0, "0.1.0"))
        code, out, _ = run()
        self.assertEqual(code, 0)
        self.assertIn("interactive", out)


class InvalidInputTests(ConfigFileMixin, unittest.TestCase):
    def assert_rejected(self, data, *fragments):
        code, out, err = run("analyse", "--config-file", self.write_config(data))
        self.assertEqual(code, cli.EXIT_INPUT_ERROR)
        self.assertEqual(out, "")
        for fragment in fragments:
            self.assertIn(fragment, err)

    def test_non_finite_and_out_of_range_values_are_named(self):
        self.assert_rejected(
            {"configurations": [
                {"name": "Bad CE", "ce": "nan", "mr": 1, "dl": 5},
                {"name": "Big CE", "ce": 120, "mr": 1, "dl": 5},
                {"name": "Bad MR", "ce": 10, "mr": 7, "dl": 5},
            ]},
            "Bad CE", "finite", "Big CE", "Bad MR", "mr must be a stage",
        )

    def test_missing_dl_and_unknown_judgement(self):
        self.assert_rejected(
            {"judgements": {"CE vs XX": 3, "CE vs MR": 10},
             "configurations": [{"name": "No DL", "ce": 10, "mr": 1}]},
            "unknown judgement 'CE vs XX'", "CE vs MR", "No DL",
        )

    def test_missing_file_and_bad_json(self):
        code, _, err = run("analyse", "--config-file", "does-not-exist.json")
        self.assertEqual(code, cli.EXIT_INPUT_ERROR)
        self.assertIn("cannot read", err)
        path = self.write_config({})
        with open(path, "w", encoding="utf-8") as handle:
            handle.write("{oops")
        code, _, err = run("analyse", "--config-file", path)
        self.assertEqual(code, cli.EXIT_INPUT_ERROR)
        self.assertIn("not valid JSON", err)


class InteractiveTests(unittest.TestCase):
    def session(self, *answers):
        remaining = iter(answers)
        output = []
        code = cli.interactive(read=lambda prompt: next(remaining), out=output.append)
        return code, "\n".join(output)

    def test_add_configuration_with_retries_then_analyse(self):
        code, out = self.session(
            "c", "Extra", "abc", "40", "9", "2", "nan", "12",  # invalid CE/MR/DL re-asked
            "a", "q",
        )
        self.assertEqual(code, 0)
        self.assertEqual(out.count("Invalid:"), 3)
        self.assertIn("Extra", out)

    def test_change_judgement_and_remove(self):
        code, out = self.session("j", "ce vs mr", "9", "r", "0", "1", "l", "q")
        self.assertIn("CE vs MR set to 9", out)
        self.assertIn("Removed Configuration A", out)
        self.assertNotIn("1. Configuration A", out)

    def test_export_refused_when_no_configurations(self):
        scenario = cli.Scenario(configurations=[])
        remaining = iter(["e", "csv", "ignored.csv", "q"])
        output = []
        cli.interactive(scenario, read=lambda prompt: next(remaining), out=output.append)
        self.assertTrue(any("No configurations have been entered" in line for line in output))
        self.assertFalse(os.path.exists("ignored.csv"))


class PipelineTests(unittest.TestCase):
    def test_evaluation_matches_defaults(self):
        evaluation = pipeline.evaluate(cli.Scenario().matrix, default_configurations())
        self.assertEqual(evaluation.errors, ())
        self.assertEqual([round(item.composite, 3) for item in evaluation.results], [4.0, 1.571, 2.429, 2.857])
        self.assertEqual(pipeline.export_problems(evaluation, 4), [])

    def test_no_configurations_is_a_problem(self):
        evaluation = pipeline.evaluate(cli.Scenario().matrix, [])
        self.assertEqual(pipeline.export_problems(evaluation, 0), ["No configurations have been entered"])


if __name__ == "__main__":
    unittest.main()
