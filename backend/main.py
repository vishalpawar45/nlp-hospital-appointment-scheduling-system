"""
FastAPI Endpoints for AI-Powered Healthcare Assistant Platform
Comprehensive API for symptom analysis, specialist recommendation, and appointment booking
"""
from fastapi import FastAPI, WebSocket, HTTPException, Depends, Query, Request
from fastapi.responses import JSONResponse
from datetime import datetime, timedelta
from typing import Optional, List
import re
import uuid
import hashlib
import pandas as pd
import numpy as np
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity
import asyncio

from .models.schemas import (
    SymptomAnalysisRequest, SymptomAnalysisResponse,
    DiagnosisResponse, SpecialistRecommendationResponse,
    DoctorSearchRequest, DoctorSearchResponse,
    AppointmentCreate, Appointment,
    ChatMessageCreate, ChatHistory,
    User, Doctor,
    WorkflowExecutionRequest, WorkflowExecutionResponse
)
from .services.llm import LLMModel
from .database import crud
from .services.translation import get_translation_service, LocalizationManager
from .services.email_service import send_appointment_confirmation
from .websocket.chat_manager import handle_chat_connection
from .agents.workflow import get_workflow
from .database.connection import init_db

# ============== ML DATASET GLOBALS ==============
_disease_df = None
_vectorizer = None
_tfidf_matrix = None

def load_disease_dataset():
    global _disease_df, _vectorizer, _tfidf_matrix
    try:
        import os
        csv_path = os.path.join(os.path.dirname(__file__), "database", "disease_symptom.csv")
        _disease_df = pd.read_csv(csv_path)
        _vectorizer = TfidfVectorizer(stop_words='english', ngram_range=(1,2), max_features=5000)
        _tfidf_matrix = _vectorizer.fit_transform(_disease_df['text'])
        print(f"✅ Dataset loaded: {len(_disease_df)} records, {_disease_df['label'].nunique()} diseases")
    except Exception as e:
        print(f"❌ Dataset load failed: {e}")

def match_disease_from_dataset(text: str, top_n: int = 3):
    global _disease_df, _vectorizer, _tfidf_matrix
    if _vectorizer is None or _disease_df is None:
        load_disease_dataset()
    if _vectorizer is None:
        return [], 0.0
    try:
        vec = _vectorizer.transform([text])
        sims = cosine_similarity(vec, _tfidf_matrix).flatten()
        top_idx = sims.argsort()[-50:][::-1]
        scores = {}
        for i in top_idx:
            label = _disease_df.iloc[i]['label']
            score = float(sims[i])
            if score > 0.05:
                scores.setdefault(label, []).append(score)
        averaged = {d: float(np.mean(sorted(s, reverse=True)[:5])) for d, s in scores.items()}
        top = sorted(averaged.items(), key=lambda x: -x[1])[:top_n]
        best_score = top[0][1] if top else 0.0
        return [
            {"name": d, "confidence": round(min(s * 2.0, 0.97), 2),
             "description": f"Matched from symptom pattern analysis"}
            for d, s in top
        ], best_score
    except Exception as e:
        print(f"Dataset match error: {e}")
        return [], 0.0


# Initialize FastAPI app
app = FastAPI(
    title="AI Healthcare Assistant",
    description="Complete healthcare platform with AI-powered diagnostics",
    version="1.0.0"
)

# Initialize services
llm_service = LLMModel(model_name="llama3-70b-8192")
translation_service = get_translation_service()
llm_model = llm_service.get_model()


SYMPTOM_KEYWORDS = [
    ("shortness of breath", "shortness_of_breath", "severe"),
    ("chest pain", "chest_pain", "severe"),
    ("abdominal pain", "abdominal_pain", "moderate"),
    ("body pain", "body_aches", "mild"),
    ("body ache", "body_aches", "mild"),
    ("body aches", "body_aches", "mild"),
    ("sore throat", "sore_throat", "moderate"),
    ("runny nose", "runny_nose", "mild"),
    ("dizziness", "dizziness", "moderate"),
    ("fatigue", "fatigue", "moderate"),
    ("nausea", "nausea", "moderate"),
    ("headache", "headache", "moderate"),
    ("cough", "cough", "moderate"),
    ("fever", "fever", "moderate"),
]


def extract_symptoms_from_text(text: str):
    normalized_text = text.lower()
    symptoms = []
    seen = set()

    for phrase, symptom_name, severity in SYMPTOM_KEYWORDS:
        if phrase in normalized_text and symptom_name not in seen:
            symptoms.append({"name": symptom_name, "severity": severity})
            seen.add(symptom_name)

    if not symptoms:
        words = re.findall(r"[a-zA-Z_]+", normalized_text)
        if words:
            symptoms.append({"name": words[0], "severity": "moderate"})

    return symptoms


# ============== HEALTH CHECK ==============

@app.get("/health")
async def health_check():
    """Health check endpoint"""
    return {
        "status": "healthy",
        "timestamp": datetime.utcnow().isoformat(),
        "version": "1.0.0"
    }


# ============== SYMPTOM ANALYSIS ENDPOINTS ==============

@app.post("/api/v1/symptoms/analyze")
async def analyze_symptoms(request: Request):
    try:
        body = await request.json()
        text = body.get("patient_description", "")
        language = body.get("language", "EN")
        user_id = body.get("user_id", "guest")

        if not text.strip():
            return JSONResponse({"error": True, "message": "No description provided"}, status_code=400)

        text_lower = text.lower()

        # Duration extraction — find how long symptoms lasted
        import re
        duration = "Not specified"
        duration_patterns = [
            r'(\d+)\s*(day|days|week|weeks|month|months|hour|hours)',
            r'(since|for|past|last)\s+(\d+|one|two|three|four|five|six|seven)\s*(day|days|week|weeks|month|months)',
            r'(yesterday|today|since morning|since last night|since last week)',
            r'(few days|couple of days|several days|long time|few weeks)'
        ]
        for pattern in duration_patterns:
            match = re.search(pattern, text_lower)
            if match:
                duration = match.group(0)
                break

        # Severity detection
        severity = "moderate"
        if any(w in text_lower for w in ["severe", "extreme", "unbearable", "intense", "sharp", "worst", "terrible", "agony"]):
            severity = "severe"
        elif any(w in text_lower for w in ["mild", "slight", "minor", "little", "bit", "small"]):
            severity = "mild"

        # Disease names — don't extract as symptoms
        DISEASE_NAMES = [
            "cancer", "diabetes", "malaria", "dengue", "typhoid", "pneumonia",
            "asthma", "arthritis", "psoriasis", "hypertension", "migraine",
            "jaundice", "tuberculosis", "hiv", "aids", "covid", "influenza",
            "hepatitis", "stroke", "heart attack", "tumor", "leukemia",
            "psoriasis", "impetigo", "cholera", "alzheimer", "parkinson"
        ]

        # Symptom keyword list
        KEYWORDS = [
            "fever", "cough", "cold", "headache", "nausea", "vomiting",
            "diarrhea", "constipation", "fatigue", "weakness", "dizziness",
            "chest pain", "chest tightness", "shortness of breath", "wheezing",
            "abdominal pain", "stomach pain", "stomach ache", "back pain",
            "joint pain", "muscle pain", "body ache", "body pain",
            "sore throat", "runny nose", "sneezing", "nasal congestion",
            "rash", "itching", "skin rash", "dry skin", "scaly skin",
            "swelling", "redness", "bruising", "bleeding",
            "blurred vision", "eye pain", "ear pain", "hearing loss",
            "frequent urination", "painful urination", "burning urination",
            "weight loss", "weight gain", "loss of appetite", "excessive thirst",
            "anxiety", "depression", "insomnia", "confusion", "memory loss",
            "numbness", "tingling", "tremors", "seizures", "palpitations",
            "bloating", "gas", "acid reflux", "heartburn",
            "hair loss", "excessive sweating", "night sweats",
            "skin peeling", "joint swelling", "nail changes", "mouth ulcers",
            "yellow skin", "yellow eyes", "dark urine", "pale stools"
        ]

        # Extract symptoms — skip disease names
        found = []
        for kw in KEYWORDS:
            if kw in text_lower and kw not in DISEASE_NAMES:
                found.append({
                    "name": kw,
                    "severity": severity,
                    "duration": duration
                })

        # Handle disease names mentioned directly
        SERIOUS = ["cancer", "stroke", "heart attack", "tumor", "leukemia", "hiv", "aids"]
        mentioned_diseases = [d for d in DISEASE_NAMES if d in text_lower]
        is_serious = any(d in text_lower for d in SERIOUS)

        # Emergency detection
        EMERGENCY_KW = ["chest pain", "can't breathe", "cannot breathe", "unconscious",
                        "seizure", "heart attack", "stroke", "not breathing", "overdose"]
        is_emergency = any(kw in text_lower for kw in EMERGENCY_KW) or is_serious
        urgency = "emergency" if is_emergency else "urgent" if is_serious else "normal"

        # Dataset matching
        diseases, best_score = match_disease_from_dataset(text)

        # GROQ fallback for unrecognized conditions
        if (best_score < 0.15 or not diseases) and is_serious:
            try:
                from backend.services.llm import get_llm_model
                from langchain_core.messages import HumanMessage, SystemMessage
                model = get_llm_model().get_model()
                prompt = f"""Patient says: "{text}"
Extract symptoms and suggest possible medical conditions.
Return ONLY valid JSON:
{{"symptoms":[{{"name":"symptom name","severity":"moderate","duration":"{duration}"}}],
"diseases":[{{"name":"condition","confidence":0.8,"description":"brief description"}}]}}"""
                resp = model.invoke([HumanMessage(content=prompt)])
                import json
                llm_data = json.loads(resp.content)
                if llm_data.get("symptoms"):
                    for s in llm_data["symptoms"]:
                        s["duration"] = duration  # ensure duration is set
                        if s["name"] not in [f["name"] for f in found]:
                            found.append(s)
                if llm_data.get("diseases"):
                    diseases = llm_data["diseases"]
                    best_score = 0.5
            except Exception as e:
                print(f"LLM fallback error: {e}")

        # If nothing found, use the full text as context
        if not found and mentioned_diseases:
            found = [{"name": f"symptoms related to {mentioned_diseases[0]}", "severity": severity, "duration": duration}]
        elif not found:
            found = [{"name": text[:60], "severity": severity, "duration": duration}]

        # Confidence calculation
        if best_score > 0.3:
            confidence_pct = int(min(best_score * 150, 97))
        elif best_score > 0.15:
            confidence_pct = int(min(best_score * 250, 80))
        elif diseases:
            confidence_pct = 55
        else:
            confidence_pct = 20

        import uuid
        return JSONResponse({
            "session_id": str(uuid.uuid4()),
            "symptoms": found,
            "symptom_count": len(found),
            "predicted_diseases": diseases,
            "confidence": confidence_pct,
            "urgency_level": urgency,
            "is_emergency": is_emergency,
            "dataset_match": best_score > 0.15,
            "duration": duration,
            "language": language
        })
    except Exception as e:
        import traceback
        print(traceback.format_exc())
        return JSONResponse({"error": True, "message": str(e)}, status_code=500)


@app.get("/api/v1/symptoms/common")
async def get_common_symptoms(language: str = Query("EN", pattern="^(EN|HI|MR)$")):
    """Get list of common symptoms in user's language"""
    
    common_symptoms = [
        "fever", "headache", "cough", "body_aches", "fatigue",
        "nausea", "dizziness", "shortness_of_breath", "sore_throat",
        "runny_nose", "chest_pain", "abdominal_pain"
    ]
    
    if language != "EN":
        common_symptoms = translation_service.translate_list(
            common_symptoms, language
        )
    
    return {"symptoms": common_symptoms}


# ============== DIAGNOSIS & SPECIALIST ENDPOINTS ==============



@app.post("/api/v1/diagnosis/predict")
async def predict_diagnosis(request: Request):
    try:
        body = await request.json()
        symptoms = body.get("symptoms", [])
        text = " ".join(symptoms)
        diseases, score = match_disease_from_dataset(text)
        if not diseases or score < 0.1:
            try:
                from backend.services.llm import get_llm_response
                prompt = f"Symptoms: {text}. Return top 3 diagnoses as JSON only: {{\"diseases\":[{{\"name\":\"x\",\"confidence\":0.8,\"description\":\"y\"}}]}}"
                llm_result = get_llm_response(prompt)
                import json
                result = json.loads(llm_result)
                diseases = result.get("diseases", diseases)
            except Exception:
                pass
        if not diseases:
            diseases = [{"name": "Please consult a General Physician", "confidence": 0.5, "description": "Unable to determine"}]
        return JSONResponse({"diseases": diseases, "disclaimer": "AI-generated. Always consult a real doctor.", "dataset_based": score > 0.1})
    except Exception as e:
        return JSONResponse({"error": True, "message": str(e)}, status_code=500)


@app.post("/api/v1/specialists/recommend", response_model=SpecialistRecommendationResponse)
async def recommend_specialists(
    predicted_disease: str,
    user_id: str,
    language: str = Query("EN", pattern="^(EN|HI|MR)$")
):
    """
    Recommend specialists for predicted disease
    
    - Maps diseases to appropriate specialists
    - Ranks by relevance
    - Provides qualification information
    """
    try:
        # Mock specialist recommendation
        response = SpecialistRecommendationResponse(
            session_id=str(uuid.uuid4()),
            specialists=[
                {
                    "name": "General Physician",
                    "ranking": 1,
                    "justification": "Primary care for initial diagnosis",
                    "related_diseases": ["Influenza", "Common Cold"]
                },
                {
                    "name": "Infectious Disease Specialist",
                    "ranking": 2,
                    "justification": "For complex infectious cases",
                    "related_diseases": ["Influenza", "COVID-19"]
                }
            ],
            primary_specialist="General Physician"
        )
        
        return response
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error recommending specialists: {str(e)}")


# ============== DOCTOR SEARCH & AVAILABILITY ==============

@app.post("/api/v1/chat/ai-assistant")
async def ai_assistant_chat(request: Request):
    try:
        body = await request.json()
        user_message = body.get("message", "")
        language = body.get("language", "EN")
        symptoms = body.get("symptoms", [])
        history = body.get("history", [])
        user_name = body.get("user_name", "Friend")
        user_id = body.get("user_id", "guest")
        report = body.get("report", None)

        # Get user appointments from database
        from backend.database.crud import get_appointments_by_user, get_user_by_id
        user_appointments = []
        user_info = {}
        try:
            if user_id and user_id != "guest":
                user_info = get_user_by_id(user_id) or {}
                user_appointments = get_appointments_by_user(user_id) or []
        except:
            pass

        # Format appointment info
        apt_text = ""
        if user_appointments:
            apt_text = "Patient's appointments:\n"
            for apt in user_appointments[:3]:
                apt_text += f"- {apt.get('appointment_date','?')} with {apt.get('doctor_name', apt.get('doctor_id','?'))}: {apt.get('reason_for_visit','?')} [{apt.get('status','?')}]\n"

        # Format user health info
        user_health = ""
        if user_info:
            user_health = f"""
Patient profile:
- Name: {user_info.get('name', user_name)}
- Age: {user_info.get('age', 'Unknown')}
- Blood Group: {user_info.get('blood_group', 'Unknown')}
- Allergies: {user_info.get('allergies', 'None')}
- Medical Conditions: {user_info.get('medical_conditions', 'None')}"""

        # Handle uploaded report
        report_context = ""
        if report:
            file_type = report.get("type", "")
            file_name = report.get("name", "")
            file_data = report.get("data", "")
            if "image" in file_type and file_data:
                try:
                    from langchain_core.messages import HumanMessage
                    from backend.services.llm import get_llm_model
                    model = get_llm_model().get_model()
                    vision_msg = HumanMessage(content=[
                        {"type": "text", "text": "Analyze this medical image. Describe visible symptoms, rashes, wounds, or abnormalities in detail."},
                        {"type": "image_url", "image_url": {"url": f"data:{file_type};base64,{file_data}"}}
                    ])
                    vision_resp = model.invoke([vision_msg])
                    report_context = f"\nImage analysis of '{file_name}': {vision_resp.content}"
                except Exception as img_err:
                    report_context = f"\nPatient uploaded image '{file_name}'. Ask them to describe what they see."
            elif "pdf" in file_type:
                report_context = f"\nPatient uploaded PDF report '{file_name}'. Ask them to share key values or findings."

        # Build conversation history
        history_text = ""
        for msg in history[-6:]:
            role = "Patient" if msg["role"] == "user" else "Dr. AI"
            history_text += f"{role}: {msg['content']}\n"

        # Language instructions — tell GROQ directly what language to use
        lang_instructions = {
            "EN": "You MUST respond in English only.",
            "HI": """आपको केवल हिंदी में जवाब देना है। पूरा जवाब हिंदी में होना चाहिए।
                     You MUST respond entirely in Hindi (Devanagari script). No English words.""",
            "MR": """तुम्ही फक्त मराठीत उत्तर द्यायला हवे. संपूर्ण उत्तर मराठीत असावे.
                     You MUST respond entirely in Marathi (Devanagari script). No English words."""
        }

        # Also detect if user typed in Hindi/Marathi script and auto-set language
        if language == "EN":
            # Auto-detect Devanagari script
            if any('\u0900' <= c <= '\u097F' for c in user_message):
                # Check for Marathi-specific words
                marathi_words = ["आहे", "आहेत", "मला", "तुम्ही", "काय", "कसे", "वाटत"]
                hindi_words = ["है", "हैं", "मुझे", "आप", "क्या", "कैसे", "मैं", "हो"]
                if any(w in user_message for w in marathi_words):
                    language = "MR"
                elif any(w in user_message for w in hindi_words):
                    language = "HI"

            # Also detect romanized Hindi/Marathi
            romanized_hindi = ["mujhe", "bukhar", "dard", "sar", "pet", "kya", "hai", "hain", "aap", "main"]
            romanized_marathi = ["mala", "taap", "dukh", "aahe", "tumhi", "kay", "aste"]
            msg_lower = user_message.lower()
            if any(w in msg_lower for w in romanized_marathi):
                language = "MR"
            elif any(w in msg_lower for w in romanized_hindi):
                language = "HI"

        system_prompt = f"""You are Dr. AI — a warm, conversational, empathetic health assistant for an Indian healthcare platform.

{user_health}
Known symptoms: {', '.join(symptoms) if symptoms else 'not shared yet'}
{apt_text}
{report_context}

Diseases in our database (24): Dengue, Malaria, Typhoid, Pneumonia, Diabetes, Hypertension, Migraine, Arthritis, Psoriasis, Acne, Urinary Tract Infection, Bronchial Asthma, Jaundice, Fungal Infection, Common Cold, Chicken Pox, Allergy, Drug Reaction, Gastroesophageal Reflux Disease, Peptic Ulcer Disease, Dimorphic Hemorrhoids, Varicose Veins, Cervical Spondylosis, Impetigo

Your personality:
- Talk naturally and warmly like a caring doctor friend
- Show empathy: "अरे यह तो बहुत तकलीफ़देह है!" (if Hindi) or "अरे हे खूपच त्रासदायक आहे!" (if Marathi)
- Be SPECIFIC not generic
- Ask ONE follow-up question at a time
- Give actionable home care advice
- For emergencies: say "तुरंत 108 पर कॉल करें!" (Hindi) or "लगेच 108 वर कॉल करा!" (Marathi) or "Call 108 immediately!" (English)
- If patient has upcoming appointment, mention it
- End with a question OR clear next step

CRITICAL LANGUAGE RULE:
{lang_instructions.get(language, lang_instructions['EN'])}

Previous conversation:
{history_text}"""

        # Get response directly from GROQ — no translation needed
        from backend.services.llm import get_llm_model
        from langchain_core.messages import HumanMessage, SystemMessage
        try:
            model = get_llm_model().get_model()
            messages = [
                SystemMessage(content=system_prompt),
                HumanMessage(content=user_message)
            ]
            response = model.invoke(messages)
            reply = response.content
        except Exception as e:
            print(f"GROQ error: {e}")
            reply = "मुझे अभी जवाब देने में दिक्कत हो रही है। कृपया दोबारा कोशिश करें।" if language == "HI" else \
                    "मला आत्ता उत्तर देण्यात अडचण येत आहे. कृपया पुन्हा प्रयत्न करा." if language == "MR" else \
                    "I'm having trouble responding right now. Please try again."

        # Detect specialist from reply and suggest doctors
        DISEASE_SPECIALIST = {
            "dengue": "General Physician", "malaria": "General Physician",
            "typhoid": "General Physician", "common cold": "General Physician",
            "pneumonia": "Pulmonologist", "bronchial asthma": "Pulmonologist",
            "diabetes": "Endocrinologist", "hypertension": "Cardiologist",
            "migraine": "Neurologist", "arthritis": "Orthopedic",
            "psoriasis": "Dermatologist", "acne": "Dermatologist",
            "fungal infection": "Dermatologist", "jaundice": "Gastroenterologist",
            "gastroesophageal reflux disease": "Gastroenterologist",
            "peptic ulcer disease": "Gastroenterologist",
            "urinary tract infection": "Urologist",
            "allergy": "General Physician", "drug reaction": "General Physician",
            "chicken pox": "General Physician", "impetigo": "Dermatologist",
            "varicose veins": "General Physician", "cervical spondylosis": "Orthopedic",
            "dimorphic hemorrhoids": "Gastroenterologist",
            "cancer": "Oncologist", "heart": "Cardiologist",
            "stroke": "Neurologist", "anxiety": "Psychiatrist",
            "depression": "Psychiatrist", "general physician": "General Physician",
            "cardiologist": "Cardiologist", "dermatologist": "Dermatologist",
            "neurologist": "Neurologist", "orthopedic": "Orthopedic",
            "gynecologist": "Gynecologist", "pediatrician": "Pediatrician",
            "psychiatrist": "Psychiatrist", "pulmonologist": "Pulmonologist",
            "gastroenterologist": "Gastroenterologist", "urologist": "Urologist",
            "endocrinologist": "Endocrinologist", "ent": "ENT Specialist",
            "dentist": "Dentist", "oncologist": "Oncologist"
        }

        reply_lower = (reply + " " + user_message).lower()
        specialist_needed = None
        for keyword, specialist in DISEASE_SPECIALIST.items():
            if keyword in reply_lower:
                specialist_needed = specialist
                break

        suggested_doctors = []
        if specialist_needed:
            from backend.database.crud import search_doctors
            doctors = search_doctors(specialist_needed, 18.5204, 73.8567, 25)
            suggested_doctors = doctors[:3] if doctors else []

        return JSONResponse({
            "reply": reply,
            "language": language,
            "specialist_needed": specialist_needed,
            "suggested_doctors": suggested_doctors,
            "user_appointments_count": len(user_appointments)
        })

    except Exception as e:
        import traceback
        print(traceback.format_exc())
        return JSONResponse({"error": True, "message": str(e)}, status_code=500)

@app.get("/api/v1/doctors/search")
async def search_doctors(
    specialization: str = "",
    latitude: float = 18.5204,
    longitude: float = 73.8567,
    max_distance: float = Query(25, alias="max_distance_km")
):
    try:
        from backend.database.crud import search_doctors as db_search
        doctors = db_search(specialization, latitude, longitude, max_distance)
        return JSONResponse({"doctors": doctors, "total": len(doctors)})
    except Exception as e:
        return JSONResponse({"error": True, "message": str(e)}, status_code=500)


@app.get("/api/v1/doctors/{doctor_id}")
async def get_doctor_details(doctor_id: str):
    """Get detailed information about a doctor"""
    try:
        doctor = crud.get_doctor_by_id(doctor_id)
        if not doctor:
            raise HTTPException(status_code=404, detail="Doctor not found")
        
        return doctor
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error fetching doctor details: {str(e)}")


@app.get("/api/v1/doctors/{doctor_id}/availability")
async def get_doctor_availability(
    doctor_id: str,
    date: Optional[str] = None
):
    """Get availability slots for a doctor"""
    try:
        doctor = crud.get_doctor_by_id(doctor_id)
        if not doctor:
            raise HTTPException(status_code=404, detail="Doctor not found")

        slots = crud.get_doctor_availability(doctor_id)
        if date:
            slots = [s for s in slots if s.get("date") == date]

        return {"doctor_id": doctor_id, "available_slots": slots}
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error fetching availability: {str(e)}")


# ============== APPOINTMENT ENDPOINTS ==============

@app.post("/api/v1/appointments/book")
async def book_appointment(request: Request):
    """
    Book new appointment - NO Pydantic validation, returns raw JSON
    
    - Creates appointment record
    - Updates slot availability
    - Sends confirmation email (non-blocking)
    """
    try:
        body = await request.json()
        appointment_id = str(uuid.uuid4())
        apt_dict = {
            "appointment_id": appointment_id,
            "user_id": body.get("user_id", "guest-user"),
            "doctor_id": body["doctor_id"],
            "appointment_date": body["appointment_date"],
            "status": "BOOKED",
            "reason_for_visit": body.get("reason_for_visit", ""),
            "created_at": datetime.utcnow().isoformat()
        }
        crud.create_appointment(apt_dict)
        
        # Update doctor availability - mark slot booked
        slot_date = body["appointment_date"].split("T")[0]
        slot_time = body["appointment_date"].split("T")[1][:5]
        crud.update_availability_booked(body["doctor_id"], slot_date, slot_time, body.get("user_id"))

        # Send appointment confirmation email (best-effort; do not fail booking on email errors)
        try:
            user = crud.get_user_by_id(body.get("user_id"))
            doctor = crud.get_doctor_by_id(body["doctor_id"])
            if user and user.get("email"):
                send_appointment_confirmation(
                    patient_email=user.get("email"),
                    patient_name=user.get("name", "Patient"),
                    doctor_name=doctor.get("name") if doctor else "Your Doctor",
                    appointment_date=body["appointment_date"],
                    appointment_id=str(appointment_id),
                    reason=body.get("reason_for_visit", "General Consultation")
                )
        except Exception as e:
            print(f"Email error (non-fatal): {e}")

        return JSONResponse({
            "appointment_id": appointment_id,
            "user_id": body.get("user_id"),
            "doctor_id": body["doctor_id"],
            "appointment_date": body["appointment_date"],
            "status": "BOOKED",
            "reason_for_visit": body.get("reason_for_visit", ""),
            "created_at": apt_dict["created_at"],
            "message": "Appointment booked successfully"
        })
        
    except Exception as e:
        return JSONResponse({"error": True, "message": f"Error booking appointment: {str(e)}"}, status_code=500)


@app.get("/api/v1/appointments/{appointment_id}")
async def get_appointment(appointment_id: str):
    """Get appointment details"""
    try:
        appointment = crud.get_appointment_by_id(appointment_id)
        if not appointment:
            raise HTTPException(status_code=404, detail="Appointment not found")
        
        return appointment
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error fetching appointment: {str(e)}")


@app.get("/api/v1/appointments/user/{user_id}")
async def get_appointments_for_user(user_id: str, status: Optional[str] = None):
    """Get appointments for a user (alternative path)"""
    try:
        appointments = crud.get_appointments_by_user(user_id)
        return {"appointments": appointments}
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error fetching appointments: {str(e)}")


@app.get("/api/v1/users/{user_id}/appointments")
async def get_user_appointments(
    user_id: str,
    status: Optional[str] = None
):
    """Get all appointments for a user"""
    try:
        appointments = crud.get_appointments_by_user(user_id)
        return {"appointments": appointments}
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error fetching appointments: {str(e)}")


@app.post("/api/v1/appointments/{appointment_id}/cancel")
async def cancel_appointment_endpoint(appointment_id: str, request: Request):
    try:
        body = await request.json()
        user_id = body.get("user_id", "")
        from backend.database.crud import cancel_appointment
        success = cancel_appointment(appointment_id, user_id)
        if success:
            return JSONResponse({"success": True, "message": "Appointment cancelled successfully"})
        return JSONResponse({"success": False, "message": "Appointment not found or unauthorized"}, status_code=404)
    except Exception as e:
        return JSONResponse({"error": True, "message": str(e)}, status_code=500)

@app.post("/api/v1/appointments/{appointment_id}/reschedule")
async def reschedule_appointment_endpoint(appointment_id: str, request: Request):
    try:
        body = await request.json()
        user_id = body.get("user_id", "")
        new_date = body.get("new_date", "")
        if not new_date:
            return JSONResponse({"error": True, "message": "new_date required"}, status_code=400)
        from backend.database.crud import reschedule_appointment
        success = reschedule_appointment(appointment_id, user_id, new_date)
        if success:
            return JSONResponse({"success": True, "message": "Appointment rescheduled successfully"})
        return JSONResponse({"success": False, "message": "Appointment not found or unauthorized"}, status_code=404)
    except Exception as e:
        return JSONResponse({"error": True, "message": str(e)}, status_code=500)

@app.get("/api/v1/appointments/{appointment_id}/slots")
async def get_reschedule_slots(appointment_id: str):
    try:
        from backend.database.crud import get_appointment_by_id, get_doctor_availability_for_reschedule
        apt = get_appointment_by_id(appointment_id)
        if not apt:
            return JSONResponse({"error": True, "message": "Appointment not found"}, status_code=404)
        slots = get_doctor_availability_for_reschedule(apt["doctor_id"])
        return JSONResponse({"slots": slots, "doctor_id": apt["doctor_id"]})
    except Exception as e:
        return JSONResponse({"error": True, "message": str(e)}, status_code=500)

@app.post("/api/v1/appointments/auto-complete")
async def auto_complete_appointments():
    try:
        from backend.database.crud import auto_complete_past_appointments
        count = auto_complete_past_appointments()
        return JSONResponse({"completed": count, "message": f"Auto-completed {count} appointments"})
    except Exception as e:
        return JSONResponse({"error": True, "message": str(e)}, status_code=500)


# ============== CHAT ENDPOINTS ==============

@app.websocket("/ws/chat/{appointment_id}")
async def websocket_chat_endpoint(
    websocket: WebSocket,
    appointment_id: str,
    user_id: str = Query(...),
    user_type: str = Query("USER", pattern="^(USER|DOCTOR)$")
):
    """
    WebSocket endpoint for real-time doctor-patient chat
    
    Message Format:
    {
        "type": "message|typing|read",
        "content": "...",
        "language": "EN|HI|MR"
    }
    """
    
    # Get appointment to validate
    appointment = crud.get_appointment_by_id(appointment_id)
    if not appointment:
        await websocket.close(code=4004, reason="Appointment not found")
        return

    # Use appointment_id as chat_id for simplicity
    chat_id = appointment_id

    # Handle WebSocket connection
    await handle_chat_connection(websocket, chat_id, user_id, user_type)


@app.get("/api/v1/chats/{chat_id}/history")
async def get_chat_history(
    chat_id: str,
    limit: int = Query(50, ge=1, le=200)
):
    """Get chat history for a conversation"""
    try:
        # Use appointment_id / chat_id to fetch messages
        messages = crud.get_chat_messages(chat_id)[-limit:]
        return {"chat_id": chat_id, "message_count": len(messages), "messages": messages}
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error fetching chat history: {str(e)}")


@app.post("/api/v1/chats/{chat_id}/send")
async def send_chat_message(
    chat_id: str,
    message: ChatMessageCreate,
    user_id: str = Query(...),
    user_type: str = Query("USER", pattern="^(USER|DOCTOR)$")
):
    """Send message in chat (HTTP fallback)"""
    try:
        # Treat chat_id as appointment_id; ensure appointment exists
        appointment = crud.get_appointment_by_id(chat_id)
        if not appointment:
            raise HTTPException(status_code=404, detail="Chat not found")

        # Save message
        crud.save_chat_message(chat_id, user_type, message.content, datetime.utcnow().isoformat())
        return {"message": "Message sent successfully"}
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error sending message: {str(e)}")


# ============== USER ENDPOINTS ==============

@app.post("/api/v1/users", response_model=User)
async def create_user(user_data: dict):
    """Create new user account"""
    try:
        user_id = user_data.get("user_id") or str(uuid.uuid4())
        user_data["user_id"] = user_id
        user_data["created_at"] = datetime.utcnow().isoformat()
        crud.create_user(user_data)
        return crud.get_user_by_id(user_id)
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error creating user: {str(e)}")


@app.get("/api/v1/users/{user_id}")
async def get_user(user_id: str):
    """Get user profile"""
    try:
        user = crud.get_user_by_id(user_id)
        if not user:
            raise HTTPException(status_code=404, detail="User not found")
        
        return user
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error fetching user: {str(e)}")


@app.put("/api/v1/users/{user_id}")
async def update_user(user_id: str, updates: dict):
    """Update user profile"""
    try:
        success = crud.update_user(user_id, updates)
        if not success:
            raise HTTPException(status_code=404, detail="User not found")
        return crud.get_user_by_id(user_id)
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error updating user: {str(e)}")


@app.post("/api/v1/users/register")
async def register_user(user_data: dict):
    """Register a new user with hashed password and unique email"""
    try:
        email = user_data.get("email")
        if not email:
            return JSONResponse({"error": "Email is required"}, status_code=400)

        existing = crud.get_user_by_email(email)
        if existing:
            return JSONResponse({"error": "Email already registered"}, status_code=400)

        password = user_data.get("password", "")
        password_hash = hashlib.sha256(password.encode()).hexdigest()

        # Prepare record following existing CRUD pattern
        record = {
            "name": user_data.get("name"),
            "age": user_data.get("age"),
            "gender": user_data.get("gender"),
            "blood_group": user_data.get("blood_group"),
            "email": email,
            "phone": user_data.get("phone"),
            "password_hash": password_hash,
            "city": user_data.get("city"),
            "allergies": user_data.get("allergies"),
            "medical_conditions": user_data.get("medical_conditions") or user_data.get("existing_conditions")
        }

        user_id = record.get("user_id") or str(uuid.uuid4())
        record["user_id"] = user_id
        record["created_at"] = datetime.utcnow().isoformat()
        crud.create_user(record)

        return JSONResponse({"user_id": user_id, "name": record.get("name"), "email": email, "message": "Registered successfully"}, status_code=201)

    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error registering user: {str(e)}")


@app.post("/api/v1/users/login")
async def login_user(credentials: dict):
    """Authenticate user by email and password"""
    try:
        email = credentials.get("email")
        password = credentials.get("password", "")
        if not email or not password:
            return JSONResponse({"error": "Email and password required"}, status_code=400)

        user = crud.get_user_by_email(email)
        if not user:
            return JSONResponse({"error": "Invalid email or password"}, status_code=401)

        hashed = hashlib.sha256(password.encode()).hexdigest()
        stored = user.get("password_hash") or user.get("password")
        if not stored or stored != hashed:
            return JSONResponse({"error": "Invalid email or password"}, status_code=401)

        return {"user_id": user.get("user_id"), "name": user.get("name"), "email": user.get("email"), "blood_group": user.get("blood_group"), "age": user.get("age"), "phone": user.get("phone"), "message": "Login successful"}

    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error during login: {str(e)}")


# ============== WORKFLOW ENDPOINT ==============

@app.post("/api/v1/workflow/execute", response_model=WorkflowExecutionResponse)
async def execute_workflow(request: WorkflowExecutionRequest):
    """
    Execute the healthcare agent workflow
    - Routes through specialized agents
    - Handles symptoms, reasoning, booking, and more
    """
    try:
        workflow = get_workflow()
        
        # Convert history to LangChain messages if provided
        from langchain_core.messages import HumanMessage, AIMessage
        history = []
        for msg in request.history:
            if msg.get("role") == "user":
                history.append(HumanMessage(content=msg.get("content")))
            else:
                history.append(AIMessage(content=msg.get("content")))
        
        response = await workflow.execute(
            user_input=request.user_input,
            user_id=request.user_id,
            id_number=request.id_number,
            history=history
        )
        
        return WorkflowExecutionResponse(**response)
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error executing workflow: {str(e)}")


# ============== LOCALIZATION ENDPOINTS ==============

@app.get("/api/v1/localization/strings/{key}")
async def get_localized_string(
    key: str,
    language: str = Query("EN", pattern="^(EN|HI|MR)$")
):
    """Get localized UI string"""
    return {
        "key": key,
        "language": language,
        "text": LocalizationManager.get_localized_string(key, language)
    }


@app.get("/api/v1/localization/all/{key}")
async def get_all_translations(key: str):
    """Get all language translations for a key"""
    return LocalizationManager.get_all_translations(key)


# ============== ERROR HANDLERS ==============

@app.exception_handler(HTTPException)
async def http_exception_handler(request, exc):
    """Handle HTTP exceptions"""
    return JSONResponse(
        status_code=exc.status_code,
        content={
            "error": True,
            "message": exc.detail,
            "timestamp": datetime.utcnow().isoformat()
        }
    )


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(
        app,
        host="0.0.0.0",
        port=8003,
        log_level="info"
    )

# Initialize SQLite DB and seed on startup
@app.on_event("startup")
def on_startup():
    try:
        init_db()
        crud.seed_doctors()
        load_disease_dataset()
        from backend.database.crud import auto_complete_past_appointments
        auto_complete_past_appointments()
    except Exception as e:
        print(f"Startup error: {e}")

async def scheduled_auto_complete():
    while True:
        await asyncio.sleep(3600)  # every hour
        try:
            from backend.database.crud import auto_complete_past_appointments
            auto_complete_past_appointments()
        except Exception as e:
            print(f"Auto-complete error: {e}")

@app.on_event("startup")
async def startup_event():
    asyncio.create_task(scheduled_auto_complete())
