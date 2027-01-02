"""Foundational constants and data models for the HNDL risk scoring model.

Three dimensions are retained: Cryptographic exposure (CE), Migration
Readiness (MR) and Data longevity (DL). Each uses an anchored ordinal scale
from 1 to 4 where a higher score always means greater HNDL risk.
"""

from __future__ import annotations

from dataclasses import dataclass
from fractions import Fraction
from typing import Dict, List, Optional, Sequence, Tuple

DIMENSIONS: Tuple[str, str, str] = ("CE", "MR", "DL")

DIMENSION_NAMES: Dict[str, str] = {
    "CE": "Cryptographic exposure",
    "MR": "Migration readiness",
    "DL": "Data longevity",
}

JUDGEMENT_LABEL_NOTE = (
    "Judgement labels such as \"CE vs MR\" give a_ij: the comparison of the row "
    "dimension (i) over the column dimension (j)."
)

SENSITIVITY_NOTE = (
    "All analyses are one-at-a-time: the judgement sweep and both perturbations "
    "change a single judgement or a single score at a time, with no joint changes."
)

JUDGEMENT_PERTURBATION_TEXT = (
    "Judgement perturbation: each judgement is moved one Saaty step in each direction, "
    "reciprocals following."
)
SCORE_PERTURBATION_TEXT = (
    "Score perturbation: each dimension score of each configuration is moved by one "
    "level, one at a time, with all other scores and the weights held constant; only "
    "feasible changes within 1-4 are applied."
)
TIPPING_POINT_TEXT = "Tipping point: a change that reverses the ranking."

DIMENSION_LEGEND = "CE = Cryptographic exposure, MR = Migration readiness, DL = Data longevity"

SCORE_MIN = 1
SCORE_MAX = 4

CE_MIN_PERCENT = 0.0
CE_MAX_PERCENT = 100.0
CE_THRESHOLDS: Tuple[float, ...] = (25.0, 50.0, 75.0)

MR_STAGES: Tuple[Tuple[int, str], ...] = (
    (1, "Approved roadmap with dated milestones and assigned owners, and pilots or testing under way."),
    (2, "Approved roadmap with dated milestones and assigned owners, but no pilots or testing yet."),
    (3, "Informal or draft plans only, without dated milestones or assigned owners."),
    (4, "No documented migration plan."),
)

DL_MIN_YEARS = 0.0
DL_THRESHOLDS: Tuple[float, ...] = (10.0, 20.0, 30.0)

SAATY_SCALE: Tuple[Fraction, ...] = (
    Fraction(1, 9),
    Fraction(1, 8),
    Fraction(1, 7),
    Fraction(1, 6),
    Fraction(1, 5),
    Fraction(1, 4),
    Fraction(1, 3),
    Fraction(1, 2),
    Fraction(1, 1),
    Fraction(2, 1),
    Fraction(3, 1),
    Fraction(4, 1),
    Fraction(5, 1),
    Fraction(6, 1),
    Fraction(7, 1),
    Fraction(8, 1),
    Fraction(9, 1),
)

DEFAULT_MATRIX: Tuple[Tuple[float, ...], ...] = (
    (1.0, 2.0, 0.5),
    (0.5, 1.0, 0.25),
    (2.0, 4.0, 1.0),
)

RANDOM_CONSISTENCY_INDEX: Dict[int, float] = {3: 0.58}
CR_THRESHOLD = 0.10

COMPOSITE_PRECISION = 3

# Composite scores closer than this are treated as tied when ranking.
TIE_TOLERANCE = 1e-9

HELP_CE = (
    "Estimate the proportion of in-scope EHR data whose confidentiality depends on "
    "RSA- or ECC-based key establishment or key management."
)
DETAIL_CE = (
    "Data protected by PQC or hybrid key establishment (e.g. ML-KEM) should be counted "
    "as protected for this model. A higher percentage indicates greater exposure to "
    "future quantum decryption."
)
NOTE_CE = (
    "Cryptographic exposure concerns the cryptographic mechanisms protecting the data, "
    "rather than the organisation's ability to migrate those mechanisms. Migration "
    "capability is assessed separately."
)
HELP_MR = (
    "Select the most advanced documented stage of the organisation's PQC migration "
    "planning. Consider whether a formal roadmap exists, whether milestones have dates, "
    "whether owners are assigned, and whether pilots or testing are under way."
)
WARNING_MR = (
    "Migration readiness is scored inversely: a score of 1 represents the highest "
    "readiness and lowest associated risk, while a score of 4 represents the lowest "
    "readiness and highest associated risk."
)
NOTE_MR = (
    "This indicator is a proxy for migration planning readiness, not a direct measure "
    "of migration time. It does not retrospectively protect ciphertext already "
    "harvested under vulnerable cryptography."
)
HELP_DL = (
    "Estimate how long the information must remain confidential to prevent unacceptable "
    "harm from disclosure. Consider the longest required confidentiality lifetime among "
    "the EHR data categories being assessed."
)
NOTE_DL = (
    "Confidentiality lifetime is not necessarily the same as data retention period. A "
    "record may be retained for a different period from the length of time for which its "
    "disclosure would remain harmful."
)
SWEEP_NOTE = (
    "Each judgement is varied alone with the other two held fixed, so CR rises as it moves away "
    "from its baseline; this is not a test of every consistent matrix."
)

MARGIN_HELP = (
    "Margin: the smallest gap between any two adjacent ranks in the new ranking "
    "(tied configurations share a rank). A small margin means the ranking is close "
    "to changing."
)

LIMITATION_NOTICE = (
    "The composite score R is a relative prioritisation index for comparing "
    "configurations, not an absolute measure of risk or a probability. It is "
    "semi-quantitative and does not predict when a cryptographically relevant "
    "quantum computer will become available."
)


@dataclass
class Configuration:
    """Inputs for one hypothetical cloud-EHR configuration."""

    name: str
    ce_percent: Optional[float] = None
    mr_stage: Optional[int] = None
    dl_years: Optional[float] = None
    dl_indefinite: bool = False

    def missing_inputs(self) -> Tuple[str, ...]:
        """Return labels for dimension inputs that have not been supplied."""
        missing = []
        if self.ce_percent is None:
            missing.append("Cryptographic exposure percentage")
        if self.mr_stage is None:
            missing.append("Migration readiness planning stage")
        if self.dl_years is None and not self.dl_indefinite:
            missing.append("Data longevity lifetime (years or indefinite)")
        return tuple(missing)

    @property
    def is_complete(self) -> bool:
        """True when all three dimension inputs are available."""
        return not self.missing_inputs()


@dataclass(frozen=True)
class DimensionScores:
    """Ordinal 1-4 scores for the three retained dimensions."""

    ce: int
    mr: int
    dl: int

    def as_tuple(self) -> Tuple[int, int, int]:
        return (self.ce, self.mr, self.dl)


@dataclass(frozen=True)
class AhpResult:
    """Priority vector, eigenvalue and consistency measures for a matrix."""

    weights: Tuple[float, float, float]
    lambda_max: float
    ci: float
    ri: float
    cr: float

    @property
    def is_consistent(self) -> bool:
        return self.cr <= CR_THRESHOLD


@dataclass(frozen=True)
class ConfigurationResult:
    """Composite result for one complete configuration."""

    configuration_name: str
    scores: DimensionScores
    contributions: Tuple[float, float, float]
    composite: float


def short_label(name: str) -> str:
    """Short label for a configuration: the token before the first colon.

    "Configuration A: Legacy" -> "A". Names without a colon use their first
    12 characters.
    """
    prefix, colon, _ = name.partition(":")
    if colon and prefix.split():
        return prefix.split()[-1]
    return name.strip()[:12]


def short_labels(names: Sequence[str]) -> List[str]:
    """Short labels for several names, made unique by numbering repeats."""
    labels: List[str] = []
    for name in names:
        label = short_label(name)
        candidate, count = label, 1
        while candidate in labels:
            count += 1
            candidate = f"{label}#{count}"
        labels.append(candidate)
    return labels


def short_ranking(ranking: Sequence[str], names: Sequence[str]) -> str:
    """Render a ranking such as ("A", "B = C") as "A > B = C" using short labels.

    Entries are decomposed using the known configuration names so that names
    containing " = " still map correctly.
    """
    lookup = dict(zip(names, short_labels(names)))
    groups: List[str] = []
    for entry in ranking:
        parts: List[str] = []
        remaining = entry
        while remaining:
            match = next(
                (name for name in lookup if remaining == name or remaining.startswith(name + " = ")),
                None,
            )
            if match is None:
                parts.append(remaining)
                break
            parts.append(lookup[match])
            remaining = remaining[len(match) + 3 :]
        groups.append(" = ".join(parts))
    return " > ".join(groups)


def default_configurations() -> Tuple[Configuration, ...]:
    """Return the illustrative hypothetical configurations.

    A and B are extreme-case sanity checks (A dominates B on every dimension).
    C and D are trade-off cases: neither dominates the other, so their ranking
    depends on the weights and is sensitive to score changes.
    """
    return (
        Configuration(
            name="Configuration A: Legacy cloud-EHR deployment",
            ce_percent=85.0,
            mr_stage=4,
            dl_indefinite=True,
        ),
        Configuration(
            name="Configuration B: PQC-ready cloud-EHR deployment",
            ce_percent=20.0,
            mr_stage=1,
            dl_years=15.0,
        ),
        Configuration(
            name="Configuration C: High exposure, high readiness",
            ce_percent=90.0,
            mr_stage=1,
            dl_years=15.0,
        ),
        Configuration(
            name="Configuration D: Low exposure, no migration plan",
            ce_percent=30.0,
            mr_stage=4,
            dl_years=25.0,
        ),
    )
