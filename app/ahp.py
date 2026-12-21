"""AHP pairwise comparison handling and principal eigenvector weighting.

The priority vector is obtained by deterministic power iteration on a positive
reciprocal comparison matrix. Geometric-mean and row-average approximations
are deliberately not used.
"""

from __future__ import annotations

from fractions import Fraction
from typing import List, Sequence, Tuple

from app.models import (
    DEFAULT_MATRIX,
    RANDOM_CONSISTENCY_INDEX,
    SAATY_SCALE,
    AhpResult,
)

Matrix = List[List[float]]


class AhpError(ValueError):
    """Base class for invalid pairwise comparisons or weighting failures."""


class ConvergenceError(AhpError):
    """Raised when power iteration does not converge within its limits."""


def saaty_label(value: float) -> str:
    """Render a Saaty-scale value, using fraction notation where needed."""
    fraction = Fraction(float(value)).limit_denominator(9)
    if fraction.denominator == 1:
        return str(fraction.numerator)
    return f"{fraction.numerator}/{fraction.denominator}"


def parse_saaty(label: str) -> float:
    """Parse a label and reject anything outside Saaty's 1/9 ... 9 scale."""
    try:
        fraction = Fraction(label.strip())
    except (ValueError, ZeroDivisionError) as exc:
        raise AhpError(f"'{label}' is not a valid Saaty-scale value.") from exc
    if fraction not in SAATY_SCALE:
        raise AhpError(f"'{label}' is not in Saaty's scale (1/9 to 9).")
    return float(fraction)


def _require_saaty(value: float) -> float:
    """Validate a numeric judgement against Saaty's scale."""
    if value <= 0 or Fraction(value).limit_denominator(9) not in SAATY_SCALE:
        raise AhpError("Pairwise comparisons must be positive Saaty-scale values.")
    return float(value)


def default_matrix() -> Matrix:
    """Return a fresh copy of the researcher-derived default matrix."""
    return [list(row) for row in DEFAULT_MATRIX]


def validate_matrix(matrix: Sequence[Sequence[float]]) -> None:
    """Check shape, positivity, unit diagonal and reciprocity."""
    size = len(matrix)
    if size == 0 or any(len(row) != size for row in matrix):
        raise AhpError("The comparison matrix must be square.")
    if size not in RANDOM_CONSISTENCY_INDEX:
        raise AhpError("This model requires a three-dimensional comparison matrix.")
    for row_index, row in enumerate(matrix):
        for column_index, value in enumerate(row):
            if value <= 0:
                raise AhpError("Pairwise comparisons must be positive and non-zero.")
            if row_index == column_index and abs(value - 1.0) > 1e-12:
                raise AhpError("Diagonal comparisons must always be 1.")
    for row_index in range(size):
        for column_index in range(row_index + 1, size):
            product = matrix[row_index][column_index] * matrix[column_index][row_index]
            if abs(product - 1.0) > 1e-9:
                raise AhpError("The pairwise comparison matrix must be reciprocal.")


def set_comparison(matrix: Matrix, row: int, column: int, value: float) -> None:
    """Set one judgement, its reciprocal, and keep both diagonal entries at 1."""
    size = len(matrix)
    if not (0 <= row < size and 0 <= column < size) or row == column:
        raise AhpError("A comparison must be between two different dimensions.")
    number = _require_saaty(value)
    matrix[row][column] = number
    matrix[column][row] = 1.0 / number
    matrix[row][row] = 1.0
    matrix[column][column] = 1.0


def principal_eigenvector(
    matrix: Sequence[Sequence[float]],
    tolerance: float = 1e-12,
    max_iterations: int = 1000,
) -> Tuple[float, ...]:
    """Return the normalised principal eigenvector via power iteration."""
    validate_matrix(matrix)
    size = len(matrix)
    weights = [1.0 / size] * size
    for _ in range(max_iterations):
        product = [
            sum(matrix[row][column] * weights[column] for column in range(size))
            for row in range(size)
        ]
        total = sum(product)
        if total <= 0 or any(value <= 0 for value in product):
            raise ConvergenceError("Power iteration produced a non-positive vector.")
        normalised = [value / total for value in product]
        change = sum(abs(normalised[index] - weights[index]) for index in range(size))
        weights = normalised
        if change < tolerance:
            if abs(sum(weights) - 1.0) > 1e-9 or any(weight <= 0 for weight in weights):
                raise ConvergenceError("The priority vector is not positive and normalised.")
            return tuple(weights)
    raise ConvergenceError(
        "Power iteration did not converge; review the pairwise comparisons."
    )


def lambda_max(matrix: Sequence[Sequence[float]], weights: Sequence[float]) -> float:
    """Estimate the maximum principal eigenvalue by component-wise ratios."""
    size = len(matrix)
    if len(weights) != size:
        raise AhpError("The weight vector must match the matrix dimension.")
    if any(weight <= 0 for weight in weights):
        raise AhpError("Principal eigenvalue requires positive weights.")
    estimates = []
    for row in range(size):
        product = sum(matrix[row][column] * weights[column] for column in range(size))
        estimates.append(product / weights[row])
    return sum(estimates) / size


def consistency(matrix: Sequence[Sequence[float]]) -> AhpResult:
    """Derive weights, lambda-max, CI, RI and CR for a comparison matrix."""
    validate_matrix(matrix)
    weights = principal_eigenvector(matrix)
    largest = lambda_max(matrix, weights)
    size = len(matrix)
    ci = (largest - size) / (size - 1)
    if abs(ci) < 1e-12:
        ci = 0.0
    ri = RANDOM_CONSISTENCY_INDEX[size]
    cr = ci / ri
    return AhpResult(weights=weights, lambda_max=largest, ci=ci, ri=ri, cr=cr)
