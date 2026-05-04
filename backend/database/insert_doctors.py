import sqlite3, os, uuid
from datetime import datetime, timedelta, date

DB_PATH = os.path.join(os.path.dirname(__file__), "healthcare.db")

doctors = [
    # General Physician
    ("doc-gp-001", "Dr. Priya Sharma", "General Physician", "MBBS,MD", 10, 500.0, "EN,HI,MR", 18.5204, 73.8567, 4.8, "Sharma Clinic", "FC Road, Pune"),
    ("doc-gp-002", "Dr. Rahul Desai", "General Physician", "MBBS,MD", 8, 450.0, "EN,HI", 18.5314, 73.8446, 4.6, "Desai Medical", "Kothrud, Pune"),
    ("doc-gp-003", "Dr. Sneha Kulkarni", "General Physician", "MBBS", 5, 400.0, "EN,HI,MR", 18.5089, 73.8259, 4.5, "City Clinic", "Deccan, Pune"),
    # Cardiologist
    ("doc-ca-001", "Dr. Anil Mehta", "Cardiologist", "MBBS,MD,DM Cardiology", 15, 1200.0, "EN,HI", 18.5204, 73.8567, 4.9, "Heart Care Center", "Camp, Pune"),
    ("doc-ca-002", "Dr. Sunita Joshi", "Cardiologist", "MBBS,MD,DM Cardiology", 12, 1000.0, "EN,HI,MR", 18.5400, 73.8800, 4.7, "Cardiac Institute", "Shivajinagar, Pune"),
    ("doc-ca-003", "Dr. Vikram Patil", "Cardiologist", "MBBS,MD", 9, 900.0, "EN,HI", 18.5600, 73.9000, 4.6, "Pulse Clinic", "Viman Nagar, Pune"),
    # Dermatologist
    ("doc-de-001", "Dr. Kavita Rao", "Dermatologist", "MBBS,MD Dermatology", 11, 800.0, "EN,HI", 18.5204, 73.8567, 4.8, "Skin Care Clinic", "MG Road, Pune"),
    ("doc-de-002", "Dr. Amol Nair", "Dermatologist", "MBBS,MD Dermatology", 7, 700.0, "EN,HI,MR", 18.5100, 73.8400, 4.6, "Glow Derma", "Aundh, Pune"),
    ("doc-de-003", "Dr. Pooja Iyer", "Dermatologist", "MBBS,DVD", 6, 650.0, "EN,HI", 18.5300, 73.8700, 4.5, "DermaCare", "Baner, Pune"),
    # Neurologist
    ("doc-ne-001", "Dr. Suresh Verma", "Neurologist", "MBBS,MD,DM Neurology", 18, 1500.0, "EN,HI", 18.5204, 73.8567, 4.9, "Brain & Spine Clinic", "Pune Station"),
    ("doc-ne-002", "Dr. Anjali Singh", "Neurologist", "MBBS,MD,DM Neurology", 14, 1400.0, "EN,HI,MR", 18.5450, 73.8650, 4.7, "Neuro Care", "Hadapsar, Pune"),
    ("doc-ne-003", "Dr. Ravi Kumar", "Neurologist", "MBBS,MD", 10, 1200.0, "EN,HI", 18.5550, 73.8850, 4.6, "Mind Clinic", "Kharadi, Pune"),
    # Orthopedic
    ("doc-or-001", "Dr. Manoj Gupta", "Orthopedic", "MBBS,MS Orthopedics", 16, 1000.0, "EN,HI", 18.5204, 73.8567, 4.8, "Bone & Joint Clinic", "Pune"),
    ("doc-or-002", "Dr. Deepa Wagh", "Orthopedic", "MBBS,MS Orthopedics", 12, 900.0, "EN,HI,MR", 18.5350, 73.8550, 4.7, "OrthoPlus", "Wakad, Pune"),
    ("doc-or-003", "Dr. Sachin More", "Orthopedic", "MBBS,MS", 8, 800.0, "EN,HI", 18.5150, 73.8350, 4.5, "Joint Care", "Pimpri, Pune"),
    # Gynecologist
    ("doc-gy-001", "Dr. Rekha Pandey", "Gynecologist", "MBBS,MD Gynecology", 14, 900.0, "EN,HI", 18.5204, 73.8567, 4.9, "Women Care Clinic", "Pune"),
    ("doc-gy-002", "Dr. Meena Bhosale", "Gynecologist", "MBBS,MD Gynecology", 10, 800.0, "EN,HI,MR", 18.5250, 73.8450, 4.7, "Maternity Center", "Katraj, Pune"),
    ("doc-gy-003", "Dr. Lata Shinde", "Gynecologist", "MBBS,DGO", 7, 700.0, "EN,HI,MR", 18.5050, 73.8150, 4.6, "Stree Clinic", "Sinhagad Road, Pune"),
    # Pediatrician
    ("doc-pe-001", "Dr. Rajesh Shah", "Pediatrician", "MBBS,MD Pediatrics", 13, 700.0, "EN,HI", 18.5204, 73.8567, 4.8, "Child Care Center", "Pune"),
    ("doc-pe-002", "Dr. Usha Tiwari", "Pediatrician", "MBBS,MD Pediatrics", 9, 600.0, "EN,HI,MR", 18.5380, 73.8480, 4.7, "Kids Clinic", "Chinchwad, Pune"),
    ("doc-pe-003", "Dr. Nitin Deshpande", "Pediatrician", "MBBS,DCH", 6, 550.0, "EN,HI,MR", 18.5480, 73.8680, 4.5, "Little Stars", "Akurdi, Pune"),
    # Psychiatrist
    ("doc-ps-001", "Dr. Alka Mathur", "Psychiatrist", "MBBS,MD Psychiatry", 15, 1200.0, "EN,HI", 18.5204, 73.8567, 4.8, "Mind Wellness", "Pune"),
    ("doc-ps-002", "Dr. Rohit Chavan", "Psychiatrist", "MBBS,MD Psychiatry", 11, 1000.0, "EN,HI,MR", 18.5300, 73.8600, 4.6, "Mental Health Clinic", "Shivane, Pune"),
    # Ophthalmologist
    ("doc-op-001", "Dr. Smita Pawar", "Ophthalmologist", "MBBS,MS Ophthalmology", 12, 800.0, "EN,HI,MR", 18.5204, 73.8567, 4.8, "Eye Care Center", "Pune"),
    ("doc-op-002", "Dr. Ganesh Naik", "Ophthalmologist", "MBBS,DO", 9, 700.0, "EN,HI", 18.5420, 73.8620, 4.6, "Vision Clinic", "Nigdi, Pune"),
    # ENT Specialist
    ("doc-en-001", "Dr. Harish Jain", "ENT Specialist", "MBBS,MS ENT", 13, 800.0, "EN,HI", 18.5204, 73.8567, 4.7, "ENT Plus", "Pune"),
    ("doc-en-002", "Dr. Varsha Kulkarni", "ENT Specialist", "MBBS,DLO", 8, 700.0, "EN,HI,MR", 18.5320, 73.8520, 4.5, "Ear Nose Throat Clinic", "Hadapsar, Pune"),
    # Gastroenterologist
    ("doc-ga-001", "Dr. Prakash Rane", "Gastroenterologist", "MBBS,MD,DM Gastro", 17, 1500.0, "EN,HI", 18.5204, 73.8567, 4.9, "Gastro Care", "Pune"),
    ("doc-ga-002", "Dr. Nanda Gokhale", "Gastroenterologist", "MBBS,MD", 11, 1200.0, "EN,HI,MR", 18.5260, 73.8460, 4.7, "Digestive Health", "Kondhwa, Pune"),
    # Urologist
    ("doc-ur-001", "Dr. Sandip Mane", "Urologist", "MBBS,MS,MCh Urology", 14, 1200.0, "EN,HI", 18.5204, 73.8567, 4.8, "Urology Center", "Pune"),
    ("doc-ur-002", "Dr. Prashant Gore", "Urologist", "MBBS,MS", 9, 1000.0, "EN,HI,MR", 18.5360, 73.8560, 4.6, "Kidney Clinic", "Ambegaon, Pune"),
    # Endocrinologist
    ("doc-end-001", "Dr. Madhuri Apte", "Endocrinologist", "MBBS,MD,DM Endocrinology", 16, 1400.0, "EN,HI", 18.5204, 73.8567, 4.9, "Diabetes & Hormone Clinic", "Pune"),
    ("doc-end-002", "Dr. Sanjay Pol", "Endocrinologist", "MBBS,MD", 10, 1100.0, "EN,HI,MR", 18.5270, 73.8470, 4.6, "Thyroid Care", "Warje, Pune"),
    # Pulmonologist
    ("doc-pu-001", "Dr. Ashok Bondre", "Pulmonologist", "MBBS,MD Pulmonology", 15, 1200.0, "EN,HI", 18.5204, 73.8567, 4.8, "Lung Care Center", "Pune"),
    ("doc-pu-002", "Dr. Jayashri Kale", "Pulmonologist", "MBBS,MD", 9, 1000.0, "EN,HI,MR", 18.5340, 73.8540, 4.6, "Respiratory Clinic", "Dhayari, Pune"),
    # Dentist
    ("doc-dn-001", "Dr. Milind Sathe", "Dentist", "BDS,MDS", 12, 600.0, "EN,HI,MR", 18.5204, 73.8567, 4.7, "Smile Dental Clinic", "Pune"),
    ("doc-dn-002", "Dr. Archana Datar", "Dentist", "BDS,MDS Orthodontics", 8, 500.0, "EN,HI,MR", 18.5290, 73.8490, 4.5, "Pearl Dentistry", "Bibwewadi, Pune"),
    ("doc-dn-003", "Dr. Kedar Joshi", "Dentist", "BDS", 5, 400.0, "EN,HI", 18.5390, 73.8590, 4.4, "Tooth Care", "Dhanori, Pune"),
]

def insert_doctors():
    conn = sqlite3.connect(DB_PATH)
    cur = conn.cursor()
    inserted = 0
    for d in doctors:
        try:
            cur.execute("""INSERT OR IGNORE INTO doctors 
                (doctor_id, name, specialization, qualifications, experience_years,
                 consultation_fee, languages_spoken, latitude, longitude, rating,
                 clinic_name, clinic_address)
                VALUES (?,?,?,?,?,?,?,?,?,?,?,?)""", d)
            if cur.rowcount > 0:
                inserted += 1
                # Add slots for next 7 days
                for day_offset in range(7):
                    slot_date = (date.today() + timedelta(days=day_offset)).isoformat()
                    for start, end in [("09:00","09:30"),("11:00","11:30"),("14:00","14:30"),("16:00","16:30")]:
                        cur.execute("""INSERT INTO availability 
                            (doctor_id, date, start_time, end_time, is_available, booked_by)
                            VALUES (?,?,?,?,1,NULL)""", (d[0], slot_date, start, end))
        except Exception as e:
            print(f"Skip {d[1]}: {e}")
    conn.commit()
    conn.close()
    print(f"Inserted {inserted} new doctors with availability slots")

if __name__ == "__main__":
    insert_doctors()
