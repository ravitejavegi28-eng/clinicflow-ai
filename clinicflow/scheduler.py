"""Constraint-based emergency schedule repair using OR-Tools CP-SAT."""

from __future__ import annotations

import time
from collections import defaultdict
from typing import Any

from ortools.sat.python import cp_model

from .config import CLINIC_CLOSE_MINUTE, SLOT_MINUTES
from .db import Database, overlaps


def _workload(schedule: list[dict[str, Any]], staff: list[dict[str, Any]]) -> dict[int, int]:
    values = {person["id"]: 0 for person in staff}
    for appointment in schedule:
        values[appointment["technician_id"]] += appointment["duration_minutes"]
    return values


def validate_schedule(db: Database, work_date: str) -> list[str]:
    """Return human-readable violations; an empty list means valid."""
    schedule = db.get_schedule(work_date)
    staff = {person["id"]: person for person in db.list_staff()}
    violations: list[str] = []
    for index, left in enumerate(schedule):
        skills = staff[left["technician_id"]]["skills"].split(",")
        if left["required_skill"] not in skills:
            violations.append(f"Appointment {left['id']} has an unqualified technician")
        availability = db.rows(
            """SELECT * FROM staff_availability
               WHERE staff_id = ? AND work_date = ?""",
            (left["technician_id"], work_date),
        )
        if not availability or not (
            availability[0]["start_minute"] <= left["start_minute"]
            and left["start_minute"] + left["duration_minutes"] <= availability[0]["end_minute"]
        ):
            violations.append(f"Appointment {left['id']} is outside staff availability")
        for right in schedule[index + 1 :]:
            if not overlaps(
                left["start_minute"], left["duration_minutes"],
                right["start_minute"], right["duration_minutes"],
            ):
                continue
            if left["technician_id"] == right["technician_id"]:
                violations.append(f"Technician conflict: {left['id']} and {right['id']}")
            if left["resource_id"] == right["resource_id"]:
                violations.append(f"Chair conflict: {left['id']} and {right['id']}")
            if left["patient_id"] == right["patient_id"]:
                violations.append(f"Patient conflict: {left['id']} and {right['id']}")
    workload = _workload(schedule, list(staff.values()))
    for staff_id, minutes in workload.items():
        if minutes > staff[staff_id]["max_minutes"]:
            violations.append(f"{staff[staff_id]['name']} exceeds maximum hours")
    return violations


def repair_schedule(db: Database, absence: dict[str, Any]) -> dict[str, Any]:
    """Repair appointments affected by one validated staff absence."""
    started = time.perf_counter()
    work_date = absence["work_date"]
    schedule = db.get_schedule(work_date)
    staff = db.list_staff()
    staff_by_id = {person["id"]: person for person in staff}
    resources = db.list_resources()

    affected = [
        item for item in schedule
        if item["technician_id"] == absence["staff_id"]
        and overlaps(
            item["start_minute"], item["duration_minutes"],
            absence["start_minute"], absence["end_minute"] - absence["start_minute"],
        )
    ]
    affected_ids = {item["id"] for item in affected}
    frozen = [item for item in schedule if item["id"] not in affected_ids]

    if not affected:
        return {
            "status": "NO_CHANGES",
            "solve_time_ms": round((time.perf_counter() - started) * 1000, 2),
            "absence": absence,
            "affected": [], "assignments": [], "unresolved": [],
            "metrics": {"before_uncovered": 0, "after_uncovered": 0, "appointments_changed": 0},
        }

    availability_rows = db.rows(
        "SELECT * FROM staff_availability WHERE work_date = ?", (work_date,)
    )
    availability = {row["staff_id"]: row for row in availability_rows}
    frozen_workload = _workload(frozen, staff)

    model = cp_model.CpModel()
    option_vars: dict[tuple[int, int], cp_model.IntVar] = {}
    option_values: dict[tuple[int, int], dict[str, Any]] = {}
    options_by_appointment: dict[int, list[tuple[int, int]]] = defaultdict(list)
    unresolved_vars: dict[int, cp_model.IntVar] = {}
    intervals_by_staff: dict[int, list[cp_model.IntervalVar]] = defaultdict(list)
    intervals_by_resource: dict[int, list[cp_model.IntervalVar]] = defaultdict(list)
    intervals_by_patient: dict[int, list[cp_model.IntervalVar]] = defaultdict(list)

    for appointment in affected:
        duration = appointment["duration_minutes"]
        option_index = 0
        for start_minute in range(
            appointment["start_minute"], CLINIC_CLOSE_MINUTE - duration + 1, SLOT_MINUTES
        ):
            for person in staff:
                if appointment["required_skill"] not in person["skills"].split(","):
                    continue
                available = availability.get(person["id"])
                if not available or start_minute < available["start_minute"] or start_minute + duration > available["end_minute"]:
                    continue
                if person["id"] == absence["staff_id"] and overlaps(
                    start_minute, duration,
                    absence["start_minute"], absence["end_minute"] - absence["start_minute"],
                ):
                    continue
                for resource in resources:
                    blocked = any(
                        overlaps(start_minute, duration, row["start_minute"], row["duration_minutes"])
                        and (
                            row["technician_id"] == person["id"]
                            or row["resource_id"] == resource["id"]
                            or row["patient_id"] == appointment["patient_id"]
                        )
                        for row in frozen
                    )
                    if blocked:
                        continue
                    key = (appointment["id"], option_index)
                    option_vars[key] = model.new_bool_var(f"a{appointment['id']}_o{option_index}")
                    interval = model.new_optional_fixed_size_interval_var(
                        start_minute,
                        duration,
                        option_vars[key],
                        f"interval_a{appointment['id']}_o{option_index}",
                    )
                    intervals_by_staff[person["id"]].append(interval)
                    intervals_by_resource[resource["id"]].append(interval)
                    intervals_by_patient[appointment["patient_id"]].append(interval)
                    option_values[key] = {
                        "start_minute": start_minute,
                        "technician_id": person["id"],
                        "resource_id": resource["id"],
                        "duration": duration,
                        "patient_id": appointment["patient_id"],
                    }
                    options_by_appointment[appointment["id"]].append(key)
                    option_index += 1
        unresolved = model.new_bool_var(f"a{appointment['id']}_unresolved")
        unresolved_vars[appointment["id"]] = unresolved
        model.add(
            sum(option_vars[key] for key in options_by_appointment[appointment["id"]])
            + unresolved
            == 1
        )

    # Optional intervals express all affected-to-affected collisions compactly.
    for interval_group in (
        intervals_by_staff.values(),
        intervals_by_resource.values(),
        intervals_by_patient.values(),
    ):
        for intervals in interval_group:
            if len(intervals) > 1:
                model.add_no_overlap(intervals)

    workload_vars: dict[int, cp_model.IntVar] = {}
    for person in staff:
        contributions = [
            value["duration"] * option_vars[key]
            for key, value in option_values.items()
            if value["technician_id"] == person["id"]
        ]
        workload = model.new_int_var(0, person["max_minutes"], f"workload_{person['id']}")
        model.add(workload == frozen_workload[person["id"]] + sum(contributions))
        workload_vars[person["id"]] = workload
    max_workload = model.new_int_var(0, 480, "max_workload")
    min_workload = model.new_int_var(0, 480, "min_workload")
    model.add_max_equality(max_workload, list(workload_vars.values()))
    model.add_min_equality(min_workload, list(workload_vars.values()))

    original_by_id = {item["id"]: item for item in affected}
    objective_terms: list[Any] = [
        10_000 * unresolved for unresolved in unresolved_vars.values()
    ]
    for key, variable in option_vars.items():
        original = original_by_id[key[0]]
        option = option_values[key]
        if option["start_minute"] != original["start_minute"]:
            objective_terms.append(1_000 * variable)
        if option["technician_id"] != original["technician_id"]:
            objective_terms.append(100 * variable)
        delay_units = (option["start_minute"] - original["start_minute"]) // SLOT_MINUTES
        objective_terms.append(10 * delay_units * variable)
    objective_terms.append(max_workload - min_workload)
    model.minimize(sum(objective_terms))

    solver = cp_model.CpSolver()
    solver.parameters.max_time_in_seconds = 5.0
    solver.parameters.num_search_workers = 8
    status = solver.solve(model)
    status_name = solver.status_name(status)
    assignments: list[dict[str, Any]] = []
    unresolved: list[dict[str, Any]] = []

    if status in (cp_model.OPTIMAL, cp_model.FEASIBLE):
        for appointment in affected:
            if solver.value(unresolved_vars[appointment["id"]]):
                unresolved.append(appointment)
                continue
            selected_key = next(
                key for key in options_by_appointment[appointment["id"]]
                if solver.value(option_vars[key])
            )
            selected = option_values[selected_key]
            assignments.append(
                {
                    "appointment_id": appointment["id"],
                    "patient_name": appointment["patient_name"],
                    "patient_phone": appointment["patient_phone"],
                    "service_name": appointment["service_name"],
                    "original_start_minute": appointment["start_minute"],
                    "original_technician_id": appointment["technician_id"],
                    "original_technician_name": appointment["technician_name"],
                    "new_start_minute": selected["start_minute"],
                    "new_technician_id": selected["technician_id"],
                    "new_technician_name": staff_by_id[selected["technician_id"]]["name"],
                    "new_technician_phone": staff_by_id[selected["technician_id"]]["phone"],
                    "new_resource_id": selected["resource_id"],
                    "time_changed": selected["start_minute"] != appointment["start_minute"],
                    "technician_changed": selected["technician_id"] != appointment["technician_id"],
                }
            )
    else:
        unresolved = affected.copy()

    return {
        "status": status_name,
        "solve_time_ms": round((time.perf_counter() - started) * 1000, 2),
        "absence": absence,
        "affected": affected,
        "assignments": assignments,
        "unresolved": unresolved,
        "metrics": {
            "before_uncovered": len(affected),
            "after_uncovered": len(unresolved),
            "appointments_changed": sum(
                item["time_changed"] or item["technician_changed"] for item in assignments
            ),
            "time_changes": sum(item["time_changed"] for item in assignments),
        },
    }
