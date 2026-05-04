"""
Enhanced Streamlit UI for AI Healthcare Assistant
Multi-page application with symptom analysis, doctor finder, appointments, and chat
"""
import streamlit as st
import requests
import json
from datetime import datetime, timedelta
from typing import Optional
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from backend.services.translation import LocalizationManager, get_translation_service
from login_utils import initialize_session_state, auth_widget, clear_session

# Page Configuration
st.set_page_config(
    page_title="AI Healthcare Assistant",
    page_icon=None,
    layout="wide",
    initial_sidebar_state="expanded"
)

# Initialize session state
initialize_session_state()

# API Configuration
API_BASE_URL = "http://127.0.0.1:8003/api/v1"
TRANSLATION_SERVICE = get_translation_service()


def get_localized_text(key: str) -> str:
    """Get localized UI text"""
    return LocalizationManager.get_localized_string(key, st.session_state.language)


# ============== SIDEBAR ==============

with st.sidebar:
    st.markdown("<div style='font-size: 2.2rem; line-height: 1; margin-bottom: 0.25rem;'></div>", unsafe_allow_html=True)
    st.title("AI Healthcare Assistant")
    
    # Language Selection
    st.subheader(" Settings")
    lang_code_map = {"EN (English)": "EN", "HI (हिंदी)": "HI", "MR (मराठी)": "MR"}
    reverse_lang_map = {v: k for k, v in lang_code_map.items()}
    current_language_option = reverse_lang_map.get(st.session_state.language, "EN (English)")

    language = st.selectbox(
        " Language / भाषा / भाषा",
        options=["EN (English)", "HI (हिंदी)", "MR (मराठी)"],
        index=["EN (English)", "HI (हिंदी)", "MR (मराठी)"].index(current_language_option)
    )

    st.session_state.language = lang_code_map.get(language, "EN")
    
    # User Info / Auth
    st.divider()
    st.subheader(" Profile")
    if not st.session_state.get("is_logged_in"):
        auth_widget(location="sidebar")
    else:
        # Show welcome card and appointment count
        st.write(f"**{get_localized_text('welcome')}, {st.session_state.get('user_name','Patient')}**")
        uid = st.session_state.get("user_id")
        if uid:
            api_base = st.session_state.get("api_url", API_BASE_URL)
            appt_count = 0
            try:
                # Fetch all appointments for the user
                r = requests.get(f"{api_base}/appointments/user/{uid}", timeout=6)
                if r.status_code == 200:
                    response = r.json()
                    appts = response.get("appointments", []) if isinstance(response, dict) else response
                    # Count only BOOKED (upcoming) appointments
                    appt_count = sum(1 for apt in appts if apt.get("status") == "BOOKED")
                else:
                    # Fallback to alternative endpoint
                    r2 = requests.get(f"{api_base}/users/{uid}/appointments", timeout=6)
                    if r2.status_code == 200:
                        response = r2.json()
                        appts = response.get("appointments", []) if isinstance(response, dict) else response
                        appt_count = sum(1 for apt in appts if apt.get("status") == "BOOKED")
            except Exception as e:
                print(f"Error fetching appointments: {e}")
                appt_count = 0

            st.write(f"Upcoming appointments: {appt_count}")

        if st.button(" Logout"):
            clear_session()
            st.experimental_rerun()
    
    st.divider()
    
    # Medical Disclaimer
    with st.expander(" Medical Disclaimer"):
        st.warning(LocalizationManager.get_localized_string("medical_disclaimer", st.session_state.language))


# ============== MAIN CONTENT ==============

# Navigation
page = st.navigation([
    st.Page("pages/1_home.py", title=" Home"),
    st.Page("pages/2_symptom_checker.py", title=" Symptom Checker"),
    st.Page("pages/3_doctor_finder.py", title=" Find Doctor"),
    st.Page("pages/4_appointments.py", title=" My Appointments"),
        st.Page("pages/5_chat.py", title=" Chat with Doctor"),
        st.Page("pages/6_ai_assistant.py", title=" AI Assistant"),
])

page.run()
