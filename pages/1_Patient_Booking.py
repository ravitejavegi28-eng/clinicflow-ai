"""Patient Booking page for ClinicFlow AI."""

from __future__ import annotations

import re
from datetime import date, timedelta
import streamlit as st

from clinicflow.db import Database
from clinicflow.config import minutes_to_time
from clinicflow.notifications import appointment_confirmation, waitlist_offer

st.set_page_config(page_title="ClinicFlow AI - Patient Booking", page_icon="🧪", layout="wide")

# Custom CSS for Premium Design aesthetics
st.markdown(
    """
    <style>
    @import url('https://fonts.googleapis.com/css2?family=Plus+Jakarta+Sans:wght@300;400;500;600;700&display=swap');
    
    html, body, [class*="css"] {
        font-family: 'Plus Jakarta Sans', sans-serif;
    }
    
    .clinic-header {
        background: linear-gradient(135deg, #1e3a8a 0%, #3b82f6 100%);
        color: white;
        padding: 30px;
        border-radius: 16px;
        margin-bottom: 25px;
        box-shadow: 0 10px 20px rgba(30, 58, 138, 0.15);
    }
    
    .clinic-header h1 {
        margin: 0;
        font-weight: 700;
        font-size: 2.2rem;
        color: #ffffff !important;
    }
    
    .clinic-header p {
        margin: 5px 0 0 0;
        font-size: 1.1rem;
        opacity: 0.9;
    }
    
    .card {
        background: #ffffff;
        border: 1px solid #e2e8f0;
        border-radius: 16px;
        padding: 25px;
        box-shadow: 0 4px 6px -1px rgba(0, 0, 0, 0.05), 0 2px 4px -1px rgba(0, 0, 0, 0.02);
        margin-bottom: 20px;
    }
    
    .success-card {
        background: linear-gradient(135deg, #f0fdf4 0%, #dcfce7 100%);
        border: 1px solid #bbf7d0;
        border-radius: 12px;
        padding: 20px;
        margin-top: 15px;
        box-shadow: 0 4px 12px rgba(22, 163, 74, 0.05);
    }
    
    .preview-box {
        background-color: #0f172a;
        color: #e2e8f0;
        font-family: 'Courier New', Courier, monospace;
        padding: 18px;
        border-radius: 8px;
        border-left: 5px solid #3b82f6;
        margin-top: 12px;
        font-size: 0.95rem;
        white-space: pre-wrap;
        line-height: 1.5;
    }
    </style>
    """,
    unsafe_allow_html=True,
)


@st.cache_resource
def get_database() -> Database:
    """Initialize and retrieve the shared Database instance."""
    database = Database()
    database.ensure_seeded()
    return database


db = get_database()

# Header Section
st.markdown(
    """
    <div class="clinic-header">
        <h1>🧪 ClinicFlow AI</h1>
        <p>Patient Booking Portal — Seamless Appointment Scheduling & Waitlist Management</p>
    </div>
    """,
    unsafe_allow_html=True,
)

# Patient Booking Form
st.markdown('<div class="card">', unsafe_allow_html=True)
st.subheader("Book an Appointment")

# Load Services from Database
services = db.list_services()
service_lookup = {item["name"]: item for item in services}

# Inputs
col1, col2 = st.columns(2)

with col1:
    patient_name = st.text_input("Patient Full Name", placeholder="e.g., Aarav Sharma")
    phone_number = st.text_input("Phone Number", placeholder="e.g., +919000000001")
    selected_service_name = st.selectbox("Select Blood Test", list(service_lookup.keys()))

with col2:
    selected_date = st.date_input(
        "Appointment Date",
        value=date.today() + timedelta(days=1),
        min_value=date.today(),
        max_value=date.today() + timedelta(days=14),
    )
    
    service = service_lookup[selected_service_name]
    slots = db.available_slots(selected_date.isoformat(), service["id"])
    
    if slots:
        selected_slot = st.selectbox(
            "Select Available Time Slot",
            slots,
            format_func=minutes_to_time,
            help="Only slots with qualified technicians and empty chairs are displayed.",
        )
        has_slots = True
    else:
        st.warning("⚠️ No appointments are available for this test on the selected date.")
        selected_slot = None
        has_slots = False

st.markdown("</div>", unsafe_allow_html=True)

# Language option for simulated WhatsApp preview
st.sidebar.markdown("### 🌐 Notification Language")
notification_lang = st.sidebar.selectbox(
    "Choose WhatsApp Language",
    ["English", "Hindi", "Telugu"],
    help="Notification previews will be simulated in the selected language.",
)

# Booking Actions
if has_slots:
    if st.button("Book Appointment", type="primary", use_container_width=True):
        # Validation checks
        phone_cleaned = phone_number.strip()
        name_cleaned = patient_name.strip()
        
        if not name_cleaned:
            st.error("❌ Patient Name is required.")
        elif not phone_cleaned:
            st.error("❌ Phone Number is required.")
        elif not re.match(r"^\+?1?\d{9,15}$", phone_cleaned):
            st.error("❌ Invalid Phone Number format. Please enter a valid number (e.g., +919000000001).")
        else:
            with st.spinner("Assigning technician and collection chair..."):
                try:
                    # Proceed with booking
                    patient_id = db.create_or_get_patient(name_cleaned, phone_cleaned)
                    appointment_id = db.book_appointment(
                        patient_id, service["id"], selected_date.isoformat(), selected_slot
                    )
                    
                    st.balloons()
                    st.success("🎉 Appointment successfully booked!")
                    
                    # Fetch booked appointment details to display the correct technician
                    booked_apps = db.get_patient_appointments(phone_cleaned)
                    matched_app = next((a for a in booked_apps if a["id"] == appointment_id), None)
                    technician_name = matched_app["technician_name"] if matched_app else "Assigned Lab Specialist"
                    
                    # Show Booking Details
                    st.markdown(
                        f"""
                        <div class="success-card">
                            <h4>📋 Booking Confirmation Details</h4>
                            <p><b>Appointment ID:</b> cf_{appointment_id}</p>
                            <p><b>Patient:</b> {name_cleaned}</p>
                            <p><b>Test:</b> {selected_service_name}</p>
                            <p><b>Date:</b> {selected_date.strftime('%B %d, %Y')}</p>
                            <p><b>Time:</b> {minutes_to_time(selected_slot)}</p>
                            <p><b>Lab Technician:</b> {technician_name}</p>
                        </div>
                        """,
                        unsafe_allow_html=True,
                    )
                    
                    # Generate notification preview
                    preview = appointment_confirmation(
                        patient_name=name_cleaned,
                        phone=phone_cleaned,
                        service_name=selected_service_name,
                        date_str=selected_date.isoformat(),
                        time_str=minutes_to_time(selected_slot),
                        technician_name=technician_name,
                        language=notification_lang,
                    )
                    
                    st.markdown("### 💬 WhatsApp Notification Preview")
                    st.info(f"Simulating dispatch to: **{preview.recipient_phone}**")
                    st.markdown(f'<div class="preview-box">{preview.message_text}</div>', unsafe_allow_html=True)
                    
                except ValueError as error:
                    st.error(f"❌ booking validation error: {str(error)}")
else:
    # Waitlist Flow
    st.info("💡 You can join the waitlist for this date. We will notify you if a slot opens up due to cancellation.")
    if st.button("Join Waitlist", type="secondary", use_container_width=True):
        phone_cleaned = phone_number.strip()
        name_cleaned = patient_name.strip()
        
        if not name_cleaned:
            st.error("❌ Patient Name is required to join the waitlist.")
        elif not phone_cleaned:
            st.error("❌ Phone Number is required to join the waitlist.")
        elif not re.match(r"^\+?1?\d{9,15}$", phone_cleaned):
            st.error("❌ Invalid Phone Number format. Please enter a valid number (e.g., +919000000001).")
        else:
            with st.spinner("Registering on waitlist..."):
                try:
                    patient_id = db.create_or_get_patient(name_cleaned, phone_cleaned)
                    waitlist_id = db.join_waitlist(patient_id, service["id"], selected_date.isoformat())
                    
                    st.success("✅ You have successfully joined the waitlist.")
                    st.markdown(
                        f"""
                        <div class="success-card" style="background: linear-gradient(135deg, #eff6ff 0%, #dbeafe 100%); border-color: #bfdbfe;">
                            <h4>📋 Waitlist Registration Details</h4>
                            <p><b>Waitlist ID:</b> wl_{waitlist_id}</p>
                            <p><b>Patient:</b> {name_cleaned}</p>
                            <p><b>Preferred Date:</b> {selected_date.strftime('%B %d, %Y')}</p>
                            <p><b>Test:</b> {selected_service_name}</p>
                        </div>
                        """,
                        unsafe_allow_html=True,
                    )
                    
                    # Generate notification preview
                    preview = waitlist_offer(
                        patient_name=name_cleaned,
                        phone=phone_cleaned,
                        service_name=selected_service_name,
                        date_str=selected_date.isoformat(),
                        time_str="[TBD: Opened Slot Time]",
                        language=notification_lang,
                    )
                    
                    st.markdown("### 💬 WhatsApp Notification Preview")
                    st.info(f"Simulating dispatch to: **{preview.recipient_phone}**")
                    st.markdown(f'<div class="preview-box">{preview.message_text}</div>', unsafe_allow_html=True)
                    
                except Exception as error:
                    st.error(f"❌ An error occurred while joining the waitlist: {str(error)}")
