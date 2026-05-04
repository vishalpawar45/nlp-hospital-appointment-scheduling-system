import re
import os

def remove_emoji(text):
    emoji_pattern = re.compile("["
        u"\U0001F600-\U0001F64F"
        u"\U0001F300-\U0001F5FF"
        u"\U0001F680-\U0001F6FF"
        u"\U0001F1E0-\U0001F1FF"
        u"\U00002702-\U000027B0"
        u"\U000024C2-\U0001F251"
        u"\U0001f926-\U0001f937"
        u"\U00010000-\U0010ffff"
        u"\u2640-\u2642"
        u"\u2600-\u2B55"
        u"\u200d"
        u"\u23cf"
        u"\u23e9"
        u"\u231a"
        u"\ufe0f"
        u"\u3030"
        "]+", flags=re.UNICODE)
    # Remove emoji
    text = emoji_pattern.sub('', text)
    
    # Specific fix for page_icon
    text = re.sub(r'page_icon=["\'].*?["\']', 'page_icon=None', text)
    
    return text

files = [
    "frontend/streamlit_main.py",
    "frontend/login_utils.py",
    "frontend/pages/1_home.py",
    "frontend/pages/2_symptom_checker.py",
    "frontend/pages/3_doctor_finder.py",
    "frontend/pages/4_appointments.py",
    "frontend/pages/5_chat.py",
    "frontend/pages/6_ai_assistant.py",
]

base_path = r"c:\Users\DELL\OneDrive\Desktop\SE\NLP-based-Hospital-Appointment-Scheduling-System"

for rel_path in files:
    filepath = os.path.join(base_path, rel_path)
    if not os.path.exists(filepath):
        print(f"File not found: {filepath}")
        continue
        
    with open(filepath, 'r', encoding='utf-8') as f:
        content = f.read()
    
    cleaned = remove_emoji(content)
    
    with open(filepath, 'w', encoding='utf-8') as f:
        f.write(cleaned)
    print(f"Cleaned: {filepath}")
