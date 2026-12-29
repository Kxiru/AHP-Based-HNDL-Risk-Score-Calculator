"""Deterministic one-at-a-time (OAT) sensitivity analysis.

Judgement sensitivity (the method described in the research report) moves each
pairwise judgement one Saaty step in each direction, with its reciprocal
following, and re-derives the weights, CR, composite scores and ranking.
Scoring sensitivity changes one dimension score by +/-1 while keeping the
other scores and the AHP weights constant. Weight sensitivity changes one
baseline weight by a relative percentage and renormalises the vector so all
weights remain positive and sum to one; the perturbed vector is used only for
sensitivity testing, not as a newly derived consistent AHP judgement.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import List, Optional, Sequence, Tuple

from app import ahp
from app.models import (
    DEFAULT_WEIGHT_PERTURBATION,
    CR_THRESHOLD,
    DIMENSIONS,
    SAATY_SCALE,
    SCORE_MAX,
    SCORE_MIN,
    ConfigurationResult,
)
from app.scoring import composite_score, dimension_contributions

# (row, column) of the judgement a_ij, oriented as in the report's Table 11.
JUDGEMENT_PAIRS: Tuple[Tuple[int, int], ...] = ((0, 1), (2, 0), (2, 1))


@dataclass(frozen=True)
class ScoringSensitivityRow:
    """Result of a single +/-1 dimension-score perturbation."""

    configuration_name: str
    dimension: str
    original_score: int
    perturbed_score: int
    baseline_composite: float
    perturbed_composite: float

    @property
    def delta(self) -> float:
        return self.perturbed_composite - self.baseline_composite


@dataclass(frozen=True)
class WeightSensitivityRow:
    """Result of a single weight perturbation after renormalisation."""

    configuration_name: str
    dimension: str
    direction: str
    baseline_weights: Tuple[float, float, float]
    perturbed_weights: Tuple[float, float, float]
    baseline_composite: float
    perturbed_composite: float

    @property
    def delta(self) -> float:
        return self.perturbed_composite - self.baseline_composite

    @property
    def relative_change_percent(self) -> float:
        if self.baseline_composite == 0:
            return 0.0
        return (self.delta / self.baseline_composite) * 100.0


@dataclass(frozen=True)
class JudgementSensitivityRow:
    """Outcome of moving one pairwise judgement by one Saaty step."""

    comparison: str
    original_value: float
    perturbed_value: float
    weights: Tuple[float, float, float]
    cr: float
    composites: Tuple[Tuple[str, float], ...]
    ranking: Tuple[str, ...]
    margin: Optional[float]
    ranking_changed: bool

    @property
    def is_consistent(self) -> bool:
        return self.cr <= CR_THRESHOLD


def _validate_scores(scores: Sequence[int]) -> Tuple[int, int, int]:
    values = tuple(scores)
    if len(values) != 3:
        raise ValueError("Exactly three dimension scores are required.")
    for score in values:
        if not SCORE_MIN <= score <= SCORE_MAX:
            raise ValueError(f"Scores must remain within {SCORE_MIN}-{SCORE_MAX}.")
    return values  # type: ignore[return-value]


def _validate_weights(weights: Sequence[float]) -> Tuple[float, float, float]:
    values = tuple(float(weight) for weight in weights)
    if len(values) != 3:
        raise ValueError("Exactly three baseline weights are required.")
    if any(weight <= 0 for weight in values):
        raise ValueError("Baseline weights must be positive.")
    if abs(sum(values) - 1.0) > 1e-6:
        raise ValueError("Baseline weights must sum to 1.")
    return values  # type: ignore[return-value]


def scoring_sensitivity(
    configuration_name: str, scores: Sequence[int], weights: Sequence[float]
) -> List[ScoringSensitivityRow]:
    """Perturb each dimension score by +/-1 where the 1-4 bounds permit."""
    baseline_scores = _validate_scores(scores)
    baseline_weights = _validate_weights(weights)
    baseline = composite_score(baseline_weights, baseline_scores)
    rows: List[ScoringSensitivityRow] = []
    for index, dimension in enumerate(DIMENSIONS):
        original = baseline_scores[index]
        for perturbed in (original - 1, original + 1):
            if not SCORE_MIN <= perturbed <= SCORE_MAX:
                continue
            changed = list(baseline_scores)
            changed[index] = perturbed
            rows.append(
                ScoringSensitivityRow(
                    configuration_name=configuration_name,
                    dimension=dimension,
                    original_score=original,
                    perturbed_score=perturbed,
                    baseline_composite=baseline,
                    perturbed_composite=composite_score(baseline_weights, changed),
                )
            )
    return rows


def perturb_weight(
    weights: Sequence[float], index: int, relative_change: float
) -> Tuple[float, float, float]:
    """Apply a relative change to one weight and renormalise the vector."""
    baseline = _validate_weights(weights)
    if not 0 <= index < len(baseline):
        raise ValueError("Weight index is out of range.")
    if relative_change <= -1.0:
        raise ValueError("A relative decrease must be greater than -100%.")
    perturbed = list(baseline)
    perturbed[index] = baseline[index] * (1.0 + relative_change)
    if perturbed[index] <= 0:
        raise ValueError("Perturbed weights must remain positive.")
    total = sum(perturbed)
    normalised = tuple(value / total for value in perturbed)
    if abs(sum(normalised) - 1.0) > 1e-9 or any(value <= 0 for value in normalised):
        raise ValueError("Renormalised weights must be positive and sum to 1.")
    return normalised  # type: ignore[return-value]


def weight_sensitivity(
    configuration_name: str,
    scores: Sequence[int],
    weights: Sequence[float],
    perturbation: float = DEFAULT_WEIGHT_PERTURBATION,
) -> List[WeightSensitivityRow]:
    """Perturb each baseline weight up/down by a relative percentage."""
    baseline_scores = _validate_scores(scores)
    baseline_weights = _validate_weights(weights)
    if perturbation <= 0 or perturbation >= 1:
        raise ValueError("Perturbation must be a relative proportion between 0 and 1 (e.g. 0.10 for 10%).")
    baseline = composite_score(baseline_weights, baseline_scores)
    rows: List[WeightSensitivityRow] = []
    for index, dimension in enumerate(DIMENSIONS):
        for direction, relative_change in (("increase", perturbation), ("decrease", -perturbation)):
            changed = perturb_weight(baseline_weights, index, relative_change)
            rows.append(
                WeightSensitivityRow(
                    configuration_name=configuration_name,
                    dimension=dimension,
                    direction=direction,
                    baseline_weights=baseline_weights,
                    perturbed_weights=changed,
                    baseline_composite=baseline,
                    perturbed_composite=composite_score(changed, baseline_scores),
                )
            )
    return rows


def largest_score_effect(rows: Sequence[ScoringSensitivityRow]) -> str:
    """Summarise which score perturbation produced the largest absolute change."""
    if not rows:
        return "No scoring sensitivity rows were generated."
    row = max(rows, key=lambda item: abs(item.delta))
    return (
        f"{row.configuration_name} / {row.dimension}: score {row.original_score} -> "
        f"{row.perturbed_score} changed the composite by {row.delta:+.3f}."
    )


def largest_weight_effect(rows: Sequence[WeightSensitivityRow]) -> str:
    """Summarise which weight perturbation produced the largest absolute change."""
    if not rows:
        return "No weight sensitivity rows were generated."
    row = max(rows, key=lambda item: abs(item.delta))
    return (
        f"{row.configuration_name} / {row.dimension} ({row.direction} {DEFAULT_WEIGHT_PERTURBATION:.0%} default): "
        f"composite changed by {row.delta:+.3f} ({row.relative_change_percent:+.2f}%)."
    )


def ranking_changed(
    baseline: Sequence[ConfigurationResult], perturbed_weights: Sequence[float]
) -> bool:
    """Check whether a perturbed weight vector changes configuration ordering."""
    if len(baseline) < 2:
        return False
    baseline_order = [item.configuration_name for item in sorted(baseline, key=lambda item: item.composite, reverse=True)]
    perturbed = []
    for item in baseline:
        perturbed.append((item.configuration_name, composite_score(perturbed_weights, item.scores)))
    perturbed_order = [name for name, _ in sorted(perturbed, key=lambda item: item[1], reverse=True)]
    return baseline_order != perturbed_order


def _ranking(composites: Sequence[Tuple[str, float]]) -> Tuple[str, ...]:
    return tuple(name for name, _ in sorted(composites, key=lambda item: item[1], reverse=True))


def judgement_sensitivity(
    matrix: Sequence[Sequence[float]], baseline: Sequence[ConfigurationResult]
) -> List[JudgementSensitivityRow]:
    """Move each judgement one Saaty step down and up and re-derive the model.

    The scale order is 1/9 ... 1/2, 1, 2 ... 9, so one step from 1 reaches 2 or
    1/2. Steps beyond the ends of the scale are skipped. A row whose ranking
    differs from the baseline ranking is a tipping point.
    """
    ahp.validate_matrix(matrix)
    scale = [float(value) for value in SAATY_SCALE]
    baseline_ranking = _ranking([(item.configuration_name, item.composite) for item in baseline])
    rows: List[JudgementSensitivityRow] = []
    for row, column in JUDGEMENT_PAIRS:
        original = float(matrix[row][column])
        position = min(range(len(scale)), key=lambda index: abs(scale[index] - original))
        for step in (-1, 1):
            target = position + step
            if not 0 <= target < len(scale):
                continue
            changed = [list(values) for values in matrix]
            ahp.set_comparison(changed, row, column, scale[target])
            result = ahp.consistency(changed)
            composites = tuple(
                (item.configuration_name, composite_score(result.weights, item.scores))
                for item in baseline
            )
            ordered = sorted((value for _, value in composites), reverse=True)
            rows.append(
                JudgementSensitivityRow(
                    comparison=f"{DIMENSIONS[row]} vs {DIMENSIONS[column]}",
                    original_value=original,
                    perturbed_value=scale[target],
                    weights=result.weights,
                    cr=result.cr,
                    composites=composites,
                    ranking=_ranking(composites),
                    margin=ordered[0] - ordered[1] if len(ordered) >= 2 else None,
                    ranking_changed=len(baseline) >= 2 and _ranking(composites) != baseline_ranking,
                )
            )
    return rows
