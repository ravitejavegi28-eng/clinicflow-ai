from __future__ import annotations

from datetime import date, timedelta

import pytest

from clinicflow.ai import offline_parse_absence
from clinicflow.db import Database
from clinicflow.scheduler import repair_schedule, validate_schedule


@pytest.fixture()
def database(tmp_path):
    db = Database(tmp_path / "test.db")
    db.reset_and_seed(base_date=date(2026, 7, 5))
    return db


def demo_absence(database):
    return offline_parse_absence(
        "Anjali is sick and unavailable tomorrow from 9 AM to 1 PM.",
        database.list_staff(),
        today=date(2026, 7, 5),
    )


def test_seed_data_is_complete_and_valid(database):
    assert len(database.list_patients()) == 20
    assert len(database.list_staff()) == 6
    assert len(database.get_schedule("2026-07-05")) == 15
    assert len(database.get_schedule("2026-07-06")) == 15
    assert validate_schedule(database, "2026-07-06") == []


def test_pediatric_appointments_only_use_qualified_staff(database):
    staff = {person["id"]: person for person in database.list_staff()}
    pediatric = [
        row for row in database.get_schedule("2026-07-06")
        if row["required_skill"] == "pediatric"
    ]
    assert pediatric
    assert all("pediatric" in staff[row["technician_id"]]["skills"] for row in pediatric)


def test_booking_rejects_slot_after_it_becomes_occupied(database):
    work_date = "2026-07-07"
    # Add availability for the extra booking date.
    with database.connect() as connection:
        connection.executemany(
            """INSERT INTO staff_availability
               (staff_id, work_date, start_minute, end_minute) VALUES (?, ?, 480, 1020)""",
            [(staff_id, work_date) for staff_id in range(1, 7)],
        )
    slot = database.available_slots(work_date, 3)[0]
    database.book_appointment(1, 3, work_date, slot)
    # The second chair and second pediatric technician still make the slot valid once.
    database.book_appointment(2, 3, work_date, slot)
    with pytest.raises(ValueError, match="no longer available"):
        database.book_appointment(3, 3, work_date, slot)


def test_invalid_absence_activates_fallback_path(database):
    parsed = offline_parse_absence(
        "Someone may be away later.", database.list_staff(), today=date(2026, 7, 5)
    )
    assert parsed["valid"] is False


def test_repair_preserves_unaffected_and_removes_absent_staff(database):
    absence = demo_absence(database)
    assert absence["valid"] is True
    before = {row["id"]: row for row in database.get_schedule(absence["work_date"])}
    proposal = repair_schedule(database, absence)

    assert proposal["status"] in {"OPTIMAL", "FEASIBLE"}
    assert proposal["metrics"]["before_uncovered"] == 4
    assert proposal["metrics"]["after_uncovered"] == 0
    assert proposal["metrics"]["time_changes"] >= 1
    affected_ids = {row["id"] for row in proposal["affected"]}

    # Proposal generation itself is non-mutating.
    after_proposal = {row["id"]: row for row in database.get_schedule(absence["work_date"])}
    assert before == after_proposal

    database.apply_changes(proposal["assignments"])
    after_apply = {row["id"]: row for row in database.get_schedule(absence["work_date"])}
    for appointment_id, original in before.items():
        if appointment_id not in affected_ids:
            assert after_apply[appointment_id] == original
    for row in after_apply.values():
        during_absence = row["start_minute"] < absence["end_minute"] and (
            row["start_minute"] + row["duration_minutes"] > absence["start_minute"]
        )
        assert not (row["technician_id"] == absence["staff_id"] and during_absence)
    assert validate_schedule(database, absence["work_date"]) == []


def test_impossible_pediatric_schedule_is_reported(database):
    absence = demo_absence(database)
    absence["end_minute"] = 17 * 60
    with database.connect() as connection:
        connection.execute(
            "DELETE FROM staff_availability WHERE staff_id = 2 AND work_date = ?",
            (absence["work_date"],),
        )
    proposal = repair_schedule(database, absence)
    assert proposal["unresolved"]
    assert proposal["metrics"]["after_uncovered"] > 0
