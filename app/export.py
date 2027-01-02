"""Plain-data export of results as CSV and a text report (no Tk imports)."""

from __future__ import annotations

import csv
import io
from dataclasses import dataclass
from datetime import datetime
from typing import Dict, List, Optional, Sequence, Tuple

from app import ahp
from app.models import (
    COMPOSITE_PRECISION,
    DIMENSIONS,
    JUDGEMENT_LABEL_NOTE,
    LIMITATION_NOTICE,
    MARGIN_HELP,
    SENSITIVITY_NOTE,
    TIPPING_POINT_TEXT,
    TIE_TOLERANCE,
    AhpResult,
    Configuration,
    ConfigurationResult,
    short_labels,
)
from app.sensitivity import JudgementSensitivityRow, ScoringSensitivityRow, SweepRow

Matrix = Sequence[Sequence[float]]
Table = Tuple[str, List[List[str]]]


@dataclass(frozen=True)
class ReportData:
    matrix: Matrix
    ahp_result: AhpResult
    configurations: Sequence[Configuration]
    results: Sequence[ConfigurationResult]
    judgement_rows: Sequence[JudgementSensitivityRow]
    score_rows: Sequence[ScoringSensitivityRow]
    sweep_rows: Sequence[SweepRow]
    version: str
    timestamp: datetime


def competition_ranks(results: Sequence[ConfigurationResult]) -> Dict[str, int]:
    """Rank by descending composite; composites within TIE_TOLERANCE share a rank."""
    ordered = sorted(results, key=lambda item: -item.composite)
    ranks: Dict[str, int] = {}
    for position, item in enumerate(ordered):
        if position and ordered[position - 1].composite - item.composite <= TIE_TOLERANCE:
            ranks[item.configuration_name] = ranks[ordered[position - 1].configuration_name]
        else:
            ranks[item.configuration_name] = position + 1
    return ranks


def _raw_inputs(configuration: Optional[Configuration]) -> List[str]:
    if configuration is None:
        return ["", "", ""]
    dl = "Indefinite" if configuration.dl_indefinite else f"{configuration.dl_years:g}"
    return [f"{configuration.ce_percent:g}", str(configuration.mr_stage), dl]


def _number(value: Optional[float], places: int = COMPOSITE_PRECISION) -> str:
    return "n/a" if value is None else f"{value:.{places}f}"


def _sections(data: ReportData) -> List[Table]:
    """Build the report as titled tables of string cells."""
    matrix, ahp_result, configurations = data.matrix, data.ahp_result, data.configurations
    results, judgement_rows, score_rows = data.results, data.judgement_rows, data.score_rows
    labels = short_labels([item.configuration_name for item in results])
    by_name = {configuration.name: configuration for configuration in configurations}
    ranks = competition_ranks(results)
    meta = [
        ["Timestamp", data.timestamp.isoformat(timespec="seconds")],
        ["App version", data.version],
        ["Note", LIMITATION_NOTICE],
        ["Judgement labels", JUDGEMENT_LABEL_NOTE],
        ["Tipping point", TIPPING_POINT_TEXT],
        ["Margin", MARGIN_HELP],
        ["Analysis scope", SENSITIVITY_NOTE],
    ]
    matrix_table = [["", *DIMENSIONS]]
    for dimension, values in zip(DIMENSIONS, matrix):
        matrix_table.append([dimension, *(ahp.saaty_label(value) for value in values)])
    ahp_table = [
        ["Weights (" + ", ".join(DIMENSIONS) + ")", *(f"{value:.4f}" for value in ahp_result.weights)],
        ["lambda_max", f"{ahp_result.lambda_max:.6f}"],
        ["CI", f"{ahp_result.ci:.6f}"],
        ["RI", f"{ahp_result.ri:.2f}"],
        ["CR", f"{ahp_result.cr:.6f}"],
    ]
    config_table = [
        [
            "Configuration", "CE raw (%)", "MR raw (stage)", "DL raw (years)",
            "CE score", "MR score", "DL score",
            "CE contribution", "MR contribution", "DL contribution", "Composite score R", "Rank",
        ]
    ]
    for item in results:
        config_table.append([
            item.configuration_name,
            *_raw_inputs(by_name.get(item.configuration_name)),
            *(str(score) for score in item.scores.as_tuple()),
            *(f"{value:.4f}" for value in item.contributions),
            _number(item.composite),
            str(ranks[item.configuration_name]),
        ])
    judgement_table = [
        ["Judgement change", "Weights (CE, MR, DL)", "CR", "R per configuration", "Ranking", "Margin", "Ranking changed"],
    ]
    for row in judgement_rows:
        judgement_table.append([
            f"{row.comparison}: {ahp.saaty_label(row.original_value)} -> {ahp.saaty_label(row.perturbed_value)}",
            ", ".join(f"{value:.3f}" for value in row.weights),
            f"{row.cr:.3f}",
            ", ".join(f"{name}={value:.3f}" for name, value in row.composites),
            " > ".join(row.ranking),
            _number(row.margin),
            "TIPPING POINT" if row.ranking_changed else "No",
        ])
    score_table = [
        ["Configuration", "Dimension", "Original score", "Perturbed score", "Baseline R", "New R", "Delta",
         "Baseline ranking", "New ranking", "Margin", "Ranking changed"],
    ]
    for row in score_rows:
        score_table.append([
            row.configuration_name, row.dimension, str(row.original_score), str(row.perturbed_score),
            _number(row.baseline_composite), _number(row.perturbed_composite), f"{row.delta:+.3f}",
            " > ".join(row.baseline_ranking), " > ".join(row.new_ranking),
            _number(row.margin), "TIPPING POINT" if row.ranking_changed else "No",
        ])
    sweep_table = [
        ["Judgement", "Value", "wCE", "wMR", "wDL", "CR", *(f"R({label})" for label in labels),
         "Ranking", "Margin", "CR <= 0.10", "Ranking changed"]
    ]
    for row in data.sweep_rows:
        sweep_table.append([
            row.comparison, ahp.saaty_label(row.value), *(f"{value:.3f}" for value in row.weights), f"{row.cr:.3f}",
            *(f"{value:.3f}" for _, value in row.composites),
            " > ".join(row.ranking), _number(row.margin),
            "Yes" if row.within_cr_limit else "No", "TIPPING POINT" if row.ranking_changed else "No",
        ])
    return [
        ("Report", meta),
        ("Pairwise comparison matrix", matrix_table),
        ("AHP weights and consistency", ahp_table),
        ("Configurations", config_table),
        ("Judgement sensitivity", judgement_table),
        ("Scoring sensitivity", score_table),
        ("Judgement sweep (full Saaty scale; each judgement varied alone, others at baseline)", sweep_table),
    ]


def build_csv(data: ReportData) -> str:
    """Return the report as CSV text: titled tables separated by blank rows."""
    buffer = io.StringIO()
    writer = csv.writer(buffer, lineterminator="\n")
    for index, (title, rows) in enumerate(_sections(data)):
        if index:
            writer.writerow([])
        writer.writerow([title])
        writer.writerows(rows)
    return buffer.getvalue()


def build_text_report(data: ReportData) -> str:
    """Return the report as aligned plain text."""
    blocks: List[str] = []
    for title, rows in _sections(data):
        widths = [max(len(row[i]) for row in rows if i < len(row)) for i in range(max(len(r) for r in rows))]
        lines = [title, "-" * len(title)]
        for row in rows:
            lines.append("  ".join(cell.ljust(widths[i]) for i, cell in enumerate(row)).rstrip())
        blocks.append("\n".join(lines))
    return "\n\n".join(blocks) + "\n"
