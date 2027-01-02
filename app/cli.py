"""Command-line interface for the AHP-based HNDL risk score calculator (no Tk).

Subcommands: analyse, sensitivity, export, interactive, version. Running
``main.py`` with no arguments opens the GUI instead.
"""

from __future__ import annotations

import argparse
import json
import sys
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Sequence, Tuple

from app import ahp, export, pipeline, sensitivity, validation, version_string
from app.models import (
    CR_THRESHOLD,
    DIMENSIONS,
    DIMENSION_LEGEND,
    JUDGEMENT_LABEL_NOTE,
    JUDGEMENT_PERTURBATION_TEXT,
    LIMITATION_NOTICE,
    MARGIN_HELP,
    MR_STAGES,
    SCORE_PERTURBATION_TEXT,
    SENSITIVITY_NOTE,
    SWEEP_NOTE,
    TIPPING_POINT_TEXT,
    Configuration,
    default_configurations,
    short_labels,
    short_ranking,
)

EXIT_OK = 0
EXIT_INPUT_ERROR = 2

JUDGEMENT_KEYS: Dict[str, Tuple[int, int]] = {
    f"{DIMENSIONS[row]} vs {DIMENSIONS[column]}": (row, column)
    for row, column in sensitivity.JUDGEMENT_PAIRS
}


class CliError(ValueError):
    """Invalid or incomplete input; reported on stderr with exit code 2."""


@dataclass
class Scenario:
    """Pairwise matrix plus configurations to analyse."""

    matrix: List[List[float]] = field(default_factory=ahp.default_matrix)
    configurations: List[Configuration] = field(default_factory=lambda: list(default_configurations()))


# --- loading -------------------------------------------------------------


def _build_configuration(entry: Any) -> Configuration:
    if not isinstance(entry, dict):
        raise validation.InputError("each configuration must be an object")
    name = validation.require_text(str(entry.get("name", "")), "configuration name")
    mr = entry.get("mr")
    if isinstance(mr, bool) or not isinstance(mr, int) or mr not in {stage for stage, _ in MR_STAGES}:
        raise validation.InputError("mr must be a stage from 1 to 4")
    dl = entry.get("dl")
    indefinite = isinstance(dl, str) and dl.strip().lower() == "indefinite"
    return Configuration(
        name=name,
        ce_percent=validation.parse_ce("" if entry.get("ce") is None else str(entry["ce"])),
        mr_stage=mr,
        dl_years=validation.parse_dl("" if dl is None or indefinite else str(dl), indefinite),
        dl_indefinite=indefinite,
    )


def load_scenario(path: str) -> Scenario:
    """Read judgements and configurations from a JSON file, reporting every problem found."""
    try:
        with open(path, encoding="utf-8") as handle:
            data = json.load(handle)
    except OSError as exc:
        raise CliError(f"cannot read {path}: {exc.strerror or exc}") from exc
    except json.JSONDecodeError as exc:
        raise CliError(f"{path} is not valid JSON: {exc}") from exc
    if not isinstance(data, dict):
        raise CliError(f"{path} must contain a JSON object")

    problems: List[str] = []
    matrix = ahp.default_matrix()
    judgements = data.get("judgements", {})
    if not isinstance(judgements, dict):
        problems.append("judgements must be an object such as {\"CE vs MR\": 3}")
        judgements = {}
    for key, value in judgements.items():
        if key not in JUDGEMENT_KEYS:
            problems.append(f"unknown judgement '{key}' (expected one of: {', '.join(JUDGEMENT_KEYS)})")
            continue
        try:
            ahp.set_comparison(matrix, *JUDGEMENT_KEYS[key], ahp.parse_saaty(str(value)))
        except ahp.AhpError as exc:
            problems.append(f"{key}: {exc}")

    entries = data.get("configurations")
    configurations: List[Configuration] = []
    if not isinstance(entries, list) or not entries:
        problems.append("configurations must be a non-empty list")
    else:
        for position, entry in enumerate(entries, start=1):
            try:
                configurations.append(_build_configuration(entry))
            except validation.InputError as exc:
                label = entry.get("name") if isinstance(entry, dict) and entry.get("name") else f"#{position}"
                problems.append(f"configuration {label}: {exc}")
    if problems:
        raise CliError("; ".join(problems))
    return Scenario(matrix, configurations)


# --- rendering -----------------------------------------------------------


def render_table(headers: Sequence[str], rows: Sequence[Sequence[Any]]) -> str:
    """Left-aligned, column-aligned plain text table."""
    cells = [[str(cell) for cell in row] for row in rows]
    widths = [max(len(str(header)), *(len(row[i]) for row in cells)) if cells else len(str(header))
              for i, header in enumerate(headers)]
    lines = ["  ".join(str(header).ljust(widths[i]) for i, header in enumerate(headers)).rstrip()]
    lines.append("  ".join("-" * width for width in widths))
    lines.extend("  ".join(cell.ljust(widths[i]) for i, cell in enumerate(row)).rstrip() for row in cells)
    return "\n".join(lines)


def _number(value: Optional[float]) -> str:
    return "n/a" if value is None else f"{value:.3f}"


def _evaluate(scenario: Scenario) -> pipeline.Evaluation:
    evaluation = pipeline.evaluate(scenario.matrix, scenario.configurations)
    problems = pipeline.export_problems(evaluation, len(scenario.configurations))
    if problems:
        raise CliError("; ".join(problems))
    return evaluation


def analyse_text(scenario: Scenario) -> str:
    evaluation = _evaluate(scenario)
    result = evaluation.ahp_result
    assert result is not None
    ranks = export.competition_ranks(evaluation.results)

    matrix_table = render_table(
        ["", *DIMENSIONS],
        [[key, *(ahp.saaty_label(value) for value in row)] for key, row in zip(DIMENSIONS, scenario.matrix)],
    )
    status = "consistent" if result.is_consistent else f"inconsistent (CR > {CR_THRESHOLD:.2f}; review judgements)"
    weights = render_table(
        ["", *DIMENSIONS],
        [["Weight", *(f"{value:.4f}" for value in result.weights)]],
    )
    consistency = (
        f"lambda_max = {result.lambda_max:.6f}   CI = {result.ci:.6f}   RI = {result.ri:.2f}\n"
        f"Consistency Ratio (CR) = {result.cr:.6f} - {status}"
    )
    configurations = render_table(
        ["Configuration", "CE score", "MR score", "DL score", "Composite score R", "Rank"],
        [
            [
                item.configuration_name,
                *item.scores.as_tuple(),
                _number(item.composite),
                ranks[item.configuration_name],
            ]
            for item in evaluation.results
        ],
    )
    return "\n\n".join([
        f"AHP-Based HNDL Risk Score Calculator {version_string()}\n{DIMENSION_LEGEND}",
        f"Pairwise comparison matrix ({JUDGEMENT_LABEL_NOTE})\n{matrix_table}",
        f"AHP weights and consistency\n{weights}\n{consistency}",
        f"Configurations\n{configurations}",
        LIMITATION_NOTICE,
    ])


def sensitivity_text(scenario: Scenario) -> str:
    evaluation = _evaluate(scenario)
    result = evaluation.ahp_result
    assert result is not None
    results = evaluation.results
    names = [item.configuration_name for item in results]
    labels = short_labels(names)
    label_of = dict(zip(names, labels))

    judgement_rows = sensitivity.judgement_sensitivity(scenario.matrix, results)
    score_rows = sensitivity.scoring_sensitivity(results, result.weights)

    judgement_table = render_table(
        ["Judgement change", "wCE", "wMR", "wDL", "CR", *(f"R({label})" for label in labels),
         "Ranking", "Margin", "Ranking changed"],
        [
            [
                pipeline.judgement_label(row),
                *(f"{value:.3f}" for value in row.weights),
                f"{row.cr:.3f}",
                *(f"{value:.3f}" for _, value in row.composites),
                short_ranking(row.ranking, names),
                _number(row.margin),
                "TIPPING POINT" if row.ranking_changed else "No",
            ]
            for row in judgement_rows
        ],
    )
    score_table = render_table(
        ["Configuration", "Dimension", "Original", "Perturbed", "Baseline R", "New R", "Delta",
         "Ranking", "Margin", "Ranking changed"],
        [
            [
                label_of[row.configuration_name], row.dimension, row.original_score, row.perturbed_score,
                _number(row.baseline_composite), _number(row.perturbed_composite), f"{row.delta:+.3f}",
                short_ranking(row.new_ranking, names), _number(row.margin),
                "TIPPING POINT" if row.ranking_changed else "No",
            ]
            for row in score_rows
        ],
    )
    judgement_tipping = [pipeline.judgement_label(row) for row in judgement_rows if row.ranking_changed]
    score_tipping = [
        f"{label_of[row.configuration_name]}, {row.dimension} {row.original_score} -> {row.perturbed_score}"
        for row in score_rows if row.ranking_changed
    ]
    sweep_table = render_table(
        ["Judgement", "Baseline", "Ranking holds for", "First reversal down (CR)",
         "First reversal up (CR)", "Reversal within CR <= 0.10?"],
        pipeline.sweep_summary_table(scenario.matrix, results),
    )
    baseline_ranking = short_ranking(score_rows[0].baseline_ranking, names) if score_rows else ""
    return "\n\n".join([
        f"Sensitivity analysis - baseline ranking: {baseline_ranking}\n{DIMENSION_LEGEND}\n"
        f"{SENSITIVITY_NOTE}\n{TIPPING_POINT_TEXT}\n{MARGIN_HELP}",
        f"Judgement sensitivity\n{JUDGEMENT_PERTURBATION_TEXT}\n{judgement_table}",
        f"Scoring sensitivity\n{SCORE_PERTURBATION_TEXT}\n{score_table}",
        "Tipping points - Judgement: " + ("; ".join(judgement_tipping) or "none")
        + ". Scoring: " + ("; ".join(score_tipping) or "none") + ".",
        f"Judgement sweep (full Saaty scale)\n{sweep_table}\n{SWEEP_NOTE}",
    ])


def export_text(scenario: Scenario, fmt: str) -> str:
    evaluation = _evaluate(scenario)
    data = pipeline.report_data(scenario.matrix, evaluation, scenario.configurations, datetime.now())
    return export.build_text_report(data) if fmt == "txt" else export.build_csv(data)


# --- interactive ---------------------------------------------------------


def _ask(read: Callable[[str], str], prompt: str, parse: Callable[[str], Any], out: Callable[[str], None]) -> Any:
    while True:
        try:
            return parse(read(prompt))
        except (validation.InputError, ahp.AhpError, CliError) as exc:
            out(f"  Invalid: {exc}")


def _ask_configuration(read: Callable[[str], str], out: Callable[[str], None]) -> Configuration:
    name = _ask(read, "Name: ", lambda text: validation.require_text(text, "configuration name"), out)
    ce = _ask(read, "CE - share of data protected by vulnerable cryptography (%): ", validation.parse_ce, out)
    out("MR - migration planning stage:")
    for stage, description in MR_STAGES:
        out(f"  {stage}. {description}")

    def parse_stage(text: str) -> int:
        if text.strip() not in {str(stage) for stage, _ in MR_STAGES}:
            raise validation.InputError("enter a stage from 1 to 4")
        return int(text)

    stage = _ask(read, "MR stage (1-4): ", parse_stage, out)
    years, indefinite = _ask(read, "DL - confidentiality lifetime in years, or 'indefinite': ", _parse_dl_input, out)
    return Configuration(name=name, ce_percent=ce, mr_stage=stage, dl_years=years, dl_indefinite=indefinite)


def _parse_dl_input(text: str) -> Tuple[Optional[float], bool]:
    indefinite = text.strip().lower() == "indefinite"
    return validation.parse_dl("" if indefinite else text, indefinite), indefinite


def interactive(
    scenario: Optional[Scenario] = None,
    read: Callable[[str], str] = input,
    out: Callable[[str], None] = print,
) -> int:
    """Menu-driven prompt loop; ``read`` and ``out`` can be replaced for testing."""
    scenario = scenario or Scenario()
    out(f"AHP-Based HNDL Risk Score Calculator {version_string()} - interactive mode")
    out(DIMENSION_LEGEND)
    menu = (
        "\n[a] analyse  [s] sensitivity  [e] export  [l] list configurations\n"
        "[j] change a judgement  [c] add configuration  [r] remove configuration  [q] quit\n> "
    )
    while True:
        try:
            choice = read(menu).strip().lower()
        except EOFError:
            return EXIT_OK
        try:
            if choice in ("q", "quit"):
                return EXIT_OK
            if choice == "a":
                out(analyse_text(scenario))
            elif choice == "s":
                out(sensitivity_text(scenario))
            elif choice == "e":
                fmt = _ask(read, "Format (csv/txt): ", _parse_format, out)
                path = read("Output file: ").strip()
                if not path:
                    raise CliError("an output file name is required")
                _write(path, export_text(scenario, fmt))
                out(f"Results exported to {path}")
            elif choice == "l":
                for index, configuration in enumerate(scenario.configurations, start=1):
                    out(f"  {index}. {configuration.name}")
            elif choice == "j":
                out(JUDGEMENT_LABEL_NOTE)
                key = _ask(read, f"Judgement ({', '.join(JUDGEMENT_KEYS)}): ", _parse_judgement_key, out)
                value = _ask(read, "Saaty value (1/9 ... 9, e.g. 3 or 1/3): ", lambda text: ahp.parse_saaty(text), out)
                ahp.set_comparison(scenario.matrix, *JUDGEMENT_KEYS[key], value)
                out(f"{key} set to {ahp.saaty_label(value)}")
            elif choice == "c":
                scenario.configurations.append(_ask_configuration(read, out))
            elif choice == "r":
                index = _ask(read, "Number to remove: ", lambda text: _parse_index(text, len(scenario.configurations)), out)
                removed = scenario.configurations.pop(index)
                out(f"Removed {removed.name}")
            else:
                out("Unknown choice.")
        except CliError as exc:
            out(f"Error: {exc}")
        except EOFError:
            return EXIT_OK


def _parse_format(text: str) -> str:
    value = text.strip().lower()
    if value not in ("csv", "txt"):
        raise CliError("format must be csv or txt")
    return value


def _parse_judgement_key(text: str) -> str:
    key = " ".join(text.split()).upper().replace(" VS ", " vs ")
    if key not in JUDGEMENT_KEYS:
        raise CliError(f"choose one of: {', '.join(JUDGEMENT_KEYS)}")
    return key


def _parse_index(text: str, count: int) -> int:
    try:
        number = int(text)
    except ValueError:
        raise CliError("enter a number from the list") from None
    if not 1 <= number <= count:
        raise CliError(f"enter a number between 1 and {count}")
    return number - 1


# --- entry point ---------------------------------------------------------


def _write(path: str, text: str) -> None:
    try:
        with open(path, "w", encoding="utf-8", newline="") as handle:
            handle.write(text)
    except OSError as exc:
        raise CliError(f"cannot write {path}: {exc.strerror or exc}") from exc


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="main.py",
        description="AHP-Based HNDL Risk Score Calculator. With no subcommand the GUI opens.",
    )
    sub = parser.add_subparsers(dest="command")

    def with_config(command: argparse.ArgumentParser) -> argparse.ArgumentParser:
        command.add_argument(
            "--config-file", metavar="FILE",
            help="JSON file with judgements and configurations (default: built-in defaults; see configs/example.json)",
        )
        return command

    with_config(sub.add_parser("analyse", help="AHP weights, consistency and configuration ranking"))
    with_config(sub.add_parser("sensitivity", help="judgement and score sensitivity, tipping points, judgement sweep"))
    export_parser = with_config(sub.add_parser("export", help="write the full CSV or text report"))
    export_parser.add_argument("-o", "--output", metavar="FILE", help="output file (default: standard output)")
    export_parser.add_argument("--format", choices=("csv", "txt"), help="report format (default: from file extension, else csv)")
    sub.add_parser("interactive", help="prompt-driven session in the terminal")
    sub.add_parser("version", help="print the application version and git hash")
    return parser


def main(argv: Optional[Sequence[str]] = None, stdout=None, stderr=None) -> int:
    stdout = stdout or sys.stdout
    stderr = stderr or sys.stderr
    parser = build_parser()
    args = parser.parse_args(argv)
    if args.command is None:
        parser.print_help(stdout)
        return EXIT_OK

    def say(text: str = "") -> None:
        print(text, file=stdout)

    try:
        if args.command == "version":
            say(version_string())
        elif args.command == "interactive":
            return interactive(out=say)
        else:
            scenario = load_scenario(args.config_file) if args.config_file else Scenario()
            if args.command == "analyse":
                say(analyse_text(scenario))
            elif args.command == "sensitivity":
                say(sensitivity_text(scenario))
            elif args.command == "export":
                fmt = args.format or ("txt" if (args.output or "").lower().endswith(".txt") else "csv")
                text = export_text(scenario, fmt)
                if args.output:
                    _write(args.output, text)
                    say(f"Results exported to {args.output}")
                else:
                    stdout.write(text)
    except CliError as exc:
        print(f"Error: {exc}", file=stderr)
        return EXIT_INPUT_ERROR
    return EXIT_OK
