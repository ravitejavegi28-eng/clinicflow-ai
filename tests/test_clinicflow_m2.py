"""Unit tests for Member 2 database extensions and notification module."""

from __future__ import annotations

from datetime import date, timedelta
import pytest

from clinicflow.db import Database
from clinicflow.notifications import (
    appointment_cancelled,
    appointment_confirmation,
    waitlist_offer,
)


@pytest.fixture()
def database(tmp_path):
    """Set up an ephemeral test database and seed it."""
    db = Database(tmp_path / "test_m2.db")
    db.reset_and_seed(base_date=date(2026, 7, 5))
    return db


def test_get_patient_appointments(database):
    """Test retrieving appointments by phone or ID."""
    # Seed contains patient 'Aarav Sharma' with phone '+919000000001'
    patient_phone = "+919000000001"
    
    # Verify search by phone number works
    apps = database.get_patient_appointments(patient_phone)
    assert len(apps) > 0
    assert apps[0]["patient_phone"] == patient_phone
    
    # Verify search by partial phone works
    apps_partial = database.get_patient_appointments("9000000001")
    assert len(apps_partial) > 0
    
    # Verify search by specific appointment ID works
    app_id = apps[0]["id"]
    apps_by_id = database.get_patient_appointments(str(app_id))
    assert len(apps_by_id) == 1
    assert apps_by_id[0]["id"] == app_id


def test_cancel_appointment(database):
    """Test cancelling an appointment updates status but keeps the record."""
    patient_phone = "+919000000001"
    apps = database.get_patient_appointments(patient_phone)
    assert len(apps) > 0
    app_to_cancel = apps[0]
    assert app_to_cancel["status"] == "scheduled"
    
    # Cancel the appointment
    database.cancel_appointment(app_to_cancel["id"])
    
    # Retrieve again and check status
    updated_apps = database.get_patient_appointments(patient_phone)
    cancelled_app = next(a for a in updated_apps if a["id"] == app_to_cancel["id"])
    assert cancelled_app["status"] == "cancelled"


def test_reschedule_appointment(database):
    """Test rescheduling updates date/time and re-allocates resources."""
    # Find an active scheduled appointment
    patient_phone = "+919000000001"
    apps = [a for a in database.get_patient_appointments(patient_phone) if a["status"] == "scheduled"]
    assert len(apps) > 0
    app = apps[0]
    
    original_date = app["work_date"]
    original_minute = app["start_minute"]
    
    # Find available slot on the next day (2026-07-07)
    reschedule_date = "2026-07-07"
    # Seed availability for the extra date to ensure slots exist
    with database.connect() as connection:
        connection.executemany(
            """INSERT INTO staff_availability (staff_id, work_date, start_minute, end_minute)
               VALUES (?, ?, 480, 1020)""",
            [(staff_id, reschedule_date) for staff_id in range(1, 7)],
        )
        
    slots = database.available_slots(reschedule_date, app["service_id"])
    assert len(slots) > 0
    target_slot = slots[0]
    
    # Perform rescheduling
    database.reschedule_appointment(app["id"], reschedule_date, target_slot)
    
    # Fetch updated details
    updated_apps = database.get_patient_appointments(patient_phone)
    updated_app = next(a for a in updated_apps if a["id"] == app["id"])
    
    assert updated_app["work_date"] == reschedule_date
    assert updated_app["start_minute"] == target_slot
    assert updated_app["status"] == "scheduled"


def test_waitlist_flow(database):
    """Test patient joining waitlist and search/replacement flow."""
    # Register patient & join waitlist
    patient_id = database.create_or_get_patient("Waitlist Test Patient", "+919999988888")
    preferred_date = "2026-07-06"
    service_id = 3 # Pediatric Blood Test
    
    waitlist_id = database.join_waitlist(patient_id, service_id, preferred_date)
    assert waitlist_id > 0
    
    # Find replacement
    replacement = database.find_waitlist_replacement(preferred_date, 600, service_id)
    assert replacement is not None
    assert replacement["patient_id"] == patient_id
    assert replacement["service_id"] == service_id
    assert replacement["status"] == "pending"
    
    # Accept offer
    # First, let's create a dummy appointment to take over
    with database.connect() as connection:
        cursor = connection.execute(
            """INSERT INTO appointments (patient_id, service_id, work_date, start_minute, technician_id, resource_id, status)
               VALUES (?, ?, ?, ?, ?, ?, ?)""",
            (1, service_id, preferred_date, 600, 1, 1, "cancelled"),
        )
        dummy_app_id = cursor.lastrowid
        
    database.accept_waitlist_offer(waitlist_id, dummy_app_id)
    
    # Verify waitlist is updated
    rows = database.rows("SELECT status, patient_id FROM waitlist WHERE id = ?", (waitlist_id,))
    assert rows[0]["status"] == "accepted"
    
    # Verify appointment patient is updated
    app_rows = database.rows("SELECT patient_id, status FROM appointments WHERE id = ?", (dummy_app_id,))
    assert app_rows[0]["patient_id"] == patient_id
    assert app_rows[0]["status"] == "scheduled"


def test_notification_preview_generation():
    """Verify notification previews generate correctly in different languages."""
    # Test English
    preview_en = appointment_confirmation("John Doe", "+12345", "Routine Blood Test", "2026-07-06", "9:00 AM", "Vikram", "English")
    assert "John Doe" in preview_en.message_text
    assert "Routine Blood Test" in preview_en.message_text
    assert "Vikram" in preview_en.message_text
    assert preview_en.language == "English"
    
    # Test Hindi
    preview_hi = appointment_cancelled("राम", "+919000000001", "Routine Blood Test", "2026-07-06", "9:00 AM", "Hindi")
    assert "राम" in preview_hi.message_text
    assert "सफलतापूर्वक रद्द" in preview_hi.message_text
    assert preview_hi.language == "Hindi"
    
    # Test Telugu
    preview_te = waitlist_offer("కిరణ్", "+919000000002", "Pediatric Blood Test", "2026-07-06", "10:00 AM", "Telugu")
    assert "కిరణ్" in preview_te.message_text
    assert "పరీక్ష" in preview_te.message_text
    assert preview_te.language == "Telugu"
