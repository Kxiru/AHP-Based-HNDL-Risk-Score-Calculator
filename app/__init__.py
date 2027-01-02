"""Application package for the AHP-based HNDL risk scoring model."""

import subprocess
from pathlib import Path
from typing import Optional

APP_VERSION = "0.1.0"

__all__ = ["APP_VERSION", "git_short_hash", "gui", "models"]


def git_short_hash() -> Optional[str]:
    """Return the short git commit hash, or None if it cannot be determined."""
    try:
        completed = subprocess.run(
            ["git", "rev-parse", "--short", "HEAD"],
            cwd=Path(__file__).resolve().parent,
            capture_output=True,
            text=True,
            timeout=2,
            check=True,
        )
    except Exception:
        return None
    return completed.stdout.strip() or None


def version_string() -> str:
    """Return e.g. "0.1.0 (abc1234)", or just the version without git."""
    short_hash = git_short_hash()
    return f"{APP_VERSION} ({short_hash})" if short_hash else APP_VERSION
