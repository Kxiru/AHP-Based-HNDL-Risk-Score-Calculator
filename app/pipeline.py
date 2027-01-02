"""Shared analysis pipeline used by both the GUI and the command-line interface (no Tk)."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from typing import List, Optional, Sequence, Tuple

from app import ahp, scoring, sensitivity, version_string
from app.export import ReportData
from app.models import AhpResult, Configuration, ConfigurationResult

Matrix = Sequence[Sequence[float]]


@dataclass(frozen=True)
class Evaluation:
    """AHP weights and composite results for a set of valid configurations."""

    ahp_result: Optional[AhpResult]
    results: Tuple[ConfigurationResult, ...]
    errors: Tuple[str, ...]


def evaluate(
    matrix: Matrix,
    configurations: Sequence[Configuration],
    input_errors: Sequence[str] = (),
) -> Evaluation:
    """Compute AHP weights and score every configuration.

    ``input_errors`` are problems already found while building configurations;
    they are reported after any AHP error and before scoring errors.
    """
    errors: List[str] = []
    try:
        ahp_result: Optional[AhpResult] = ahp.consistency(matrix)
    except (ahp.AhpError, ValueError) as exc:
        ahp_result = None
        errors.append(f"AHP weighting: {exc}")
    errors.extend(input_errors)

    results: List[ConfigurationResult] = []
    if ahp_result is not None:
        for configuration in configurations:
            try:
                results.append(scoring.evaluate_configuration(configuration, ahp_result))
            except ValueError as exc:
                errors.append(f"{configuration.name}: {exc}")
    return Evaluation(ahp_result, tuple(results), tuple(errors))


def export_problems(evaluation: Evaluation, input_count: int) -> List[str]:
    """Return reasons the analysis cannot be exported or reported (empty if it can)."""
    problems = list(dict.fromkeys(evaluation.errors))
    if evaluation.ahp_result is None and not any(message.startswith("AHP weighting") for message in problems):
        problems.append("AHP weighting is unavailable")
    if input_count == 0:
        problems.append("No configurations have been entered")
    elif not problems and len(evaluation.results) != input_count:
        problems.append("One or more configurations are incomplete")
    return problems


def report_data(
    matrix: Matrix,
    evaluation: Evaluation,
    configurations: Sequence[Configuration],
    timestamp: Optional[datetime] = None,
) -> ReportData:
    """Assemble everything the export needs from a complete evaluation."""
    if evaluation.ahp_result is None:
        raise ValueError("AHP weighting is unavailable")
    results = evaluation.results
    return ReportData(
        matrix=matrix,
        ahp_result=evaluation.ahp_result,
        configurations=configurations,
        results=results,
        judgement_rows=sensitivity.judgement_sensitivity(matrix, results),
        score_rows=sensitivity.scoring_sensitivity(results, evaluation.ahp_result.weights),
        sweep_rows=sensitivity.judgement_sweep(matrix, results),
        version=version_string(),
        timestamp=timestamp or datetime.now(),
    )


def sweep_summary_table(matrix: Matrix, results: Sequence[ConfigurationResult]) -> List[Tuple[str, ...]]:
    """Formatted rows of the three-judgement sweep summary."""
    label = ahp.saaty_label

    def reversal(row: Optional[sensitivity.SweepRow]) -> str:
        return "None" if row is None else f"{label(row.value)} (CR {row.cr:.3f})"

    rows = sensitivity.judgement_sweep(matrix, results)
    return [
        (
            summary.comparison,
            label(summary.baseline_value),
            f"{label(summary.holds_from)} to {label(summary.holds_to)}",
            reversal(summary.reversal_down),
            reversal(summary.reversal_up),
            "Yes" if summary.reversal_within_cr_limit else "No",
        )
        for summary in sensitivity.sweep_summary(matrix, rows)
    ]


def judgement_label(row: sensitivity.JudgementSensitivityRow) -> str:
    """Abbreviation-first label such as "CE vs MR: 2 -> 1"."""
    return f"{row.comparison}: {ahp.saaty_label(row.original_value)} -> {ahp.saaty_label(row.perturbed_value)}"
