"""Patient Appointment Management Page for ClinicFlow AI."""

from __future__ import annotations

from datetime import date, timedelta
import streamlit as st

from clinicflow.db import Database
from clinicflow.config import minutes_to_time
from clinicflow.notifications import appointment_cancelled, appointment_confirmation, waitlist_offer

st.set_page_config(page_title="ClinicFlow AI - My Appointments", page_icon="🧪", layout="wide")

# Custom CSS for Premium Design aesthetics
st.markdown(
    """
    <style>
    @import url('https://fonts.googleapis.com/css2?family=Plus+Jakarta+Sans:wght@300;400;500;600;700&display=swap');
    
    html, body, [class*="css"] {
        font-family: 'Plus Jakarta Sans', sans-serif;
    }
    
    .clinic-header {
        background: linear-gradient(135deg, #0d9488 0%, #14b8a6 100%);
        color: white;
        padding: 30px;
        border-radius: 16px;
        margin-bottom: 25px;
        box-shadow: 0 10px 20px rgba(13, 148, 136, 0.15);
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
    
    .appointment-card {
        background: #ffffff;
        border: 1px solid #e2e8f0;
        border-radius: 12px;
        padding: 20px;
        margin-bottom: 15px;
        box-shadow: 0 4px 6px -1px rgba(0, 0, 0, 0.03);
        transition: transform 0.2s, box-shadow 0.2s;
    }
    
    .appointment-card:hover {
        transform: translateY(-2px);
        box-shadow: 0 10px 15px -3px rgba(0, 0, 0, 0.05);
    }
    
    .badge {
        padding: 6px 12px;
        border-radius: 9999px;
        font-size: 0.8rem;
        font-weight: 600;
        display: inline-block;
    }
    
    .badge-scheduled {
        background-color: #dbeafe;
        color: #1e40af;
    }
    
    .badge-cancelled {
        background-color: #fee2e2;
        color: #991b1b;
    }
    
    .badge-completed {
        background-color: #dcfce7;
        color: #166534;
    }
    
    .preview-box {
        background-color: #0f172a;
        color: #e2e8f0;
        font-family: 'Courier New', Courier, monospace;
        padding: 15px;
        border-radius: 8px;
        border-left: 5px solid #0d9488;
        margin-top: 10px;
        font-size: 0.9rem;
        white-space: pre-wrap;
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
        <p>My Appointments — Search, Reschedule, or Cancel Your Blood-Test Bookings</p>
    </div>
    """,
    unsafe_allow_html=True,
)

# Language option for simulated WhatsApp preview
st.sidebar.markdown("### 🌐 Notification Language")
notification_lang = st.sidebar.selectbox(
    "Choose WhatsApp Language",
    ["English", "Hindi", "Telugu"],
    help="Notification previews will be simulated in the selected language.",
)

# Search Box
st.markdown('<div class="card">', unsafe_allow_html=True)
st.subheader("🔍 Search Appointments")
search_query = st.text_input(
    "Enter Phone Number or Booking ID",
    placeholder="e.g., +919000000001 or booking ID like 12",
).strip()
st.markdown("</div>", unsafe_allow_html=True)

# Dialogue for Cancellation confirmation (Modern Streamlit modal dialog)
@st.dialog("Confirm Appointment Cancellation")
def cancel_dialog(app_id: int, patient_name: str, phone: str, service_name: str, service_id: int, start_minute: int, date_str: str, time_str: str):
    st.write(f"Are you sure you want to cancel the **{service_name}** scheduled for **{date_str}** at **{time_str}**?")
    st.warning("⚠️ This action is irreversible, but your slot will be made available to other patients.")
    
    col1, col2 = st.columns(2)
    with col1:
        if st.button("Cancel Appointment", type="primary", use_container_width=True):
            try:
                db.cancel_appointment(app_id)
                st.session_state["cancellation_success"] = {
                    "app_id": app_id,
                    "patient_name": patient_name,
                    "phone": phone,
                    "service_name": service_name,
                    "service_id": service_id,
                    "start_minute": start_minute,
                    "date": date_str,
                    "time": time_str,
                }
                st.rerun()
            except Exception as e:
                st.error(f"Error: {e}")
    with col2:
        if st.button("Keep Appointment", use_container_width=True):
            st.rerun()


# Display Cancellation Success alert & preview if triggered
if "cancellation_success" in st.session_state:
    cancel_info = st.session_state.pop("cancellation_success")
    st.success(f"🎉 Appointment for {cancel_info['patient_name']} has been successfully cancelled!")
    
    # Generate cancellation preview
    preview = appointment_cancelled(
        patient_name=cancel_info["patient_name"],
        phone=cancel_info["phone"],
        service_name=cancel_info["service_name"],
        date_str=cancel_info["date"],
        time_str=cancel_info["time"],
        language=notification_lang,
    )
    
    st.markdown("### 💬 WhatsApp Cancellation Preview")
    st.info(f"Simulating dispatch to: **{preview.recipient_phone}**")
    st.markdown(f'<div class="preview-box">{preview.message_text}</div>', unsafe_allow_html=True)

    # Automatically check for waitlist replacement
    replacement = db.find_waitlist_replacement(
        cancel_info["date"], cancel_info["start_minute"], cancel_info["service_id"]
    )
    if replacement:
        st.session_state["waitlist_offer_info"] = {
            "waitlist_id": replacement["id"],
            "patient_name": replacement["patient_name"],
            "phone": replacement["patient_phone"],
            "service_name": replacement["service_name"],
            "date": cancel_info["date"],
            "time": cancel_info["time"],
            "appointment_id": cancel_info["app_id"],
        }

# Display Rescheduling Success alert & preview if triggered
if "reschedule_success" in st.session_state:
    resched_info = st.session_state.pop("reschedule_success")
    st.success(f"🎉 Appointment successfully rescheduled to {resched_info['time']} on {resched_info['date']}!")
    
    # Generate rescheduling preview
    preview = appointment_confirmation(
        patient_name=resched_info["patient_name"],
        phone=resched_info["phone"],
        service_name=resched_info["service_name"],
        date_str=resched_info["date"],
        time_str=resched_info["time"],
        technician_name=resched_info["technician_name"],
        language=notification_lang,
    )
    
    st.markdown("### 💬 WhatsApp Rescheduling Preview")
    st.info(f"Simulating dispatch to: **{preview.recipient_phone}**")
    st.markdown(f'<div class="preview-box">{preview.message_text}</div>', unsafe_allow_html=True)

# Display Waitlist Offer box if triggered
if "waitlist_offer_info" in st.session_state:
    offer = st.session_state["waitlist_offer_info"]
    st.markdown('<div class="card" style="border-left: 5px solid #eab308; background-color: #fefce8; padding: 20px; border-radius: 12px; margin-bottom: 20px;">', unsafe_allow_html=True)
    st.warning("🔔 Automated Waitlist Match Found!")
    st.markdown(
        f"The system detected a waitlisted patient **{offer['patient_name']}** ({offer['phone']}) "
        f"who requested a **{offer['service_name']}** on **{offer['date']}**."
    )
    
    # Generate preview
    offer_preview = waitlist_offer(
        patient_name=offer["patient_name"],
        phone=offer["phone"],
        service_name=offer["service_name"],
        date_str=offer["date"],
        time_str=offer["time"],
        language=notification_lang,
    )
    
    st.markdown("##### 💬 Multilingual Waitlist Offer Preview")
    st.markdown(f'<div class="preview-box" style="border-left-color: #eab308;">{offer_preview.message_text}</div>', unsafe_allow_html=True)
    
    col_acc1, col_acc2 = st.columns([1, 4])
    with col_acc1:
        if st.button("Simulate Patient Acceptance", type="primary", key="accept_waitlist_btn"):
            try:
                db.accept_waitlist_offer(offer["waitlist_id"], offer["appointment_id"])
                st.session_state["waitlist_accepted_success"] = {
                    "patient_name": offer["patient_name"],
                    "service_name": offer["service_name"],
                    "date": offer["date"],
                    "time": offer["time"],
                }
                st.session_state.pop("waitlist_offer_info", None)
                st.rerun()
            except Exception as e:
                st.error(f"Error reassigning slot: {e}")
    with col_acc2:
        if st.button("Reject / Keep Pending", key="reject_waitlist_btn"):
            st.session_state.pop("waitlist_offer_info", None)
            st.rerun()
    st.markdown("</div>", unsafe_allow_html=True)

if "waitlist_accepted_success" in st.session_state:
    acc_info = st.session_state.pop("waitlist_accepted_success")
    st.success(
        f"🎉 Waitlist slot accepted! **{acc_info['patient_name']}** has been automatically reassigned to the "
        f"**{acc_info['service_name']}** slot on **{acc_info['date']}** at **{acc_info['time']}**."
    )


if search_query:
    appointments = db.get_patient_appointments(search_query)
    
    if appointments:
        st.subheader(f"Results for '{search_query}' ({len(appointments)} bookings)")
        
        for app in appointments:
            status = app["status"].lower()
            badge_class = "badge-scheduled"
            if status == "cancelled":
                badge_class = "badge-cancelled"
            elif status == "completed":
                badge_class = "badge-completed"
                
            formatted_date = date.fromisoformat(app["work_date"]).strftime('%B %d, %Y')
            formatted_time = minutes_to_time(app["start_minute"])
            
            # Card styling
            st.markdown(
                f"""
                <div class="appointment-card">
                    <div style="display:flex; justify-content:space-between; align-items:center; flex-wrap:wrap;">
                        <span style="font-weight:700; font-size:1.2rem; color:#0f172a;">{app['service_name']}</span>
                        <span class="badge {badge_class}">{app['status'].upper()}</span>
                    </div>
                    <div style="margin-top:12px; color:#334155; font-size:0.95rem;">
                        <p style="margin: 3px 0;">📅 <b>Date:</b> {formatted_date} &nbsp;&nbsp;|&nbsp;&nbsp; ⏰ <b>Time:</b> {formatted_time}</p>
                        <p style="margin: 3px 0;">🧑‍🔬 <b>Technician:</b> {app['technician_name']} &nbsp;&nbsp;|&nbsp;&nbsp; 🪑 <b>Chair:</b> {app['resource_name']}</p>
                        <p style="margin: 3px 0;">🆔 <b>Booking ID:</b> cf_{app['id']} &nbsp;&nbsp;|&nbsp;&nbsp; 📱 <b>Patient:</b> {app['patient_name']} ({app['patient_phone']})</p>
                    </div>
                </div>
                """,
                unsafe_allow_html=True,
            )
            
            # Action Buttons - show cancel/reschedule only for scheduled appointments
            if status == "scheduled":
                col_btn1, col_btn2 = st.columns([1, 4])
                
                with col_btn1:
                    if st.button("Cancel Booking", key=f"cancel_{app['id']}", type="secondary"):
                        cancel_dialog(
                            app_id=app["id"],
                            patient_name=app["patient_name"],
                            phone=app["patient_phone"],
                            service_name=app["service_name"],
                            service_id=app["service_id"],
                            start_minute=app["start_minute"],
                            date_str=app["work_date"],
                            time_str=formatted_time,
                        )
                        
                with col_btn2:
                    reschedule_key = f"resched_btn_{app['id']}"
                    if st.session_state.get("rescheduling_id") == app["id"]:
                        if st.button("Close Reschedule Panel", key=f"close_{app['id']}"):
                            st.session_state.pop("rescheduling_id", None)
                            st.rerun()
                    else:
                        if st.button("Reschedule Booking", key=reschedule_key):
                            st.session_state["rescheduling_id"] = app["id"]
                            st.rerun()
                
                # Render inline rescheduling panel if active for this booking
                if st.session_state.get("rescheduling_id") == app["id"]:
                    st.markdown("---")
                    st.markdown("#### 🔄 Reschedule Details")
                    
                    # Columns for inputs
                    resched_col1, resched_col2 = st.columns(2)
                    
                    with resched_col1:
                        new_date = st.date_input(
                            "Select New Date",
                            value=date.fromisoformat(app["work_date"]),
                            min_value=date.today(),
                            max_value=date.today() + timedelta(days=14),
                            key=f"date_input_{app['id']}",
                        )
                        
                    with resched_col2:
                        # Load slots for the selected service on the selected date
                        slots = db.available_slots(new_date.isoformat(), app["service_id"])
                        if slots:
                            new_slot = st.selectbox(
                                "Select New Time Slot",
                                slots,
                                format_func=minutes_to_time,
                                key=f"slot_input_{app['id']}",
                            )
                            slots_available = True
                        else:
                            st.warning("⚠️ No slots are available on this date. Please choose a different date.")
                            new_slot = None
                            slots_available = False
                            
                    if slots_available and new_slot is not None:
                        if st.button("Confirm Rescheduling", type="primary", key=f"confirm_{app['id']}", use_container_width=True):
                            try:
                                # Call database rescheduling backend function
                                db.reschedule_appointment(app["id"], new_date.isoformat(), new_slot)
                                
                                # Fetch updated details
                                updated_apps = db.get_patient_appointments(app["patient_phone"])
                                updated_app = next((a for a in updated_apps if a["id"] == app["id"]), None)
                                tech_name = updated_app["technician_name"] if updated_app else "Assigned Lab Specialist"
                                
                                st.session_state["reschedule_success"] = {
                                    "patient_name": app["patient_name"],
                                    "phone": app["patient_phone"],
                                    "service_name": app["service_name"],
                                    "date": new_date.isoformat(),
                                    "time": minutes_to_time(new_slot),
                                    "technician_name": tech_name,
                                }
                                st.session_state.pop("rescheduling_id", None)
                                st.rerun()
                            except ValueError as error:
                                st.error(f"❌ Rescheduling failed: {str(error)}")
                    st.markdown("---")
            else:
                # Disabled information block for history
                st.caption("This appointment is not active (cancelled or completed). History record only.")
    else:
        st.info("ℹ️ No appointments found. Try searching with a different phone number or Booking ID.")
elif search_query == "":
    st.info("💡 Enter your phone number or booking ID to retrieve, cancel, or reschedule appointments.")
