"""ClinicFlow AI Streamlit application."""

from __future__ import annotations

from datetime import date, datetime, time, timedelta

import pandas as pd
import plotly.express as px
import streamlit as st

from clinicflow.ai import explain_change, manual_absence, parse_absence
from clinicflow.config import minutes_to_time
from clinicflow.db import Database
from clinicflow.scheduler import repair_schedule, validate_schedule
from clinicflow.notifications import emergency_schedule_change, manager_approval_pending


st.set_page_config(page_title="ClinicFlow AI", page_icon="🧪", layout="wide")


@st.cache_resource
def get_database() -> Database:
    database = Database()
    database.ensure_seeded()
    return database


db = get_database()


def schedule_frame(work_date: str) -> pd.DataFrame:
    rows = db.get_schedule(work_date)
    return pd.DataFrame(
        [
            {
                "ID": row["id"],
                "Time": minutes_to_time(row["start_minute"]),
                "Patient": row["patient_name"],
                "Test": row["service_name"],
                "Technician": row["technician_name"],
                "Chair": row["resource_name"],
                "Duration": f"{row['duration_minutes']} min",
            }
            for row in rows
        ]
    )


def render_booking() -> None:
    st.title("Patient booking")
    st.caption("Reserve a blood-test appointment with automatic technician and chair assignment.")
    services = db.list_services()
    service_lookup = {item["name"]: item for item in services}

    left, right = st.columns(2)
    with left:
        patient_name = st.text_input("Patient name", placeholder="Enter full name")
        phone = st.text_input("Phone number", placeholder="+91...")
        selected_service_name = st.selectbox("Test", list(service_lookup))
    with right:
        selected_date = st.date_input(
            "Appointment date", value=date.today() + timedelta(days=1),
            min_value=date.today(), max_value=date.today() + timedelta(days=7),
        )
        service = service_lookup[selected_service_name]
        slots = db.available_slots(selected_date.isoformat(), service["id"])
        if slots:
            selected_slot = st.selectbox("Available time", slots, format_func=minutes_to_time)
        else:
            selected_slot = None
            st.warning("No slots are available for this test on the selected date.")

    if st.button("Book appointment", type="primary", disabled=selected_slot is None):
        try:
            patient_id = db.create_or_get_patient(patient_name, phone)
            appointment_id = db.book_appointment(
                patient_id, service["id"], selected_date.isoformat(), selected_slot
            )
            st.success(
                f"Appointment #{appointment_id} booked for {minutes_to_time(selected_slot)}. "
                "The receptionist dashboard has been updated."
            )
        except ValueError as error:
            st.error(str(error))


def render_dashboard() -> None:
    st.title("Receptionist dashboard")
    selected_date = st.date_input(
        "Schedule date", value=date.today() + timedelta(days=1), key="dashboard_date"
    )
    work_date = selected_date.isoformat()
    schedule = db.get_schedule(work_date)
    violations = validate_schedule(db, work_date)

    total_minutes = sum(row["duration_minutes"] for row in schedule)
    pediatric = sum(row["required_skill"] == "pediatric" for row in schedule)
    columns = st.columns(4)
    columns[0].metric("Appointments", len(schedule))
    columns[1].metric("Pediatric tests", pediatric)
    columns[2].metric("Booked minutes", total_minutes)
    columns[3].metric("Schedule conflicts", len(violations))

    schedule_tab, workload_tab = st.tabs(["Daily schedule", "Staff workload"])
    with schedule_tab:
        st.dataframe(schedule_frame(work_date), use_container_width=True, hide_index=True)
        if violations:
            st.error("; ".join(violations))
        else:
            st.success("All skill, availability, chair and overlap constraints are satisfied.")
    with workload_tab:
        workload = pd.DataFrame(
            [
                {
                    "Technician": person["name"],
                    "Minutes": sum(
                        row["duration_minutes"] for row in schedule
                        if row["technician_id"] == person["id"]
                    ),
                }
                for person in db.list_staff()
            ]
        )
        figure = px.bar(
            workload, x="Technician", y="Minutes", color="Minutes",
            color_continuous_scale=["#dbeafe", "#2563eb"],
        )
        figure.update_layout(coloraxis_showscale=False, height=380)
        st.plotly_chart(figure, use_container_width=True)


def render_proposal(proposal: dict) -> None:
    metrics = proposal["metrics"]
    st.subheader("Repair proposal")
    metric_columns = st.columns(4)
    metric_columns[0].metric("Affected", metrics["before_uncovered"])
    metric_columns[1].metric("Still uncovered", metrics["after_uncovered"])
    metric_columns[2].metric("Time changes", metrics.get("time_changes", 0))
    metric_columns[3].metric("Solver time", f"{proposal['solve_time_ms']} ms")

    if proposal["assignments"]:
        for change in proposal["assignments"]:
            with st.container(border=True):
                st.markdown(f"**{change['patient_name']} — {change['service_name']}**")
                old = (
                    f"{minutes_to_time(change['original_start_minute'])}, "
                    f"{change['original_technician_name']}"
                )
                new = (
                    f"{minutes_to_time(change['new_start_minute'])}, "
                    f"{change['new_technician_name']}"
                )
                st.write(f"Original: {old}  →  Proposed: {new}")
                st.caption(explain_change(change))
    if proposal["unresolved"]:
        st.error(
            "No feasible assignment was found for: "
            + ", ".join(item["patient_name"] for item in proposal["unresolved"])
        )

    with st.expander("Simulated WhatsApp messages", expanded=True):
        work_date = proposal["absence"]["work_date"]
        for change in proposal["assignments"]:
            patient_preview = emergency_schedule_change(
                patient_name=change["patient_name"],
                phone=change["patient_phone"],
                service_name=change["service_name"],
                date_str=work_date,
                old_time=minutes_to_time(change["original_start_minute"]),
                new_time=minutes_to_time(change["new_start_minute"]),
                technician_name=change["new_technician_name"],
                language="English",
            )
            manager_preview = manager_approval_pending(
                manager_name=change["new_technician_name"],
                manager_phone=change["new_technician_phone"],
                change_details=(
                    f"A {change['service_name']} has been assigned at "
                    f"{minutes_to_time(change['new_start_minute'])} due to emergency rescheduling."
                ),
                language="English",
            )
            st.markdown(f"**To Patient ({patient_preview.recipient_phone})**")
            st.markdown(f"> {patient_preview.message_text}")
            st.markdown(f"**To Technician ({manager_preview.recipient_phone})**")
            st.markdown(f"> {manager_preview.message_text}")

    approve, reject = st.columns(2)
    if approve.button(
        "Approve and apply", type="primary", use_container_width=True,
        disabled=bool(proposal["unresolved"]),
    ):
        db.apply_changes(proposal["assignments"])
        st.session_state.pop("proposal", None)
        st.session_state.pop("absence", None)
        st.success("The repaired schedule is live and notification previews are ready.")
        st.rerun()
    if reject.button("Reject proposal", use_container_width=True):
        st.session_state.pop("proposal", None)
        st.info("Proposal rejected. The original schedule was not changed.")
        st.rerun()


def render_emergency() -> None:
    st.title("Emergency schedule repair")
    st.caption("AI understands the absence; OR-Tools makes every scheduling decision.")
    tomorrow = date.today() + timedelta(days=1)
    staff = db.list_staff()
    message = st.text_area(
        "Describe the disruption",
        value="Anjali is sick and unavailable tomorrow from 9 AM to 1 PM.",
        height=90,
    )
    if st.button("Understand absence", type="primary"):
        parsed = parse_absence(message, staff)
        if parsed["valid"]:
            st.session_state["absence"] = parsed
        else:
            st.error("The message could not be validated. Use the manual fallback below.")

    with st.expander("Manual fallback / correction"):
        person_name = st.selectbox("Technician", [person["name"] for person in staff])
        fallback_date = st.date_input("Date", value=tomorrow, key="fallback_date")
        start_time = st.time_input("Unavailable from", value=time(9, 0))
        end_time = st.time_input("Unavailable until", value=time(13, 0))
        if st.button("Use manual absence"):
            person = next(item for item in staff if item["name"] == person_name)
            st.session_state["absence"] = manual_absence(
                person["id"], fallback_date,
                start_time.hour * 60 + start_time.minute,
                end_time.hour * 60 + end_time.minute,
                staff,
            )

    absence = st.session_state.get("absence")
    if absence:
        st.success(
            f"Parsed via {absence['source']}: {absence['staff_name']} on "
            f"{absence['work_date']}, {minutes_to_time(absence['start_minute'])}–"
            f"{minutes_to_time(absence['end_minute'])}."
        )
        if st.button("Generate repair proposal"):
            st.session_state["proposal"] = repair_schedule(db, absence)

    proposal = st.session_state.get("proposal")
    if proposal:
        render_proposal(proposal)


def render_about() -> None:
    st.title("About ClinicFlow AI")
    st.markdown(
        """
        **ClinicFlow AI keeps small diagnostic centres running when staff availability
        changes—protecting patient appointments with explainable, skill-aware schedule repair.**

        - AI parses natural-language absence messages and explains proposed changes.
        - Google OR-Tools enforces skills, availability, working hours and resource constraints.
        - A manager approves every change before the schedule is updated.
        - All demo data is synthetic; the application contains no medical records.
        """
    )
    if st.button("Reset deterministic demo data"):
        db.reset_and_seed()
        st.session_state.clear()
        st.success("Demo data reset.")
        st.rerun()


st.sidebar.title("🧪 ClinicFlow AI")
page = st.sidebar.radio(
    "Navigate", ["Receptionist dashboard", "Patient booking", "Emergency repair", "About"]
)
st.sidebar.caption("Hackathon prototype • Synthetic data only")

if page == "Patient booking":
    render_booking()
elif page == "Emergency repair":
    render_emergency()
elif page == "About":
    render_about()
else:
    render_dashboard()

