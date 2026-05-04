"""
Page 2: Symptom Checker
AI-powered symptom analysis with natural language input
"""
import streamlit as st
import requests
import json
from datetime import datetime
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from login_utils import require_login, initialize_session_state

st.set_page_config(page_title="Symptom Checker", layout="wide")

# Require login with form
require_login("Symptom Checker")

st.title(" Symptom Checker")

st.write("Describe your symptoms in detail and let AI analyze them.")

# Input Section
col1, col2 = st.columns([3, 1])

with col1:
    symptom_input = st.text_area(
        "Describe your symptoms:",
        placeholder="Example: I have been experiencing a high fever (39.5°C) for 2 days, along with severe headache and body aches. I also have a dry cough...",
        height=150,
        label_visibility="collapsed"
    )

with col2:
    input_language = st.selectbox(
        "Language:",
        options=["EN", "HI", "MR"],
        index=["EN", "HI", "MR"].index(st.session_state.language)
    )
    st.session_state.language = input_language

if st.button(" Analyze Symptoms", type="primary", use_container_width=True):
    if not symptom_input.strip():
        st.error("Please describe your symptoms")
    else:
        with st.spinner("Analyzing your symptoms..."):
            try:
                # Call API
                response = requests.post(
                    f"{st.session_state.get('api_url', 'http://127.0.0.1:8003/api/v1')}/symptoms/analyze",
                    json={
                        "patient_description": symptom_input,
                        "language": input_language,
                        "user_id": st.session_state.user_id
                    },
                    timeout=30
                )
                
                if response.status_code == 200:
                    data = response.json()
                    st.session_state.symptoms = data.get("symptoms", [])
                    st.session_state.analysis_session_id = data.get("session_id")
                    st.success(" Symptoms analyzed successfully!")
                    
                    # Custom CSS for the results
                    st.markdown("""
                    <style>
                    .metric-box {
                        background: #1e2a3a;
                        padding: 20px;
                        border-radius: 10px;
                        text-align: center;
                        border: 1px solid #2d4a6a;
                    }
                    .metric-value {
                        font-size: 28px;
                        font-weight: 700;
                        color: #e0e0e0;
                    }
                    .metric-label {
                        font-size: 14px;
                        color: #8899ac;
                        margin-top: 5px;
                    }
                    .section-header {
                        font-size: 20px;
                        font-weight: 600;
                        color: #e0e0e0;
                        margin: 20px 0 10px 0;
                    }
                    </style>
                    """, unsafe_allow_html=True)

                    st.divider()
                    st.subheader(" Analysis Results")

                    # Fix 5 — Metric boxes at top
                    col1, col2, col3 = st.columns(3)
                    with col1:
                        st.markdown(f"""
                        <div class="metric-box">
                            <div class="metric-value">{data.get('symptom_count', 0)}</div>
                            <div class="metric-label">Symptoms Found</div>
                        </div>""", unsafe_allow_html=True)
                    with col2:
                        conf = data.get('confidence', 0)
                        conf_color = "#f44336" if conf > 75 else "#FF9800" if conf > 40 else "#4CAF50"
                        st.markdown(f"""
                        <div class="metric-box">
                            <div class="metric-value" style="color:{conf_color}">{conf}%</div>
                            <div class="metric-label">Analysis Confidence</div>
                        </div>""", unsafe_allow_html=True)
                    with col3:
                        urg = data.get('urgency_level', 'normal').upper()
                        urg_color = "#f44336" if urg == "EMERGENCY" else "#FF9800" if urg == "URGENT" else "#4CAF50"
                        st.markdown(f"""
                        <div class="metric-box">
                            <div class="metric-value" style="color:{urg_color}">{urg}</div>
                            <div class="metric-label">Urgency Level</div>
                        </div>""", unsafe_allow_html=True)

                    # Fix 2 — Urgency level display
                    urgency = data.get("urgency_level", "normal").lower()
                    is_emergency = data.get("is_emergency", False)

                    if urgency == "emergency" or is_emergency:
                        st.markdown("""
                        <div style="background:#3d1a1a; border-left:4px solid #f44336; padding:12px; border-radius:6px; margin:8px 0">
                            <span style="color:#f44336; font-weight:600; font-size:18px">EMERGENCY</span><br>
                            <span style="color:#ef9a9a; font-size:13px">Please call 108 immediately! This requires urgent medical attention.</span>
                        </div>
                        """, unsafe_allow_html=True)
                    elif urgency == "urgent":
                        st.markdown("""
                        <div style="background:#3d2e1a; border-left:4px solid #FF9800; padding:12px; border-radius:6px; margin:8px 0">
                            <span style="color:#FF9800; font-weight:600; font-size:18px">URGENT</span><br>
                            <span style="color:#ffcc80; font-size:13px">Please consult a doctor as soon as possible.</span>
                        </div>
                        """, unsafe_allow_html=True)
                    else:
                        st.markdown("""
                        <div style="background:#1a3d2b; border-left:4px solid #4CAF50; padding:12px; border-radius:6px; margin:8px 0">
                            <span style="color:#4CAF50; font-weight:600; font-size:18px">NORMAL</span><br>
                            <span style="color:#a5d6a7; font-size:13px">Monitor symptoms and consult a doctor if they worsen.</span>
                        </div>
                        """, unsafe_allow_html=True)

                    # Fix 3 — Symptoms table with duration
                    st.subheader(" Extracted Symptoms")
                    symptoms = data.get("symptoms", [])
                    overall_duration = data.get("duration", "Not specified")

                    symptoms_df = []
                    for s in symptoms:
                        # Fix duration for each symptom
                        if not s.get("duration") or s.get("duration") in ["Not specified", "None", "N/A", None]:
                            s["duration"] = overall_duration
                        
                        symptoms_df.append({
                            "Symptom": s.get("name", "").title(),
                            "Severity": s.get("severity", "").title(),
                            "Duration": s.get("duration", "Not specified")
                        })
                    
                    if symptoms_df:
                        st.dataframe(symptoms_df, use_container_width=True)

                    # Fix 4 — Predicted diseases
                    predicted = data.get("predicted_diseases", [])
                    if predicted:
                        st.markdown("---")
                        st.markdown('<div class="section-header">Possible Conditions</div>', unsafe_allow_html=True)
                        for disease in predicted:
                            confidence_val = int(disease.get("confidence", 0) * 100)
                            color = "#f44336" if confidence_val > 75 else "#FF9800" if confidence_val > 50 else "#4CAF50"
                            st.markdown(f"""
                            <div style="background:#1e2a3a; border:1px solid #2d4a6a; padding:10px 14px; border-radius:6px; margin:6px 0; display:flex; justify-content:space-between; align-items:center">
                                <span style="color:#e0e0e0; font-size:14px">{disease['name']}</span>
                                <span style="color:{color}; font-weight:600; font-size:14px">{confidence_val}%</span>
                            </div>
                            """, unsafe_allow_html=True)
                        if is_emergency:
                            st.markdown("""
                            <div style="background:#3d1a1a; border:1px solid #f44336; padding:12px; border-radius:6px; margin:10px 0; text-align:center">
                                <span style="color:#f44336; font-weight:600">This condition requires immediate specialist attention.</span><br>
                                <span style="color:#ef9a9a; font-size:13px">Please visit the nearest hospital or call 108.</span>
                            </div>
                            """, unsafe_allow_html=True)

                    # Next Steps
                    st.divider()
                    st.subheader(" Next Steps")
                    
                    col_next1, col_next2 = st.columns(2)
                    with col_next1:
                        if st.button(" Chat with Dr. AI", key="btn_chat_ai", use_container_width=True):
                            st.session_state["symptoms"] = symptoms
                            st.switch_page("pages/6_ai_assistant.py")
                    with col_next2:
                        if st.button(" Find Specialist", key="btn_find_spec", use_container_width=True):
                            st.switch_page("pages/3_doctor_finder.py")
                    
                else:
                    st.error(f"Error: {response.json().get('detail', 'Unknown error')}")
                    
            except requests.exceptions.Timeout:
                st.error("Request timeout. Please try again.")
            except Exception as e:
                st.error(f"Error: {str(e)}")

# Additional Features
st.divider()
st.subheader(" Tips for Better Analysis")

tips = [
    "Be specific about symptoms (location, intensity, timing)",
    "Mention how long you've had the symptoms",
    "Include any recent exposure or travel",
    "Describe any associated symptoms",
    "Mention existing medical conditions"
]

for i, tip in enumerate(tips, 1):
    st.write(f"{i}. {tip}")

# Disclaimer
st.warning("""
 **Medical Disclaimer**: This analysis is AI-generated for informational purposes only
and is NOT a medical diagnosis. Please consult a qualified healthcare professional
for accurate diagnosis and treatment.
""")
