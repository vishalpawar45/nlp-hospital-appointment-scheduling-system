"""Login utilities for patient registration and authentication.

Provides a tabbed Login/Register widget and session state helpers.
"""
import streamlit as st
import requests
from typing import Optional


def initialize_session_state():
    """Initialize all required session state variables for auth and profile."""
    defaults = {
        "language": "EN",
        "user_id": None,
        "user_name": None,
        "user_email": None,
        "age": None,
        "user_age": None,
        "blood_group": None,
        "phone": None,
        "is_logged_in": False,
        "symptoms": [],
        "diagnoses": [],
        "selected_doctor": None,
        "appointment_id": None,
        "chat_mode": None,
    }
    for k, v in defaults.items():
        if k not in st.session_state:
            st.session_state[k] = v
    if "api_url" not in st.session_state:
        st.session_state.api_url = "http://127.0.0.1:8003/api/v1"


def clear_session():
    """Clear user-related session state (logout)."""
    keys = [
        "user_id", "user_name", "user_email", "age", "user_age", "blood_group", "phone", "is_logged_in",
        "symptoms", "diagnoses", "selected_doctor", "appointment_id", "chat_mode"
    ]
    for k in keys:
        if k in st.session_state:
            if k in ("symptoms", "diagnoses"):
                st.session_state[k] = []
            else:
                st.session_state[k] = None


def auth_widget(location: str = "sidebar"):
    """Render Login and Register tabs and handle API calls.

    Registration: POST to {api_url}/users/register
    Login: POST to {api_url}/users/login
    On success populate `st.session_state` with user fields and set `is_logged_in=True`.
    """
    initialize_session_state()
    tab1, tab2 = st.tabs(["Login", "Register"])

    api_base = st.session_state.get("api_url", "http://127.0.0.1:8003/api/v1")

    with tab1:
        st.subheader("Patient Login")
        email = st.text_input("Email", key=f"{location}_login_email")
        password = st.text_input("Password", type="password", key=f"{location}_login_password")
        if st.button("Login", key=f"{location}_login_submit"):
            if not email or not password:
                st.error("Please provide email and password.")
            else:
                try:
                    resp = requests.post(f"{api_base}/users/login", json={"email": email, "password": password}, timeout=10)
                    if resp.status_code == 200:
                        data = resp.json()
                        # expected to return user object with id and fields
                        user = data if isinstance(data, dict) else {}
                        st.session_state.user_id = user.get("user_id") or user.get("id")
                        st.session_state.user_name = user.get("name") or ""
                        st.session_state.user_email = user.get("email") or email
                        st.session_state.user_age = user.get("age")
                        st.session_state.blood_group = user.get("blood_group") or ""
                        st.session_state.phone = user.get("phone") or ""
                        st.session_state.is_logged_in = True
                        st.success("Logged in successfully")
                    else:
                        st.error(f"Login failed: {resp.text}")
                except Exception as e:
                    st.error(f"Login error: {str(e)}")

    with tab2:
        st.subheader("Register New Patient")
        col1, col2 = st.columns(2)
        with col1:
            full_name = st.text_input("Full Name", key=f"{location}_reg_name")
            age = st.number_input("Age", min_value=0, max_value=120, value=25, key=f"{location}_reg_age")
            gender = st.selectbox("Gender", options=["Male", "Female", "Other"], key=f"{location}_reg_gender")
            blood_group = st.selectbox("Blood Group", options=["A+","A-","B+","B-","AB+","AB-","O+","O-"], key=f"{location}_reg_blood")
            email = st.text_input("Email", key=f"{location}_reg_email")
        with col2:
            phone = st.text_input("Phone Number", key=f"{location}_reg_phone")
            password = st.text_input("Password", type="password", key=f"{location}_reg_password")
            city = st.text_input("City", key=f"{location}_reg_city")
            allergies = st.text_area("Known Allergies (optional)", key=f"{location}_reg_allergies")
            conditions = st.text_area("Existing Medical Conditions (optional)", key=f"{location}_reg_conditions")

        if st.button("Register", key=f"{location}_reg_submit"):
            # basic validation
            if not full_name or not email or not password:
                st.error("Please provide at least Full Name, Email and Password.")
            else:
                payload = {
                    "name": full_name,
                    "age": int(age),
                    "gender": gender,
                    "blood_group": blood_group,
                    "email": email,
                    "phone": phone,
                    "password": password,
                    "city": city,
                    "allergies": allergies,
                    "existing_conditions": conditions
                }
                try:
                    resp = requests.post(f"{api_base}/users/register", json=payload, timeout=15)
                    if resp.status_code in (200,201):
                        data = resp.json()
                        user = data if isinstance(data, dict) else {}
                        st.success("Registration successful. You are now logged in.")
                        st.session_state.user_id = user.get("user_id") or user.get("id")
                        st.session_state.user_name = user.get("name") or full_name
                        st.session_state.user_email = user.get("email") or email
                        st.session_state.user_age = user.get("age") or age
                        st.session_state.blood_group = user.get("blood_group") or blood_group
                        st.session_state.phone = user.get("phone") or phone
                        st.session_state.is_logged_in = True
                    else:
                        st.error(f"Registration failed: {resp.text}")
                except Exception as e:
                    st.error(f"Registration error: {str(e)}")


def require_login(page_title: str = ""):
    """Require user to be logged in; if not, show auth widget and stop the page."""
    initialize_session_state()
    if not st.session_state.get("is_logged_in"):
        st.warning(f"Please login to access {page_title}")
        auth_widget(location="page")
        st.stop()
