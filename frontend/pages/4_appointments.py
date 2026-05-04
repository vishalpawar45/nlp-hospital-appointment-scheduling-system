import streamlit as st
import requests
from datetime import datetime

API_BASE = "http://127.0.0.1:8003"
user_id = st.session_state.get("user_id", "")

st.title(" My Appointments")

if not user_id:
    st.warning("Please login to view appointments")
    st.stop()

# Auto-complete past appointments on page load
try:
    requests.post(f"{API_BASE}/api/v1/appointments/auto-complete", timeout=5)
except:
    pass

# Fetch all appointments
def fetch_appointments():
    try:
        resp = requests.get(f"{API_BASE}/api/v1/appointments/user/{user_id}", timeout=10)
        if resp.status_code == 200:
            return resp.json().get("appointments", [])
    except:
        pass
    return []

appointments = fetch_appointments()

# Split by status
upcoming = [a for a in appointments if a.get("status", "").upper() == "BOOKED"]
completed = [a for a in appointments if a.get("status", "").upper() == "COMPLETED"]
cancelled = [a for a in appointments if a.get("status", "").upper() == "CANCELLED"]

# Tabs
tab1, tab2, tab3 = st.tabs([
    f" Upcoming ({len(upcoming)})",
    f" Completed ({len(completed)})",
    f" Cancelled ({len(cancelled)})"
])

def format_date(date_str):
    try:
        dt = datetime.fromisoformat(date_str)
        return dt.strftime("%d %b %Y at %I:%M %p")
    except:
        return date_str

with tab1:
    if not upcoming:
        st.info("No upcoming appointments")
    for apt in upcoming:
        apt_id = apt.get("appointment_id", "")
        doctor_name = apt.get("doctor_name", apt.get("doctor_id", "Unknown"))
        with st.container(border=True):
            col1, col2 = st.columns([2, 1])
            with col1:
                st.markdown(f"** Date:** {format_date(apt.get('appointment_date',''))}")
                st.markdown(f"** Doctor:** {doctor_name}")
                st.markdown(f"** Reason:** {apt.get('reason_for_visit', 'N/A')}")
                st.markdown(f"**Status:**  BOOKED")
            with col2:
                # Chat button
                if st.button(" Chat", key=f"chat_{apt_id}"):
                    st.session_state["chat_appointment_id"] = apt_id
                    st.session_state["chat_doctor_name"] = doctor_name
                    st.switch_page("pages/5_chat.py")

                # Cancel button
                if st.button(" Cancel", key=f"cancel_{apt_id}"):
                    st.session_state[f"confirm_cancel_{apt_id}"] = True

                # Confirm cancel
                if st.session_state.get(f"confirm_cancel_{apt_id}"):
                    st.warning("Are you sure you want to cancel?")
                    c1, c2 = st.columns(2)
                    with c1:
                        if st.button("Yes, Cancel", key=f"yes_cancel_{apt_id}"):
                            resp = requests.post(
                                f"{API_BASE}/api/v1/appointments/{apt_id}/cancel",
                                json={"user_id": user_id}, timeout=10
                            )
                            if resp.status_code == 200:
                                st.success("Appointment cancelled!")
                                st.session_state.pop(f"confirm_cancel_{apt_id}", None)
                                st.rerun()
                            else:
                                st.error("Failed to cancel")
                    with c2:
                        if st.button("No, Keep", key=f"no_cancel_{apt_id}"):
                            st.session_state.pop(f"confirm_cancel_{apt_id}", None)
                            st.rerun()

                # Reschedule button
                if st.button(" Reschedule", key=f"reschedule_{apt_id}"):
                    st.session_state[f"show_reschedule_{apt_id}"] = True

                # Reschedule slot picker
                if st.session_state.get(f"show_reschedule_{apt_id}"):
                    slot_resp = requests.get(
                        f"{API_BASE}/api/v1/appointments/{apt_id}/slots",
                        timeout=10
                    )
                    if slot_resp.status_code == 200:
                        slots = slot_resp.json().get("slots", [])
                        if slots:
                            slot_options = [f"{s['date']} at {s['start_time']}" for s in slots]
                            selected = st.selectbox("Pick new slot", slot_options, key=f"slot_pick_{apt_id}")
                            idx = slot_options.index(selected)
                            chosen = slots[idx]
                            new_date = f"{chosen['date']}T{chosen['start_time']}:00"
                            if st.button("Confirm Reschedule", key=f"confirm_reschedule_{apt_id}"):
                                rr = requests.post(
                                    f"{API_BASE}/api/v1/appointments/{apt_id}/reschedule",
                                    json={"user_id": user_id, "new_date": new_date},
                                    timeout=10
                                )
                                if rr.status_code == 200:
                                    st.success("Appointment rescheduled!")
                                    st.session_state.pop(f"show_reschedule_{apt_id}", None)
                                    st.rerun()
                                else:
                                    st.error("Reschedule failed")
                        else:
                            st.warning("No available slots for this doctor")
                    else:
                        st.error("Could not fetch slots")

with tab2:
    if not completed:
        st.info("No completed appointments yet")
    for apt in completed:
        with st.container(border=True):
            col1, col2 = st.columns([3, 1])
            with col1:
                st.markdown(f"** Date:** {format_date(apt.get('appointment_date',''))}")
                st.markdown(f"** Doctor:** {apt.get('doctor_name', apt.get('doctor_id','Unknown'))}")
                st.markdown(f"** Reason:** {apt.get('reason_for_visit','N/A')}")
                st.markdown("**Status:**  COMPLETED")

with tab3:
    if not cancelled:
        st.info("No cancelled appointments yet")
    for apt in cancelled:
        with st.container(border=True):
            st.markdown(f"** Date:** {format_date(apt.get('appointment_date',''))}")
            st.markdown(f"** Doctor:** {apt.get('doctor_name', apt.get('doctor_id','Unknown'))}")
            st.markdown(f"** Reason:** {apt.get('reason_for_visit','N/A')}")
            st.markdown("**Status:**  CANCELLED")

st.divider()
if st.button(" Book New Appointment", use_container_width=True):
    st.switch_page("pages/3_doctor_finder.py")
