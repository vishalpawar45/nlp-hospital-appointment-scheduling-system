"""SQLite-backed CRUD operations for users, doctors, appointments, and chat."""
import sqlite3
import uuid
from datetime import datetime
from typing import List, Dict, Any, Optional
from .connection import get_db


def _row_to_dict(row: sqlite3.Row) -> Dict[str, Any]:
    if row is None:
        return None
    return {k: row[k] for k in row.keys()}


def _normalize_doctor_dict(row_data: Dict[str, Any]) -> Dict[str, Any]:
    if not row_data:
        return row_data

    qualifications = row_data.get("qualifications") or ""
    languages_spoken = row_data.get("languages_spoken") or ""

    row_data["qualifications"] = [item.strip() for item in qualifications.split(",") if item.strip()]
    row_data["languages_spoken"] = [item.strip() for item in languages_spoken.split(",") if item.strip()]
    row_data["clinic_location"] = {
        "latitude": row_data.get("latitude"),
        "longitude": row_data.get("longitude"),
        "address": row_data.get("clinic_address", ""),
    }
    row_data["availability_slots"] = []
    return row_data


# ============== USER FUNCTIONS ==============

def create_user(user_dict: Dict[str, Any]) -> Dict[str, Any]:
    conn = get_db()
    cur = conn.cursor()
    try:
        cur.execute(
            "INSERT INTO users (user_id, name, age, gender, blood_group, email, phone, password_hash, city, allergies, medical_conditions, created_at) VALUES (?,?,?,?,?,?,?,?,?,?,?,?)",
            (
                user_dict.get("user_id"),
                user_dict.get("name"),
                user_dict.get("age"),
                user_dict.get("gender"),
                user_dict.get("blood_group"),
                user_dict.get("email"),
                user_dict.get("phone"),
                user_dict.get("password_hash"),
                user_dict.get("city"),
                user_dict.get("allergies"),
                user_dict.get("medical_conditions"),
                user_dict.get("created_at"),
            ),
        )
        conn.commit()
        return user_dict
    except sqlite3.IntegrityError as e:
        conn.rollback()
        raise
    finally:
        conn.close()


def get_user_by_email(email: str) -> Optional[Dict[str, Any]]:
    conn = get_db()
    cur = conn.cursor()
    cur.execute("SELECT * FROM users WHERE email = ?", (email,))
    row = cur.fetchone()
    conn.close()
    return _row_to_dict(row)


def get_user_by_id(user_id: str) -> Optional[Dict[str, Any]]:
    conn = get_db()
    cur = conn.cursor()
    cur.execute("SELECT * FROM users WHERE user_id = ?", (user_id,))
    row = cur.fetchone()
    conn.close()
    return _row_to_dict(row)


def update_user(user_id: str, updates: Dict[str, Any]) -> bool:
    conn = get_db()
    cur = conn.cursor()
    # Build SET clause dynamically
    keys = []
    values = []
    for k, v in updates.items():
        keys.append(f"{k} = ?")
        values.append(v)
    if not keys:
        conn.close()
        return False
    sql = f"UPDATE users SET {', '.join(keys)} WHERE user_id = ?"
    values.append(user_id)
    cur.execute(sql, tuple(values))
    conn.commit()
    modified = cur.rowcount > 0
    conn.close()
    return modified


def delete_user(user_id: str) -> bool:
    conn = get_db()
    cur = conn.cursor()
    cur.execute("DELETE FROM users WHERE user_id = ?", (user_id,))
    conn.commit()
    deleted = cur.rowcount > 0
    conn.close()
    return deleted


# ============== DOCTOR FUNCTIONS ==============

def get_doctor_by_id(doctor_id: str) -> Optional[Dict[str, Any]]:
    conn = get_db()
    cur = conn.cursor()
    cur.execute("SELECT * FROM doctors WHERE doctor_id = ?", (doctor_id,))
    row = cur.fetchone()
    conn.close()
    if not row:
        return None
    d = _row_to_dict(row)
    d["qualifications"] = d["qualifications"].split(",") if d.get("qualifications") else []
    d["languages_spoken"] = d["languages_spoken"].split(",") if d.get("languages_spoken") else []
    d["clinic_location"] = {"latitude": d.get("latitude"), "longitude": d.get("longitude"), "address": d.get("clinic_address", "")}
    d["availability_slots"] = []
    return d


def search_doctors(specialization: str, latitude: float, longitude: float, max_distance_km: float = 25) -> List[Dict[str, Any]]:
    conn = get_db()
    cur = conn.cursor()
    cur.execute(
        "SELECT * FROM doctors WHERE specialization LIKE ?",
        (f"%{specialization}%",)
    )
    rows = cur.fetchall()
    conn.close()
    result = []
    for row in rows:
        d = _row_to_dict(row)
        d["qualifications"] = d["qualifications"].split(",") if d.get("qualifications") else []
        d["languages_spoken"] = d["languages_spoken"].split(",") if d.get("languages_spoken") else []
        d["clinic_location"] = {"latitude": d.get("latitude"), "longitude": d.get("longitude"), "address": d.get("clinic_address", "")}
        d["availability_slots"] = []
        result.append(d)
    return result


def get_doctor_availability(doctor_id: str) -> List[Dict[str, Any]]:
    conn = get_db()
    cur = conn.cursor()
    cur.execute("SELECT id, date, start_time, end_time, is_available, booked_by FROM availability WHERE doctor_id = ? AND is_available = 1", (doctor_id,))
    rows = cur.fetchall()
    conn.close()
    slots = []
    for r in rows:
        slots.append(_row_to_dict(r))
    return slots


# ============== APPOINTMENT FUNCTIONS ==============

def create_appointment(apt_dict: Dict[str, Any]) -> Dict[str, Any]:
    conn = get_db()
    cur = conn.cursor()
    cur.execute(
        "INSERT INTO appointments (appointment_id, user_id, doctor_id, appointment_date, status, reason_for_visit, created_at) VALUES (?,?,?,?,?,?,?)",
        (
            apt_dict.get("appointment_id"),
            apt_dict.get("user_id"),
            apt_dict.get("doctor_id"),
            apt_dict.get("appointment_date"),
            apt_dict.get("status", "BOOKED"),
            apt_dict.get("reason_for_visit"),
            apt_dict.get("created_at"),
        ),
    )
    conn.commit()
    conn.close()
    return apt_dict


def get_appointments_by_user(user_id: str) -> List[Dict[str, Any]]:
    conn = get_db()
    cur = conn.cursor()
    cur.execute(
        "SELECT a.*, d.name as doctor_name FROM appointments a LEFT JOIN doctors d ON a.doctor_id = d.doctor_id WHERE a.user_id = ? ORDER BY a.appointment_date DESC",
        (user_id,)
    )
    rows = cur.fetchall()
    conn.close()
    results = []
    for r in rows:
        results.append(_row_to_dict(r))
    return results


def get_appointment_by_id(appointment_id: str) -> Optional[Dict[str, Any]]:
    conn = get_db()
    cur = conn.cursor()
    cur.execute("SELECT * FROM appointments WHERE appointment_id = ?", (appointment_id,))
    row = cur.fetchone()
    conn.close()
    return _row_to_dict(row)


def cancel_appointment(appointment_id: str, user_id: str) -> bool:
    """Cancel an appointment by ID"""
    conn = get_db()
    cur = conn.cursor()
    cur.execute("""
        UPDATE appointments SET status='CANCELLED'
        WHERE appointment_id=? AND user_id=?
    """, (appointment_id, user_id))
    affected = cur.rowcount
    conn.commit()
    conn.close()
    return affected > 0

def reschedule_appointment(appointment_id: str, user_id: str, new_date: str) -> bool:
    """Reschedule appointment to new date"""
    conn = get_db()
    cur = conn.cursor()
    cur.execute("""
        UPDATE appointments SET appointment_date=?, status='BOOKED'
        WHERE appointment_id=? AND user_id=?
    """, (new_date, appointment_id, user_id))
    affected = cur.rowcount
    conn.commit()
    conn.close()
    return affected > 0

def auto_complete_past_appointments():
    """Auto-mark past BOOKED appointments as COMPLETED"""
    from datetime import datetime
    conn = get_db()
    cur = conn.cursor()
    now = datetime.now().isoformat()
    cur.execute("""
        UPDATE appointments SET status='COMPLETED'
        WHERE status='BOOKED' AND appointment_date < ?
    """, (now,))
    affected = cur.rowcount
    conn.commit()
    conn.close()
    if affected > 0:
        print(f"Auto-completed {affected} past appointments")
    return affected

def get_doctor_availability_for_reschedule(doctor_id: str):
    """Get available slots for rescheduling"""
    from datetime import date, timedelta
    conn = get_db()
    cur = conn.cursor()
    today = date.today().isoformat()
    cur.execute("""
        SELECT date, start_time, end_time FROM availability
        WHERE doctor_id=? AND is_available=1 AND date >= ?
        ORDER BY date, start_time LIMIT 20
    """, (doctor_id, today))
    rows = cur.fetchall()
    conn.close()
    return [dict(r) for r in rows]


def update_availability_booked(doctor_id: str, date: str, start_time: str, user_id: str) -> bool:
    conn = get_db()
    cur = conn.cursor()
    cur.execute(
        "UPDATE availability SET is_available = 0, booked_by = ? WHERE doctor_id = ? AND date = ? AND start_time = ?",
        (user_id, doctor_id, date, start_time)
    )
    conn.commit()
    modified = cur.rowcount > 0
    conn.close()
    return modified


# ============== CHAT FUNCTIONS ==============

def save_chat_message(appointment_id: str, sender_type: str, content: str, timestamp: str) -> None:
    conn = get_db()
    cur = conn.cursor()
    cur.execute(
        "INSERT INTO chat_messages (appointment_id, sender_type, content, timestamp) VALUES (?,?,?,?)",
        (appointment_id, sender_type, content, timestamp),
    )
    conn.commit()
    conn.close()


def get_chat_messages(appointment_id: str) -> List[Dict[str, Any]]:
    conn = get_db()
    cur = conn.cursor()
    cur.execute("SELECT * FROM chat_messages WHERE appointment_id = ? ORDER BY id ASC", (appointment_id,))
    rows = cur.fetchall()
    conn.close()
    return [_row_to_dict(r) for r in rows]


# ============== SEEDING HELPERS ==============

def seed_doctors():
    # insert a few seed doctors if table empty
    conn = get_db()
    cur = conn.cursor()
    cur.execute("SELECT COUNT(1) as cnt FROM doctors")
    row = cur.fetchone()
    if row and row[0] > 0:
        conn.close()
        return

    now = datetime.utcnow().isoformat()
    doctors = [
        ("seed-doc-001", "Dr. Asha Mehta", "General Physician", "MBBS,MD", 12, 500.0, "EN,HI", 19.0760, 72.8777, 4.8, "Central Clinic", "Central Clinic, Mumbai"),
        ("seed-doc-002", "Dr. Vikram Rao", "Cardiologist", "MBBS,DM Cardiology", 15, 900.0, "EN", 19.08, 72.88, 4.9, "Heart Care Center", "Heart Care Center, Mumbai"),
        ("seed-doc-003", "Dr. Neha Patil", "Dermatologist", "MBBS,DDVL", 9, 650.0, "EN,MR", 19.07, 72.875, 4.6, "Skin Wellness Clinic", "Skin Wellness Clinic, Mumbai"),
    ]
    for d in doctors:
        cur.execute("INSERT OR IGNORE INTO doctors (doctor_id, name, specialization, qualifications, experience_years, consultation_fee, languages_spoken, latitude, longitude, rating, clinic_name, clinic_address) VALUES (?,?,?,?,?,?,?,?,?,?,?,?)", d)

    # seed some availability slots
    availability = [
        ("seed-doc-001", (datetime.utcnow().date().isoformat()), "10:00", "10:30", 1, None),
        ("seed-doc-001", (datetime.utcnow().date().isoformat()), "15:00", "15:30", 1, None),
    ]
    for a in availability:
        cur.execute("INSERT INTO availability (doctor_id, date, start_time, end_time, is_available, booked_by) VALUES (?,?,?,?,?,?)", a)

    conn.commit()
    conn.close()


def log_interaction(interaction: Dict[str, Any]) -> None:
    # lightweight interaction logging (no-op or extend to write to a table)
    try:
        conn = get_db()
        cur = conn.cursor()
        cur.execute(
            "CREATE TABLE IF NOT EXISTS interaction_logs (id INTEGER PRIMARY KEY AUTOINCREMENT, user_id TEXT, interaction_type TEXT, payload TEXT, created_at TEXT)"
        )
        cur.execute(
            "INSERT INTO interaction_logs (user_id, interaction_type, payload, created_at) VALUES (?,?,?,?)",
            (
                interaction.get("user_id"),
                interaction.get("interaction_type"),
                str(interaction),
                datetime.utcnow().isoformat(),
            ),
        )
        conn.commit()
        conn.close()
    except Exception:
        pass


# ============== COMPATIBILITY WRAPPERS ==============

class UserCRUD:
    @staticmethod
    def create_user(user_data: Dict[str, Any]) -> str:
        user_id = user_data.get("user_id") or str(uuid.uuid4())
        payload = dict(user_data)
        payload["user_id"] = user_id
        payload.setdefault("created_at", datetime.utcnow().isoformat())
        create_user(payload)
        return user_id

    @staticmethod
    def get_user(user_id: str) -> Optional[Dict[str, Any]]:
        return get_user_by_id(user_id)

    @staticmethod
    def get_user_by_email(email: str) -> Optional[Dict[str, Any]]:
        return get_user_by_email(email)

    @staticmethod
    def update_user(user_id: str, update_data: Dict[str, Any]) -> bool:
        return update_user(user_id, update_data)


class DoctorCRUD:
    @staticmethod
    def get_doctor(doctor_id: str) -> Optional[Dict[str, Any]]:
        return get_doctor_by_id(doctor_id)

    @staticmethod
    def search_doctors_by_specialization(specialization: str, latitude: float, longitude: float, max_distance_km: float = 25) -> List[Dict[str, Any]]:
        return search_doctors(specialization, latitude, longitude, max_distance_km)

    @staticmethod
    def get_doctors_by_specialization(specialization: str) -> List[Dict[str, Any]]:
        return search_doctors(specialization, 0.0, 0.0)

    @staticmethod
    def mark_slot_booked(doctor_id: str, slot_date: str, slot_time: str, user_id: str) -> bool:
        return update_availability_booked(doctor_id, slot_date, slot_time, user_id)


class AppointmentCRUD:
    @staticmethod
    def create_appointment(appointment_data: Dict[str, Any]) -> str:
        appointment_id = appointment_data.get("appointment_id") or str(uuid.uuid4())
        payload = dict(appointment_data)
        payload["appointment_id"] = appointment_id
        payload.setdefault("created_at", datetime.utcnow().isoformat())
        payload.setdefault("status", "BOOKED")
        create_appointment(payload)
        return appointment_id

    @staticmethod
    def get_appointment(appointment_id: str) -> Optional[Dict[str, Any]]:
        return get_appointment_by_id(appointment_id)

    @staticmethod
    def get_user_appointments(user_id: str, status: Optional[str] = None) -> List[Dict[str, Any]]:
        appointments = get_appointments_by_user(user_id)
        if status:
            appointments = [appointment for appointment in appointments if appointment.get("status") == status]
        return appointments

    @staticmethod
    def cancel_appointment(appointment_id: str, user_id: str = "") -> bool:
        return cancel_appointment(appointment_id, user_id)


class ChatCRUD:
    @staticmethod
    def create_chat_session(appointment_id: str, user_id: str, doctor_id: str) -> str:
        return appointment_id

    @staticmethod
    def get_chat_history(chat_id: str) -> Optional[Dict[str, Any]]:
        messages = get_chat_messages(chat_id)
        if not messages:
            return None
        return {"chat_id": chat_id, "messages": messages}

    @staticmethod
    def get_chat_by_appointment(appointment_id: str) -> Optional[Dict[str, Any]]:
        return ChatCRUD.get_chat_history(appointment_id)

    @staticmethod
    def add_message(chat_id: str, message_data: Dict[str, Any]) -> bool:
        save_chat_message(
            chat_id,
            message_data.get("sender_type", "USER"),
            message_data.get("content", ""),
            message_data.get("timestamp") or datetime.utcnow().isoformat(),
        )
        return True

    @staticmethod
    def get_messages(chat_id: str, limit: int = 50) -> List[Dict[str, Any]]:
        return get_chat_messages(chat_id)[-limit:]

    @staticmethod
    def close_chat(chat_id: str) -> bool:
        return True


class InteractionLogCRUD:
    @staticmethod
    def log_interaction(log_data: Dict[str, Any]) -> str:
        log_interaction(log_data)
        return str(uuid.uuid4())

    @staticmethod
    def get_user_interaction_history(user_id: str, limit: int = 100) -> List[Dict[str, Any]]:
        return []

    @staticmethod
    def get_interactions_by_type(interaction_type: str) -> List[Dict[str, Any]]:
        return []


# ============== CHAT OPERATIONS ==============

