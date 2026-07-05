"""SQLite persistence, deterministic demo data, and booking operations."""

from __future__ import annotations

import sqlite3
from datetime import date, timedelta
from pathlib import Path
from typing import Any, Iterable

from .config import (
    CLINIC_CLOSE_MINUTE,
    CLINIC_OPEN_MINUTE,
    DEFAULT_DB_PATH,
    SLOT_MINUTES,
)


SCHEMA = """
PRAGMA foreign_keys = ON;

CREATE TABLE IF NOT EXISTS patients (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL,
    phone TEXT NOT NULL UNIQUE
);

CREATE TABLE IF NOT EXISTS services (
    id INTEGER PRIMARY KEY,
    name TEXT NOT NULL,
    duration_minutes INTEGER NOT NULL,
    required_skill TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS staff (
    id INTEGER PRIMARY KEY,
    name TEXT NOT NULL UNIQUE,
    phone TEXT NOT NULL,
    skills TEXT NOT NULL,
    max_minutes INTEGER NOT NULL DEFAULT 480
);

CREATE TABLE IF NOT EXISTS staff_availability (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    staff_id INTEGER NOT NULL REFERENCES staff(id),
    work_date TEXT NOT NULL,
    start_minute INTEGER NOT NULL,
    end_minute INTEGER NOT NULL,
    UNIQUE(staff_id, work_date)
);

CREATE TABLE IF NOT EXISTS resources (
    id INTEGER PRIMARY KEY,
    name TEXT NOT NULL UNIQUE
);

CREATE TABLE IF NOT EXISTS appointments (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    patient_id INTEGER NOT NULL REFERENCES patients(id),
    service_id INTEGER NOT NULL REFERENCES services(id),
    work_date TEXT NOT NULL,
    start_minute INTEGER NOT NULL,
    technician_id INTEGER NOT NULL REFERENCES staff(id),
    resource_id INTEGER NOT NULL REFERENCES resources(id),
    status TEXT NOT NULL DEFAULT 'scheduled',
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS waitlist (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    patient_id INTEGER NOT NULL REFERENCES patients(id),
    service_id INTEGER NOT NULL REFERENCES services(id),
    preferred_date TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'pending',
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);
"""


def overlaps(start_a: int, duration_a: int, start_b: int, duration_b: int) -> bool:
    return start_a < start_b + duration_b and start_b < start_a + duration_a


class Database:
    """Small repository layer suitable for a local hackathon demo."""

    def __init__(self, path: str | Path = DEFAULT_DB_PATH):
        self.path = Path(path)

    def connect(self) -> sqlite3.Connection:
        connection = sqlite3.connect(self.path)
        connection.row_factory = sqlite3.Row
        connection.execute("PRAGMA foreign_keys = ON")
        return connection

    def initialize(self) -> None:
        with self.connect() as connection:
            connection.executescript(SCHEMA)

    def reset_and_seed(self, base_date: date | None = None) -> None:
        """Reset the local demo database and add 30 valid appointments."""
        base_date = base_date or date.today()
        with self.connect() as connection:
            connection.executescript(
                """
                DROP TABLE IF EXISTS appointments;
                DROP TABLE IF EXISTS waitlist;
                DROP TABLE IF EXISTS staff_availability;
                DROP TABLE IF EXISTS resources;
                DROP TABLE IF EXISTS staff;
                DROP TABLE IF EXISTS services;
                DROP TABLE IF EXISTS patients;
                """
            )
            connection.executescript(SCHEMA)

            patient_names = [
                "Aarav Sharma", "Aditi Rao", "Arjun Patel", "Diya Reddy",
                "Ishaan Verma", "Kavya Nair", "Meera Joshi", "Neha Gupta",
                "Pranav Singh", "Riya Kapoor", "Rohan Das", "Saanvi Iyer",
                "Sai Kumar", "Tara Menon", "Vihaan Shah", "Anaya Bose",
                "Dev Malhotra", "Ira Kulkarni", "Krish Yadav", "Myra Jain",
            ]
            connection.executemany(
                "INSERT INTO patients(name, phone) VALUES (?, ?)",
                [(name, f"+91900000{index:04d}") for index, name in enumerate(patient_names, 1)],
            )

            connection.executemany(
                "INSERT INTO services(id, name, duration_minutes, required_skill) VALUES (?, ?, ?, ?)",
                [
                    (1, "Routine Blood Test", 15, "routine"),
                    (2, "Fasting Blood Panel", 15, "fasting"),
                    (3, "Pediatric Blood Test", 30, "pediatric"),
                ],
            )
            staff = [
                (1, "Anjali", "+919811110001", "routine,fasting,pediatric", 480),
                (2, "Rohan", "+919811110002", "routine,fasting,pediatric", 480),
                (3, "Vikram", "+919811110003", "routine,fasting", 480),
                (4, "Meera", "+919811110004", "routine,fasting", 480),
                (5, "Sana", "+919811110005", "routine,fasting", 480),
                (6, "Kabir", "+919811110006", "routine", 480),
            ]
            connection.executemany(
                "INSERT INTO staff(id, name, phone, skills, max_minutes) VALUES (?, ?, ?, ?, ?)",
                staff,
            )
            connection.executemany(
                "INSERT INTO resources(id, name) VALUES (?, ?)",
                [(1, "Collection Chair 1"), (2, "Collection Chair 2")],
            )

            for work_date in (base_date, base_date + timedelta(days=1)):
                connection.executemany(
                    """INSERT INTO staff_availability
                       (staff_id, work_date, start_minute, end_minute)
                       VALUES (?, ?, ?, ?)""",
                    [
                        (staff_id, work_date.isoformat(), CLINIC_OPEN_MINUTE, CLINIC_CLOSE_MINUTE)
                        for staff_id in range(1, 7)
                    ],
                )

            # patient, service, start, technician, chair. Pediatric appointments
            # intentionally make tomorrow's Anjali absence a meaningful demo.
            daily_template = [
                (1, 1, 510, 1, 1), (2, 2, 510, 3, 2),
                (3, 3, 540, 1, 1), (4, 1, 540, 4, 2),
                (5, 3, 570, 1, 1), (6, 2, 570, 2, 2),
                (7, 3, 600, 1, 1), (8, 1, 600, 2, 2),
                (9, 2, 630, 3, 1), (10, 1, 630, 5, 2),
                (11, 1, 660, 1, 1), (12, 1, 660, 4, 2),
                (13, 3, 690, 2, 1), (14, 2, 690, 5, 2),
                (15, 1, 720, 6, 1),
            ]
            for day_offset, work_date in enumerate((base_date, base_date + timedelta(days=1))):
                for patient_id, service_id, start, technician_id, resource_id in daily_template:
                    shifted_patient = ((patient_id + day_offset * 5 - 1) % 20) + 1
                    connection.execute(
                        """INSERT INTO appointments
                           (patient_id, service_id, work_date, start_minute,
                            technician_id, resource_id)
                           VALUES (?, ?, ?, ?, ?, ?)""",
                        (
                            shifted_patient,
                            service_id,
                            work_date.isoformat(),
                            start,
                            technician_id,
                            resource_id,
                        ),
                    )

    def ensure_seeded(self) -> None:
        self.initialize()
        with self.connect() as connection:
            count = connection.execute("SELECT COUNT(*) FROM patients").fetchone()[0]
        if count == 0:
            self.reset_and_seed()

    def rows(self, query: str, parameters: Iterable[Any] = ()) -> list[dict[str, Any]]:
        with self.connect() as connection:
            return [dict(row) for row in connection.execute(query, tuple(parameters)).fetchall()]

    def list_patients(self) -> list[dict[str, Any]]:
        return self.rows("SELECT * FROM patients ORDER BY name")

    def list_services(self) -> list[dict[str, Any]]:
        return self.rows("SELECT * FROM services ORDER BY id")

    def list_staff(self) -> list[dict[str, Any]]:
        return self.rows("SELECT * FROM staff ORDER BY name")

    def list_resources(self) -> list[dict[str, Any]]:
        return self.rows("SELECT * FROM resources ORDER BY id")

    def get_schedule(self, work_date: str) -> list[dict[str, Any]]:
        return self.rows(
            """SELECT a.*, p.name AS patient_name, p.phone AS patient_phone,
                      s.name AS service_name, s.duration_minutes, s.required_skill,
                      st.name AS technician_name, st.phone AS technician_phone,
                      r.name AS resource_name
               FROM appointments a
               JOIN patients p ON p.id = a.patient_id
               JOIN services s ON s.id = a.service_id
               JOIN staff st ON st.id = a.technician_id
               JOIN resources r ON r.id = a.resource_id
               WHERE a.work_date = ? AND a.status = 'scheduled'
               ORDER BY a.start_minute, r.id""",
            (work_date,),
        )

    def _availability(self, staff_id: int, work_date: str) -> tuple[int, int] | None:
        rows = self.rows(
            """SELECT start_minute, end_minute FROM staff_availability
               WHERE staff_id = ? AND work_date = ?""",
            (staff_id, work_date),
        )
        return (rows[0]["start_minute"], rows[0]["end_minute"]) if rows else None

    def _eligible_assignments(
        self, work_date: str, start_minute: int, service: dict[str, Any]
    ) -> list[tuple[int, int]]:
        appointments = self.get_schedule(work_date)
        duration = service["duration_minutes"]
        candidates: list[tuple[int, int, int]] = []
        for staff in self.list_staff():
            if service["required_skill"] not in staff["skills"].split(","):
                continue
            availability = self._availability(staff["id"], work_date)
            if not availability or start_minute < availability[0] or start_minute + duration > availability[1]:
                continue
            staff_busy = any(
                row["technician_id"] == staff["id"]
                and overlaps(start_minute, duration, row["start_minute"], row["duration_minutes"])
                for row in appointments
            )
            if staff_busy:
                continue
            workload = sum(
                row["duration_minutes"] for row in appointments if row["technician_id"] == staff["id"]
            )
            if workload + duration > staff["max_minutes"]:
                continue
            for resource in self.list_resources():
                chair_busy = any(
                    row["resource_id"] == resource["id"]
                    and overlaps(start_minute, duration, row["start_minute"], row["duration_minutes"])
                    for row in appointments
                )
                if not chair_busy:
                    candidates.append((workload, staff["id"], resource["id"]))
        return [(staff_id, resource_id) for _, staff_id, resource_id in sorted(candidates)]

    def available_slots(self, work_date: str, service_id: int) -> list[int]:
        service = next(item for item in self.list_services() if item["id"] == service_id)
        last_start = CLINIC_CLOSE_MINUTE - service["duration_minutes"]
        return [
            start
            for start in range(CLINIC_OPEN_MINUTE, last_start + 1, SLOT_MINUTES)
            if self._eligible_assignments(work_date, start, service)
        ]

    def create_or_get_patient(self, name: str, phone: str) -> int:
        cleaned_name, cleaned_phone = name.strip(), phone.strip()
        if not cleaned_name or not cleaned_phone:
            raise ValueError("Patient name and phone are required.")
        with self.connect() as connection:
            existing = connection.execute(
                "SELECT id FROM patients WHERE phone = ?", (cleaned_phone,)
            ).fetchone()
            if existing:
                return int(existing["id"])
            cursor = connection.execute(
                "INSERT INTO patients(name, phone) VALUES (?, ?)",
                (cleaned_name, cleaned_phone),
            )
            return int(cursor.lastrowid)

    def book_appointment(
        self, patient_id: int, service_id: int, work_date: str, start_minute: int
    ) -> int:
        service = next(item for item in self.list_services() if item["id"] == service_id)
        if start_minute not in self.available_slots(work_date, service_id):
            raise ValueError("That slot is no longer available. Please choose another slot.")
        for appointment in self.get_schedule(work_date):
            if appointment["patient_id"] == patient_id and overlaps(
                start_minute,
                service["duration_minutes"],
                appointment["start_minute"],
                appointment["duration_minutes"],
            ):
                raise ValueError("This patient already has an overlapping appointment.")
        technician_id, resource_id = self._eligible_assignments(
            work_date, start_minute, service
        )[0]
        with self.connect() as connection:
            cursor = connection.execute(
                """INSERT INTO appointments
                   (patient_id, service_id, work_date, start_minute,
                    technician_id, resource_id)
                   VALUES (?, ?, ?, ?, ?, ?)""",
                (patient_id, service_id, work_date, start_minute, technician_id, resource_id),
            )
            return int(cursor.lastrowid)

    def apply_changes(self, assignments: list[dict[str, Any]]) -> None:
        with self.connect() as connection:
            for assignment in assignments:
                connection.execute(
                    """UPDATE appointments
                       SET start_minute = ?, technician_id = ?, resource_id = ?
                       WHERE id = ?""",
                    (
                        assignment["new_start_minute"],
                        assignment["new_technician_id"],
                        assignment["new_resource_id"],
                        assignment["appointment_id"],
                    ),
                )

    def get_patient_appointments(self, search: str) -> list[dict[str, Any]]:
        """Find appointments by patient phone or appointment ID."""
        cleaned = search.strip()
        if not cleaned:
            return []
        
        if cleaned.isdigit():
            query = """
                SELECT a.*, p.name AS patient_name, p.phone AS patient_phone,
                       s.name AS service_name, s.duration_minutes, s.required_skill,
                       st.name AS technician_name, st.phone AS technician_phone,
                       r.name AS resource_name
                FROM appointments a
                JOIN patients p ON p.id = a.patient_id
                JOIN services s ON s.id = a.service_id
                JOIN staff st ON st.id = a.technician_id
                JOIN resources r ON r.id = a.resource_id
                WHERE a.id = ? OR p.phone = ? OR p.phone = ?
                ORDER BY a.work_date DESC, a.start_minute DESC
            """
            return self.rows(query, (int(cleaned), cleaned, f"+91{cleaned}"))
        else:
            like_param = f"%{cleaned}%" if len(cleaned) >= 4 else cleaned
            query = """
                SELECT a.*, p.name AS patient_name, p.phone AS patient_phone,
                       s.name AS service_name, s.duration_minutes, s.required_skill,
                       st.name AS technician_name, st.phone AS technician_phone,
                       r.name AS resource_name
                FROM appointments a
                JOIN patients p ON p.id = a.patient_id
                JOIN services s ON s.id = a.service_id
                JOIN staff st ON st.id = a.technician_id
                JOIN resources r ON r.id = a.resource_id
                WHERE p.phone = ? OR p.phone LIKE ?
                ORDER BY a.work_date DESC, a.start_minute DESC
            """
            return self.rows(query, (cleaned, like_param))

    def cancel_appointment(self, appointment_id: int) -> None:
        """Mark an appointment as cancelled."""
        with self.connect() as connection:
            exists = connection.execute(
                "SELECT 1 FROM appointments WHERE id = ?", (appointment_id,)
            ).fetchone()
            if not exists:
                raise ValueError(f"Appointment #{appointment_id} not found.")
            connection.execute(
                "UPDATE appointments SET status = 'cancelled' WHERE id = ?",
                (appointment_id,),
            )

    def reschedule_appointment(self, appointment_id: int, new_date: str, new_slot: int) -> None:
        """Update appointment date and start time with appropriate resource allocation."""
        rows = self.rows("SELECT * FROM appointments WHERE id = ?", (appointment_id,))
        if not rows:
            raise ValueError(f"Appointment #{appointment_id} not found.")
        app = rows[0]
        
        if app["status"] == "cancelled":
            raise ValueError("Cannot reschedule a cancelled appointment.")
            
        service_id = app["service_id"]
        
        if app["work_date"] == new_date and app["start_minute"] == new_slot:
            return
            
        with self.connect() as connection:
            connection.execute(
                "UPDATE appointments SET status = 'cancelled' WHERE id = ?",
                (appointment_id,),
            )
            try:
                service = next(item for item in self.list_services() if item["id"] == service_id)
                slots = self.available_slots(new_date, service_id)
                if new_slot not in slots:
                    raise ValueError("That slot is no longer available. Please choose another slot.")
                
                assignments = self._eligible_assignments(new_date, new_slot, service)
                if not assignments:
                    raise ValueError("No technician or collection chair is available for this slot.")
                
                technician_id, resource_id = assignments[0]
                connection.execute(
                    """UPDATE appointments
                       SET work_date = ?, start_minute = ?, technician_id = ?, resource_id = ?, status = 'scheduled'
                       WHERE id = ?""",
                    (new_date, new_slot, technician_id, resource_id, appointment_id),
                )
            except Exception as e:
                connection.execute(
                    "UPDATE appointments SET status = ? WHERE id = ?",
                    (app["status"], appointment_id),
                )
                raise e

    def join_waitlist(self, patient_id: int, service_id: int, preferred_date: str) -> int:
        """Insert a waitlist entry for a patient."""
        with self.connect() as connection:
            cursor = connection.execute(
                """INSERT INTO waitlist (patient_id, service_id, preferred_date)
                   VALUES (?, ?, ?)""",
                (patient_id, service_id, preferred_date),
            )
            return int(cursor.lastrowid)

    def find_waitlist_replacement(self, work_date: str, start_minute: int, service_id: int) -> dict[str, Any] | None:
        """Find a waitlist entry that matches the date and service for replacement."""
        query = """
            SELECT w.*, p.name AS patient_name, p.phone AS patient_phone, s.name AS service_name
            FROM waitlist w
            JOIN patients p ON p.id = w.patient_id
            JOIN services s ON s.id = w.service_id
            WHERE w.preferred_date = ? AND w.service_id = ? AND w.status = 'pending'
            ORDER BY w.created_at ASC
            LIMIT 1
        """
        rows = self.rows(query, (work_date, service_id))
        return rows[0] if rows else None

    def accept_waitlist_offer(self, waitlist_id: int, appointment_id: int) -> None:
        """Convert a waitlist entry into an appointment by replacing or updating."""
        with self.connect() as connection:
            connection.execute(
                "UPDATE waitlist SET status = 'accepted' WHERE id = ?",
                (waitlist_id,),
            )
            waitlist_rows = self.rows("SELECT * FROM waitlist WHERE id = ?", (waitlist_id,))
            if not waitlist_rows:
                return
            w = waitlist_rows[0]
            
            connection.execute(
                "UPDATE appointments SET patient_id = ?, status = 'scheduled' WHERE id = ?",
                (w["patient_id"], appointment_id),
            )

