"""SQLite connection helper for the project."""
import os
import sqlite3


DB_PATH = os.path.join(os.path.dirname(__file__), "healthcare.db")


def get_db():
    conn = sqlite3.connect(DB_PATH, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    return conn


def init_db():
    conn = get_db()
    conn.executescript("""
        CREATE TABLE IF NOT EXISTS users (
            user_id TEXT PRIMARY KEY,
            name TEXT,
            age INTEGER,
            gender TEXT,
            blood_group TEXT,
            email TEXT UNIQUE,
            phone TEXT,
            password_hash TEXT,
            city TEXT,
            allergies TEXT,
            medical_conditions TEXT,
            created_at TEXT
        );
        CREATE TABLE IF NOT EXISTS doctors (
            doctor_id TEXT PRIMARY KEY,
            name TEXT,
            specialization TEXT,
            qualifications TEXT,
            experience_years INTEGER,
            consultation_fee REAL,
            languages_spoken TEXT,
            latitude REAL,
            longitude REAL,
            rating REAL,
            clinic_name TEXT,
            clinic_address TEXT
        );
        CREATE TABLE IF NOT EXISTS appointments (
            appointment_id TEXT PRIMARY KEY,
            user_id TEXT,
            doctor_id TEXT,
            appointment_date TEXT,
            status TEXT DEFAULT 'BOOKED',
            reason_for_visit TEXT,
            created_at TEXT
        );
        CREATE TABLE IF NOT EXISTS availability (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            doctor_id TEXT,
            date TEXT,
            start_time TEXT,
            end_time TEXT,
            is_available INTEGER DEFAULT 1,
            booked_by TEXT DEFAULT NULL
        );
        CREATE TABLE IF NOT EXISTS chat_messages (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            appointment_id TEXT,
            sender_type TEXT,
            content TEXT,
            timestamp TEXT
        );
    """)
    conn.commit()
    conn.close()
