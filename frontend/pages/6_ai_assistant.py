import streamlit as st
import requests

API_BASE = "http://127.0.0.1:8003"

if "chat_messages" not in st.session_state:
    st.session_state.chat_messages = []
if "chat_language" not in st.session_state:
    st.session_state.chat_language = "EN"

st.title(" AI Health Assistant")
st.caption("Ask me anything about your health. I can analyze symptoms, suggest doctors, and answer medical questions.")

lang_map = {"EN": "English", "HI": "हिंदी", "MR": "मराठी"}
col1, col2 = st.columns([3,1])
with col2:
    selected_lang = st.selectbox("Language", list(lang_map.keys()),
        format_func=lambda x: lang_map[x], key="ai_lang_select",
        index=list(lang_map.keys()).index(st.session_state.chat_language))
    st.session_state.chat_language = selected_lang

symptoms = st.session_state.get("symptoms", [])
if symptoms:
    with col1:
        st.info(f"Context from Symptom Checker: {', '.join([s['name'] for s in symptoms])}")

# Show user health profile in sidebar-style info
if st.session_state.get("user_id"):
    with col1:
        age = st.session_state.get("age", "")
        blood = st.session_state.get("blood_group", "")
        if age or blood:
            st.caption(f"Profile: Age {age} | Blood Group: {blood}")

# Report upload expander
with st.expander(" Upload Medical Report or Image"):
    uploaded_file = st.file_uploader(
        "Upload report, prescription, or symptom photo",
        type=["png", "jpg", "jpeg", "pdf"],
        key="medical_upload"
    )
    if uploaded_file:
        import base64
        file_bytes = uploaded_file.read()
        file_b64 = base64.b64encode(file_bytes).decode()
        st.session_state["uploaded_report"] = {
            "data": file_b64,
            "type": uploaded_file.type,
            "name": uploaded_file.name
        }
        if "image" in uploaded_file.type:
            st.image(uploaded_file, width=250)
        st.success(f"Uploaded: {uploaded_file.name} — now ask me about it!")

for msg in st.session_state.chat_messages:
    with st.chat_message(msg["role"]):
        st.write(msg["content"])

if not st.session_state.chat_messages:
    greetings = {
        "EN": "Hello! I'm your AI Health Assistant. How are you feeling today? Describe your symptoms and I'll help analyze them and suggest the right doctor.",
        "HI": "नमस्ते! मैं आपका AI स्वास्थ्य सहायक हूं। आज आप कैसा महसूस कर रहे हैं? अपने लक्षण बताएं।",
        "MR": "नमस्कार! मी तुमचा AI आरोग्य सहाय्यक आहे. आज तुम्हाला कसे वाटत आहे? तुमची लक्षणे सांगा."
    }
    with st.chat_message("assistant"):
        st.write(greetings.get(st.session_state.chat_language, greetings["EN"]))

placeholder = {"EN": "Type your message...", "HI": "अपना संदेश यहाँ लिखें...", "MR": "तुमचा संदेश येथे लिहा..."}
user_input = st.chat_input(placeholder.get(st.session_state.chat_language, "Type your message..."))

if user_input:
    st.session_state.chat_messages.append({"role": "user", "content": user_input})
    with st.chat_message("user"):
        st.write(user_input)
    with st.chat_message("assistant"):
        with st.spinner("Thinking..."):
            try:
                report = st.session_state.get("uploaded_report", None)
                resp = requests.post(f"{API_BASE}/api/v1/chat/ai-assistant", json={
                    "message": user_input,
                    "language": st.session_state.chat_language,
                    "symptoms": [s["name"] for s in symptoms],
                    "history": st.session_state.chat_messages[-6:],
                    "user_name": st.session_state.get("user_name", ""),
                    "user_id": st.session_state.get("user_id", "guest"),
                    "report": report
                }, timeout=60)
                if resp.status_code == 200:
                    data = resp.json()
                    reply = data.get("reply", "Sorry, I could not process that.")
                    st.write(reply)
                    st.session_state.chat_messages.append({"role": "assistant", "content": reply})
                    if data.get("suggested_doctors"):
                        st.markdown("---")
                        st.markdown("** Suggested Doctors from our platform:**")
                        for doc in data["suggested_doctors"]:
                            col_a, col_b = st.columns([4, 1])
                            with col_a:
                                st.info(f"**{doc['name']}** — {doc['specialization']}\n\n {doc.get('rating','N/A')} |  ₹{doc.get('consultation_fee','N/A')} |  {doc.get('clinic_name','')}")
                            with col_b:
                                if st.button(" Book", key=f"book_{doc.get('doctor_id','')}", use_container_width=True):
                                    # Store selected doctor in session state
                                    st.session_state["preselected_doctor"] = doc
                                    st.session_state["preselected_doctor_id"] = doc.get("doctor_id", "")
                                    st.session_state["preselected_specialization"] = doc.get("specialization", "")
                                    st.switch_page("pages/3_doctor_finder.py")
                else:
                    st.error(f"Error {resp.status_code}: {resp.text}")
            except Exception as e:
                st.error(f"Connection error: {str(e)}")

if st.session_state.chat_messages:
    if st.button("Clear Chat", key="clear_ai_chat"):
        st.session_state.chat_messages = []
        st.rerun()
