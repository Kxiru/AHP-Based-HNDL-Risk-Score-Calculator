"""Anchored dimension scoring and weighted composite calculation.

Every dimension uses an ordinal 1-4 scale where a higher score means greater
HNDL confidentiality risk. The composite is a weighted sum of AHP-derived
weights that sum to one, so it also lies between 1 and 4.
"""

from __future__ import annotations

import math
from typing import Optional, Sequence, Tuple, Union

from app.models import (
    CE_MAX_PERCENT,
    CE_MIN_PERCENT,
    CE_THRESHOLDS,
    DL_MIN_YEARS,
    DL_THRESHOLDS,
    MR_STAGES,
    SCORE_MAX,
    SCORE_MIN,
    AhpResult,
    Configuration,
    ConfigurationResult,
    DimensionScores,
)

ScoresLike = Union[DimensionScores, Sequence[int]]


def score_ce_percent(percent: float) -> int:
    """Map the RSA/ECC-dependent share (0-100) to a 1-4 exposure score."""
    if not math.isfinite(percent):
        raise ValueError(f"Cryptographic Exposure percentage must be a finite number; got {percent}.")
    if percent < CE_MIN_PERCENT or percent > CE_MAX_PERCENT:
        raise ValueError(f"Cryptographic Exposure percentage must be between 0 and 100; got {percent}.")
    for score, threshold in enumerate(CE_THRESHOLDS, start=SCORE_MIN):
        if percent <= threshold:
            return score
    return SCORE_MAX


def score_mr_stage(stage: int) -> int:
    """Return the risk score for a documented migration planning stage."""
    allowed = tuple(value for value, _ in MR_STAGES)
    if stage not in allowed:
        raise ValueError(f"Migration Readiness stage must be one of {allowed}; got {stage}.")
    return stage


def score_dl_years(years: Optional[float], indefinite: bool = False) -> int:
    """Map a required confidentiality lifetime to a 1-4 risk score."""
    if indefinite:
        return SCORE_MAX
    if years is None:
        raise ValueError("A confidentiality lifetime or an indefinite requirement is required.")
    if not math.isfinite(years):
        raise ValueError(
            f"Confidentiality lifetime must be a finite number of years; got {years}. "
            "Use the indefinite option for an unbounded lifetime."
        )
    if years < DL_MIN_YEARS:
        raise ValueError(f"Confidentiality lifetime cannot be negative; got {years}.")
    for score, threshold in enumerate(DL_THRESHOLDS, start=SCORE_MIN):
        if years <= threshold:
            return score
    return SCORE_MAX


def score_configuration(configuration: Configuration) -> DimensionScores:
    """Derive all three dimension scores for one configuration."""
    percent = configuration.ce_percent
    stage = configuration.mr_stage
    if percent is None or stage is None:
        missing = configuration.missing_inputs()
        raise ValueError("Configuration is incomplete: " + ", ".join(missing) + ".")
    return DimensionScores(
        ce=score_ce_percent(percent),
        mr=score_mr_stage(stage),
        dl=score_dl_years(configuration.dl_years, configuration.dl_indefinite),
    )


def _as_score_tuple(scores: ScoresLike) -> Tuple[int, ...]:
    if isinstance(scores, DimensionScores):
        return scores.as_tuple()
    values = tuple(scores)
    if len(values) != 3:
        raise ValueError("Exactly three dimension scores are required.")
    return values


def dimension_contributions(
    weights: Sequence[float], scores: ScoresLike
) -> Tuple[float, float, float]:
    """Return each weighted contribution w_i * s_i after validating inputs."""
    priority = tuple(weights)
    dimension_scores = _as_score_tuple(scores)
    if len(priority) != 3:
        raise ValueError("Exactly three AHP weights are required.")
    if any(weight <= 0 for weight in priority):
        raise ValueError("AHP weights must be positive.")
    if abs(sum(priority) - 1.0) > 1e-6:
        raise ValueError("AHP weights must sum to 1.")
    for score in dimension_scores:
        if not SCORE_MIN <= score <= SCORE_MAX:
            raise ValueError(f"Dimension scores must be between 1 and 4; got {score}.")
    return tuple(weight * score for weight, score in zip(priority, dimension_scores))


def composite_score(weights: Sequence[float], scores: ScoresLike) -> float:
    """Calculate R = sum(w_i * s_i), which must lie in the interval 1-4."""
    result = sum(dimension_contributions(weights, scores))
    if not (SCORE_MIN - 1e-9 <= result <= SCORE_MAX + 1e-9):
        raise ValueError(f"Composite score {result} is outside the expected 1-4 range.")
    return result


def evaluate_configuration(
    configuration: Configuration, weighting: Union[Sequence[float], AhpResult]
) -> ConfigurationResult:
    """Score one configuration against either a weight vector or an AHP result."""
    weights = weighting.weights if isinstance(weighting, AhpResult) else tuple(weighting)
    scores = score_configuration(configuration)
    contributions = dimension_contributions(weights, scores)
    return ConfigurationResult(
        configuration_name=configuration.name,
        scores=scores,
        contributions=contributions,
        composite=sum(contributions),
    )
