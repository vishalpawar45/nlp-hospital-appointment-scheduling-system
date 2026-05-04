"""
Page 4: Appointment Booking
Select a doctor, choose an available slot, and book the appointment
"""
import streamlit as st
import requests
from datetime import datetime
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from login_utils import require_login

st.set_page_config(page_title="Book Appointment", layout="wide")
require_login("Book Appointment")

st.title("📅 Book Appointment")

api_url = st.session_state.get("api_url", "http://127.0.0.1:8003/api/v1")
selected_doctor = st.session_state.get("selected_doctor")

if not selected_doctor:
    st.info("Select a doctor first from the Doctor Finder page.")
    if st.button("Go to Doctor Finder"):
        st.switch_page("pages/3_doctor_finder.py")
    st.stop()

st.subheader(f"Dr. {selected_doctor.get('name', 'Unknown')}")
st.write(f"**Specialization:** {selected_doctor.get('specialization', '')}")
st.write(f"**Rating:** {selected_doctor.get('rating', 0):.1f}/5.0")
st.write(f"**Fee:** ₹{selected_doctor.get('consultation_fee', 0)}")

slots = [slot for slot in selected_doctor.get("availability_slots", []) if slot.get("is_available", False)]
if not slots:
    st.warning("No available slots for this doctor.")
    st.stop()

slot_labels = [f"{slot.get('date')} {slot.get('start_time')} - {slot.get('end_time')}" for slot in slots]
chosen_label = st.selectbox("Choose an available slot", options=slot_labels)
chosen_slot = slots[slot_labels.index(chosen_label)]

reason = st.text_input("Reason for visit", value="General checkup")
symptoms_text = st.text_input("Symptoms", value=", ".join(sym.get("name", "") for sym in st.session_state.get("symptoms", [])) or "fever")

if st.button("✅ Confirm Booking", type="primary"):
    try:
        appointment_date = datetime.strptime(
            f"{chosen_slot.get('date')} {chosen_slot.get('start_time')}",
            "%Y-%m-%d %H:%M"
        )
        response = requests.post(
            f"{api_url}/appointments/book",
            json={
                "user_id": st.session_state.user_id,
                "doctor_id": selected_doctor.get("doctor_id"),
                "appointment_date": appointment_date.isoformat(),
                "reason_for_visit": reason,
                "symptoms": [s.strip() for s in symptoms_text.split(",") if s.strip()],
                "predicted_diagnoses": []
            },
            timeout=30
        )

        if response.status_code == 200:
            data = response.json()
            st.session_state.appointment_id = data.get("appointment_id")
            st.success(f"Appointment booked successfully. ID: {st.session_state.appointment_id}")
            st.button("Go to My Appointments", on_click=lambda: st.switch_page("pages/4_appointments.py"))
        else:
            st.error(response.json().get("detail", "Failed to book appointment"))
    except Exception as e:
        st.error(f"Booking failed: {str(e)}")

st.divider()
if st.button("Back to Doctor Finder"):
    st.switch_page("pages/3_doctor_finder.py")
