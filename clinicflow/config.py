"""Shared ClinicFlow configuration."""

from __future__ import annotations

import os
from pathlib import Path

SLOT_MINUTES = 15
CLINIC_OPEN_MINUTE = 8 * 60
CLINIC_CLOSE_MINUTE = 17 * 60
DEFAULT_DB_PATH = Path(os.getenv("CLINICFLOW_DB_PATH", "clinicflow.db"))
DEFAULT_OPENAI_MODEL = os.getenv("OPENAI_MODEL", "gpt-5.4-mini")


def minutes_to_time(value: int) -> str:
    """Convert minutes since midnight to a 12-hour display string."""
    hours, minutes = divmod(value, 60)
    suffix = "AM" if hours < 12 else "PM"
    display_hour = hours % 12 or 12
    return f"{display_hour}:{minutes:02d} {suffix}"


def time_to_minutes(value: str) -> int:
    """Convert HH:MM into minutes since midnight."""
    hours, minutes = (int(part) for part in value.split(":"))
    return hours * 60 + minutes

