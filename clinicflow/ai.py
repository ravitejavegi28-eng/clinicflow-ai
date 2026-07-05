"""Optional LLM parsing with deterministic, offline-safe fallbacks."""

from __future__ import annotations

import json
import os
import re
from datetime import date, datetime, timedelta
from typing import Any

from .config import CLINIC_CLOSE_MINUTE, CLINIC_OPEN_MINUTE, DEFAULT_OPENAI_MODEL


def _parse_clock(hour: str, minute: str | None, meridiem: str | None) -> int:
    value = int(hour)
    if meridiem:
        marker = meridiem.lower()
        value %= 12
        if marker == "pm":
            value += 12
    return value * 60 + int(minute or 0)


def offline_parse_absence(
    text: str, staff: list[dict[str, Any]], today: date | None = None
) -> dict[str, Any]:
    """Parse the prepared demo sentence without network access."""
    today = today or date.today()
    lowered = text.lower()
    matched_staff = next(
        (person for person in staff if re.search(rf"\b{re.escape(person['name'].lower())}\b", lowered)),
        None,
    )
    if "tomorrow" in lowered:
        work_date = today + timedelta(days=1)
    elif "today" in lowered:
        work_date = today
    else:
        iso_match = re.search(r"\b(20\d{2}-\d{2}-\d{2})\b", text)
        try:
            work_date = datetime.strptime(iso_match.group(1), "%Y-%m-%d").date() if iso_match else None
        except ValueError:
            work_date = None

    clock_pattern = re.compile(
        r"(\d{1,2})(?::(\d{2}))?\s*(am|pm)?\s*(?:to|until|-)\s*"
        r"(\d{1,2})(?::(\d{2}))?\s*(am|pm)?",
        re.IGNORECASE,
    )
    clock_match = clock_pattern.search(text)
    start_minute = end_minute = None
    if clock_match:
        h1, m1, p1, h2, m2, p2 = clock_match.groups()
        # "9 to 1 PM" conventionally inherits PM only for the end.
        start_minute = _parse_clock(h1, m1, p1)
        end_minute = _parse_clock(h2, m2, p2)

    result = {
        "staff_id": matched_staff["id"] if matched_staff else None,
        "staff_name": matched_staff["name"] if matched_staff else None,
        "work_date": work_date.isoformat() if work_date else None,
        "start_minute": start_minute,
        "end_minute": end_minute,
        "reason": "Sick leave" if "sick" in lowered or "fever" in lowered else "Unavailable",
        "source": "offline parser",
    }
    result["valid"] = validate_absence(result, staff)
    return result


def validate_absence(value: dict[str, Any], staff: list[dict[str, Any]]) -> bool:
    staff_ids = {person["id"] for person in staff}
    try:
        date.fromisoformat(str(value.get("work_date")))
        start = int(value.get("start_minute"))
        end = int(value.get("end_minute"))
    except (TypeError, ValueError):
        return False
    return (
        value.get("staff_id") in staff_ids
        and CLINIC_OPEN_MINUTE <= start < end <= CLINIC_CLOSE_MINUTE
    )


def parse_absence(
    text: str, staff: list[dict[str, Any]], today: date | None = None
) -> dict[str, Any]:
    """Try the Responses API, then reliably fall back to local parsing."""
    fallback = offline_parse_absence(text, staff, today)
    if not os.getenv("OPENAI_API_KEY"):
        return fallback
    try:
        from openai import OpenAI

        staff_reference = [{"id": item["id"], "name": item["name"]} for item in staff]
        reference_date = (today or date.today()).isoformat()
        client = OpenAI()
        response = client.chat.completions.create(
            model=DEFAULT_OPENAI_MODEL,
            messages=[
                {
                    "role": "system",
                    "content": "You are a clinic scheduling assistant. Extract staff absences into structured JSON only.",
                },
                {
                    "role": "user",
                    "content": (
                        "Extract a clinic staff absence from the message. Return JSON only with keys: "
                        "staff_id (integer), staff_name (string), work_date (YYYY-MM-DD string), "
                        "start_minute (integer, minutes after midnight), end_minute (integer, minutes after midnight), and reason (string). "
                        f"Today is {reference_date}. Valid staff: {json.dumps(staff_reference)}. "
                        f"Message: {text}"
                    ),
                },
            ],
            temperature=0.0,
        )
        content = response.choices[0].message.content.strip()
        if content.startswith("```"):
            content = re.sub(r"^```(?:json)?\n|```$", "", content, flags=re.MULTILINE).strip()
        parsed = json.loads(content)
        parsed["source"] = "OpenAI"
        parsed["valid"] = validate_absence(parsed, staff)
        return parsed if parsed["valid"] else fallback
    except Exception:
        return fallback


def manual_absence(
    staff_id: int,
    work_date: date,
    start_minute: int,
    end_minute: int,
    staff: list[dict[str, Any]],
) -> dict[str, Any]:
    person = next(item for item in staff if item["id"] == staff_id)
    result = {
        "staff_id": staff_id,
        "staff_name": person["name"],
        "work_date": work_date.isoformat(),
        "start_minute": start_minute,
        "end_minute": end_minute,
        "reason": "Unavailable",
        "source": "manual fallback",
    }
    result["valid"] = validate_absence(result, staff)
    return result


def explain_change(change: dict[str, Any]) -> str:
    if change["time_changed"]:
        return (
            f"Moved to the earliest feasible slot with {change['new_technician_name']}, "
            "who has the required skill and no conflicting booking."
        )
    return (
        f"Kept the original appointment time and assigned {change['new_technician_name']}, "
        "who is qualified and available."
    )

