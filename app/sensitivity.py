"""Deterministic one-at-a-time (OAT) sensitivity analysis.

Judgement sensitivity (the method described in the research report) moves each
pairwise judgement one Saaty step in each direction, with its reciprocal
following, and re-derives the weights, CR, composite scores and ranking.
Scoring sensitivity changes one dimension score of one configuration by +/-1
while keeping all other scores and the AHP weights constant, then re-ranks every
configuration.

Tie rule: composites within ``TIE_TOLERANCE`` are treated as equal and shown as
tied ("A = B"). A ranking counts as changed (a tipping point) only when two
configurations that were strictly ordered at baseline are strictly reversed
afterwards; moving between tied and ordered states is not a tipping point.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import List, Optional, Sequence, Tuple

from app import ahp
from app.models import (
    CR_THRESHOLD,
    DIMENSIONS,
    SAATY_SCALE,
    SCORE_MAX,
    SCORE_MIN,
    TIE_TOLERANCE,
    ConfigurationResult,
)
from app.scoring import composite_score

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
    baseline_ranking: Tuple[str, ...]
    new_ranking: Tuple[str, ...]
    margin: Optional[float]
    ranking_changed: bool

    @property
    def delta(self) -> float:
        return self.perturbed_composite - self.baseline_composite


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


Composites = Sequence[Tuple[str, float]]


def _rank_groups(composites: Composites) -> List[List[int]]:
    """Group indices by rank (descending composite); ties share a group."""
    order = sorted(range(len(composites)), key=lambda index: -composites[index][1])
    groups: List[List[int]] = []
    for index in order:
        if groups and composites[groups[-1][-1]][1] - composites[index][1] <= TIE_TOLERANCE:
            groups[-1].append(index)
        else:
            groups.append([index])
    return groups


def _rank_entries(composites: Composites) -> Tuple[str, ...]:
    """Rank names by descending composite; tied names are joined as "A = B"."""
    return tuple(
        " = ".join(composites[index][0] for index in sorted(group))
        for group in _rank_groups(composites)
    )


def _ranking_reversed(baseline: Composites, changed: Composites) -> bool:
    """True if any pair strictly ordered at baseline is strictly reversed."""
    for first in range(len(baseline)):
        for second in range(first + 1, len(baseline)):
            before = baseline[first][1] - baseline[second][1]
            after = changed[first][1] - changed[second][1]
            if (before > TIE_TOLERANCE and after < -TIE_TOLERANCE) or (
                before < -TIE_TOLERANCE and after > TIE_TOLERANCE
            ):
                return True
    return False


def _margin(composites: Composites) -> Optional[float]:
    """Smallest gap between any two adjacent ranks, or None with fewer than two ranks.

    Tied configurations share a rank, so the gap between adjacent ranks is the
    lowest composite of the higher rank minus the highest of the next rank.
    """
    groups = _rank_groups(composites)
    if len(groups) < 2:
        return None
    return min(
        min(composites[i][1] for i in upper) - max(composites[i][1] for i in lower)
        for upper, lower in zip(groups, groups[1:])
    )


def scoring_sensitivity(
    baseline: Sequence[ConfigurationResult], weights: Sequence[float]
) -> List[ScoringSensitivityRow]:
    """Perturb each dimension score of each configuration by +/-1 (within 1-4)."""
    baseline_composites = tuple(
        (item.configuration_name, composite_score(weights, item.scores)) for item in baseline
    )
    baseline_ranking = _rank_entries(baseline_composites)
    rows: List[ScoringSensitivityRow] = []
    for position, item in enumerate(baseline):
        original_scores = item.scores.as_tuple()
        for index, dimension in enumerate(DIMENSIONS):
            original = original_scores[index]
            for perturbed in (original - 1, original + 1):
                if not SCORE_MIN <= perturbed <= SCORE_MAX:
                    continue
                changed_scores = list(original_scores)
                changed_scores[index] = perturbed
                composites = list(baseline_composites)
                composites[position] = (item.configuration_name, composite_score(weights, changed_scores))
                rows.append(
                    ScoringSensitivityRow(
                        configuration_name=item.configuration_name,
                        dimension=dimension,
                        original_score=original,
                        perturbed_score=perturbed,
                        baseline_composite=baseline_composites[position][1],
                        perturbed_composite=composites[position][1],
                        baseline_ranking=baseline_ranking,
                        new_ranking=_rank_entries(composites),
                        margin=_margin(composites),
                        ranking_changed=_ranking_reversed(baseline_composites, composites),
                    )
                )
    return rows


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
    baseline_composites = tuple((item.configuration_name, item.composite) for item in baseline)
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
            rows.append(
                JudgementSensitivityRow(
                    comparison=f"{DIMENSIONS[row]} vs {DIMENSIONS[column]}",
                    original_value=original,
                    perturbed_value=scale[target],
                    weights=result.weights,
                    cr=result.cr,
                    composites=composites,
                    ranking=_rank_entries(composites),
                    margin=_margin(composites),
                    ranking_changed=_ranking_reversed(baseline_composites, composites),
                )
            )
    return rows


@dataclass(frozen=True)
class SweepRow:
    """One judgement set to one Saaty value, the other two judgements at baseline."""

    comparison: str
    value: float
    weights: Tuple[float, float, float]
    cr: float
    composites: Tuple[Tuple[str, float], ...]
    ranking: Tuple[str, ...]
    margin: Optional[float]
    within_cr_limit: bool
    ranking_changed: bool


@dataclass(frozen=True)
class SweepSummary:
    """Summary of the sweep for one judgement."""

    comparison: str
    baseline_value: float
    holds_from: float  # lowest value reached before the ranking first reverses going down
    holds_to: float  # highest value reached before the ranking first reverses going up
    reversal_down: Optional[SweepRow]
    reversal_up: Optional[SweepRow]
    reversal_within_cr_limit: bool  # any reversing value has CR <= CR_THRESHOLD
    holds_within_cr_limit: bool  # ranking holds for every value with CR <= CR_THRESHOLD


def judgement_sweep(
    matrix: Sequence[Sequence[float]], baseline: Sequence[ConfigurationResult]
) -> List[SweepRow]:
    """Set each judgement to every Saaty value (1/9 ... 9), others held at baseline.

    Returns 17 rows per judgement in scale order, with the reciprocal following.
    """
    ahp.validate_matrix(matrix)
    baseline_composites = tuple((item.configuration_name, item.composite) for item in baseline)
    rows: List[SweepRow] = []
    for row, column in JUDGEMENT_PAIRS:
        for value in (float(step) for step in SAATY_SCALE):
            changed = [list(values) for values in matrix]
            ahp.set_comparison(changed, row, column, value)
            result = ahp.consistency(changed)
            composites = tuple(
                (item.configuration_name, composite_score(result.weights, item.scores))
                for item in baseline
            )
            rows.append(
                SweepRow(
                    comparison=f"{DIMENSIONS[row]} vs {DIMENSIONS[column]}",
                    value=value,
                    weights=result.weights,
                    cr=result.cr,
                    composites=composites,
                    ranking=_rank_entries(composites),
                    margin=_margin(composites),
                    within_cr_limit=result.cr <= CR_THRESHOLD,
                    ranking_changed=_ranking_reversed(baseline_composites, composites),
                )
            )
    return rows


def sweep_summary(
    matrix: Sequence[Sequence[float]], rows: Sequence[SweepRow]
) -> List[SweepSummary]:
    """Summarise a sweep: where the ranking holds around the baseline and where it first reverses."""
    summaries: List[SweepSummary] = []
    for row, column in JUDGEMENT_PAIRS:
        comparison = f"{DIMENSIONS[row]} vs {DIMENSIONS[column]}"
        own = [item for item in rows if item.comparison == comparison]
        baseline_value = float(matrix[row][column])
        position = min(range(len(own)), key=lambda index: abs(own[index].value - baseline_value))

        def first_reversal(indices: range) -> Tuple[float, Optional[SweepRow]]:
            reached = own[position].value
            for index in indices:
                if own[index].ranking_changed:
                    return reached, own[index]
                reached = own[index].value
            return reached, None

        holds_from, down = first_reversal(range(position - 1, -1, -1))
        holds_to, up = first_reversal(range(position + 1, len(own)))
        summaries.append(
            SweepSummary(
                comparison=comparison,
                baseline_value=baseline_value,
                holds_from=holds_from,
                holds_to=holds_to,
                reversal_down=down,
                reversal_up=up,
                reversal_within_cr_limit=any(i.ranking_changed and i.within_cr_limit for i in own),
                holds_within_cr_limit=not any(i.within_cr_limit and i.ranking_changed for i in own),
            )
        )
    return summaries
