"""
Page 3: Doctor Finder
Find nearby doctors, view availability, and book appointments
"""
import streamlit as st
import requests
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from login_utils import require_login

st.set_page_config(page_title="Find Doctor", layout="wide")
require_login("Find Doctor")

API_BASE = "http://127.0.0.1:8003"

# Auto-load doctor from AI Assistant recommendation
preselected = st.session_state.get("preselected_doctor", None)
preselected_id = st.session_state.get("preselected_doctor_id", "")
preselected_spec = st.session_state.get("preselected_specialization", "")

if preselected and preselected_id:
    st.success(f" Opening booking for **{preselected['name']}** recommended by AI Assistant")
    # Auto-populate specialization search
    if "doctors" not in st.session_state or not st.session_state.get("doctors"):
        try:
            resp = requests.get(f"{API_BASE}/api/v1/doctors/search",
                params={"specialization": preselected_spec, "latitude": 18.5204, "longitude": 73.8567})
            if resp.status_code == 200:
                st.session_state["doctors"] = resp.json().get("doctors", [])
        except:
            pass
    # Auto-expand slots for the preselected doctor
    st.session_state[f"show_slots_{preselected_id}"] = True
    # Clear preselected after loading so it doesn't persist
    st.session_state.pop("preselected_doctor", None)
    st.session_state.pop("preselected_doctor_id", None)

st.title(" Find a Doctor")

# Initialize session state for doctors list
if "doctors" not in st.session_state:
    st.session_state["doctors"] = []

# ============== SEARCH FORM ==============
st.subheader("Search for Doctors")

col1, col2, col3, col4 = st.columns(4)

with col1:
    specialization = st.text_input(
        "Specialization:",
        value="",
        placeholder="e.g., General Physician",
        key="search_specialization"
    )

with col2:
    latitude = st.number_input(
        "Latitude:",
        format="%.4f",
        value=19.0760,
        key="search_latitude"
    )

with col3:
    longitude = st.number_input(
        "Longitude:",
        format="%.4f",
        value=72.8777,
        key="search_longitude"
    )

with col4:
    distance = st.slider(
        "Max Distance (km):",
        min_value=1,
        max_value=100,
        value=25,
        key="search_distance"
    )

# Search button
if st.button(" Search Doctors", type="primary", use_container_width=True, key="search_btn"):
    if not specialization.strip():
        st.error("Please enter a specialization")
    else:
        with st.spinner("Searching for doctors..."):
            try:
                response = requests.get(
                    "http://127.0.0.1:8003/api/v1/doctors/search",
                    params={
                        "specialization": specialization,
                        "latitude": latitude,
                        "longitude": longitude,
                        "max_distance_km": distance
                    },
                    timeout=30
                )
                
                if response.status_code == 200:
                    data = response.json()
                    st.session_state["doctors"] = data.get("doctors", [])
                    if st.session_state["doctors"]:
                        st.success(f"Found {len(st.session_state['doctors'])} doctor(s)")
                    else:
                        st.info("No doctors found. Try different filters.")
                else:
                    st.error(f"Error: {response.status_code}")
            except Exception as e:
                st.error(f"Error: {str(e)}")

st.divider()

# ============== DISPLAY DOCTORS ==============
st.subheader("Results")

if not st.session_state.get("doctors"):
    st.info("Search for doctors to get started")
else:
    for doctor in st.session_state["doctors"]:
        doctor_id = doctor.get("doctor_id")
        
        with st.container(border=True):
            # Doctor info columns
            col1, col2, col3 = st.columns([2, 1, 1])
            
            with col1:
                st.subheader(doctor.get("name", "Unknown"))
                st.write(f"**Specialization:** {doctor.get('specialization', 'N/A')}")
                st.write(f"**Experience:** {doctor.get('experience_years', 0)} years")
                st.write(f"**Consultation Fee:** ₹{doctor.get('consultation_fee', 0)}")
            
            with col2:
                rating = doctor.get("rating", 0)
                st.metric("Rating", f"{rating:.1f}/5.0")
            
            with col3:
                # View Slots button with toggle
                if st.button(
                    " View Slots",
                    key=f"view_{doctor_id}",
                    use_container_width=True
                ):
                    st.session_state[f"show_slots_{doctor_id}"] = not st.session_state.get(
                        f"show_slots_{doctor_id}", False
                    )
            
            # ============== SLOTS SECTION ==============
            if st.session_state.get(f"show_slots_{doctor_id}", False):
                st.markdown("---")
                st.markdown("**Available Slots:**")
                
                try:
                    # Fetch availability
                    resp = requests.get(
                        f"http://127.0.0.1:8003/api/v1/doctors/{doctor_id}/availability",
                        timeout=10
                    )
                    
                    if resp.status_code == 200:
                        slots_data = resp.json().get("available_slots", [])
                        available_slots = [s for s in slots_data if s.get("is_available", False)]
                        
                        if not available_slots:
                            st.info("No available slots")
                        else:
                            # Display each slot as a button
                            for i, slot in enumerate(available_slots):
                                slot_label = f"{slot['date']} · {slot['start_time']} – {slot['end_time']}"
                                if st.button(
                                    slot_label,
                                    key=f"slot_{doctor_id}_{i}",
                                    use_container_width=True
                                ):
                                    # Store selected slot
                                    st.session_state[f"selected_slot_{doctor_id}"] = slot
                    else:
                        st.error(f"Error fetching availability: {resp.status_code}")
                
                except Exception as e:
                    st.error(f"Error: {str(e)}")
                
                # ============== BOOKING SECTION ==============
                selected_slot = st.session_state.get(f"selected_slot_{doctor_id}")
                if selected_slot:
                    st.markdown("---")
                    st.markdown(
                        f"**Selected:** {selected_slot['date']} · {selected_slot['start_time']}"
                    )
                    
                    reason = st.text_area(
                        "Reason for visit:",
                        key=f"reason_{doctor_id}",
                        placeholder="Describe your symptoms or reason for visit"
                    )
                    
                    if st.button(
                        "Confirm Booking",
                        key=f"confirm_{doctor_id}",
                        type="primary",
                        use_container_width=True
                    ):
                        # Prepare booking payload
                        user_id = st.session_state.get("user_id", "guest-user")
                        appointment_date_iso = f"{selected_slot['date']}T{selected_slot['start_time']}:00"
                        
                        payload = {
                            "user_id": user_id,
                            "doctor_id": doctor_id,
                            "appointment_date": appointment_date_iso,
                            "reason_for_visit": reason
                        }
                        
                        try:
                            post_resp = requests.post(
                                "http://127.0.0.1:8003/api/v1/appointments/book",
                                json=payload,
                                timeout=15
                            )
                            
                            if post_resp.status_code == 200:
                                data = post_resp.json()
                                appointment_id = data.get("appointment_id")
                                st.success(f" Booked! Appointment ID: {appointment_id}")
                                
                                # Clear selections
                                st.session_state[f"selected_slot_{doctor_id}"] = None
                                st.session_state[f"show_slots_{doctor_id}"] = False
                            else:
                                st.error(f"Booking failed: {post_resp.text}")
                        
                        except Exception as e:
                            st.error(f"Booking error: {str(e)}")
