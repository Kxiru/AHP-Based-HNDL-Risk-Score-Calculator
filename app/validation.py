"""Input parsing and user-friendly validation for the desktop interface.

Invalid values are reported as readable messages; nothing is silently replaced
with a default value.
"""

from __future__ import annotations

from typing import Optional

from app.models import (
    CE_MAX_PERCENT,
    CE_MIN_PERCENT,
    DL_MIN_YEARS,
    MR_STAGES,
    Configuration,
)


class InputError(ValueError):
    """An invalid user input that can be explained without a traceback."""


def require_text(value: str, label: str) -> str:
    """Return stripped text or raise a friendly error when it is blank."""
    text = value.strip()
    if not text:
        raise InputError(f"Enter a {label}.")
    return text


def parse_number(text: str, label: str) -> float:
    """Parse a decimal number from a text entry."""
    try:
        return float(text.strip())
    except (ValueError, AttributeError) as exc:
        raise InputError(f"{label} must be a number.") from exc


def parse_ce(text: str) -> float:
    """Validate the Cryptographic Exposure percentage."""
    value = parse_number(text, "Cryptographic Exposure percentage")
    if not CE_MIN_PERCENT <= value <= CE_MAX_PERCENT:
        raise InputError("Cryptographic Exposure percentage must be between 0 and 100.")
    return value


def parse_dl(text: str, indefinite: bool) -> Optional[float]:
    """Validate Data Longevity years, or return None for an indefinite need."""
    if indefinite:
        return None
    value = parse_number(text, "Data Longevity lifetime")
    if value < DL_MIN_YEARS:
        raise InputError("Data Longevity lifetime cannot be negative.")
    return value


def stage_from_label(label: str) -> int:
    """Convert a selected MR description into its risk score."""
    for stage, description in MR_STAGES:
        if label.strip() == description:
            return stage
    raise InputError("Select a documented Migration Readiness planning stage.")


def build_configuration(
    name: str,
    ce_text: str,
    mr_label: str,
    dl_text: str,
    indefinite: bool,
) -> Configuration:
    """Build a fully validated configuration from raw widget values."""
    return Configuration(
        name=require_text(name, "configuration name"),
        ce_percent=parse_ce(ce_text),
        mr_stage=stage_from_label(mr_label),
        dl_years=parse_dl(dl_text, indefinite),
        dl_indefinite=indefinite,
    )


def parse_perturbation_percent(text: str) -> float:
    """Convert a percentage input into a relative proportion (e.g. 10 -> 0.10)."""
    value = parse_number(text, "Perturbation percentage")
    if value <= 0 or value >= 100:
        raise InputError("Perturbation percentage must be greater than 0 and less than 100.")
    return value / 100.0


def completeness_message(configuration: Configuration) -> str:
    """Describe whether a configuration is ready for comparison."""
    missing = configuration.missing_inputs()
    if missing:
        return "Incomplete - missing: " + ", ".join(missing)
    return "Ready for comparison and sensitivity analysis"
