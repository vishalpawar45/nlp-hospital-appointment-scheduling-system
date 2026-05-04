"""
Page 2: Diagnosis
Show AI diagnosis results and specialist suggestions
"""
import streamlit as st
import requests
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from login_utils import require_login

st.set_page_config(page_title="AI Diagnosis", layout="wide")

require_login("AI Diagnosis")

st.title("🩺 AI Diagnosis")

session_id = st.session_state.get("analysis_session_id")
if not session_id:
    st.info("Run symptom analysis first to generate a diagnosis.")
    if st.button("Go to Symptom Checker"):
        st.switch_page("pages/2_symptom_checker.py")
    st.stop()

api_url = st.session_state.get("api_url", "http://127.0.0.1:8003/api/v1")

with st.spinner("Loading diagnosis..."):
    try:
        response = requests.post(
            f"{api_url}/diagnosis/predict",
            params={
                "session_id": session_id,
                "user_id": st.session_state.user_id,
                "language": st.session_state.language,
            },
            timeout=30,
        )
        if response.status_code != 200:
            st.error(response.json().get("detail", "Failed to load diagnosis"))
            st.stop()

        data = response.json()
    except Exception as e:
        st.error(f"Error loading diagnosis: {str(e)}")
        st.stop()

st.success("Diagnosis generated successfully")

col1, col2 = st.columns(2)
with col1:
    st.subheader("Top Predictions")
    for disease in data.get("diseases", []):
        with st.container(border=True):
            st.write(f"**{disease.get('name', '')}**")
            st.write(f"Confidence: {disease.get('confidence', 0) * 100:.0f}%")
            st.write(disease.get("description", ""))
            tests = disease.get("recommended_tests", [])
            if tests:
                st.write("Recommended tests:")
                for test in tests:
                    st.write(f"- {test}")

with col2:
    st.subheader("Recommended Specialists")
    specialists = data.get("specialist_recommendations", [])
    for specialist in specialists:
        st.write(f"- {specialist}")

st.divider()
st.subheader("Next Step")

specialist_map = {
    "General Physician": "General Physician",
    "Internal Medicine": "Internal Medicine",
    "Infectious Disease Specialist": "Infectious",
    "Cardiologist": "Cardiologist",
    "Dermatologist": "Dermatologist",
}

primary_specialist = specialists[0] if specialists else "General Physician"
selected_specialization = st.selectbox(
    "Choose specialist to search",
    options=list(specialist_map.keys()),
    index=list(specialist_map.keys()).index(primary_specialist) if primary_specialist in specialist_map else 0,
)

if st.button("Search Doctors", type="primary"):
    st.session_state.preferred_specialization = specialist_map[selected_specialization]
    st.switch_page("pages/3_doctor_finder.py")
