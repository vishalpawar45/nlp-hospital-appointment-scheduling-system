import os
import smtplib
import logging
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText


def send_appointment_confirmation(patient_email, patient_name, doctor_name, appointment_date, appointment_id, reason):
    """Send appointment confirmation email or log when disabled.

    Reads configuration from environment variables:
    - EMAIL_ENABLED (default "false")
    - SMTP_SERVER (default "smtp.gmail.com")
    - SMTP_PORT (default 587)
    - SMTP_USERNAME
    - SMTP_PASSWORD
    - FROM_EMAIL

    Returns a dict with status: sent | skipped | failed
    """
    try:
        enabled = os.getenv("EMAIL_ENABLED", "false").lower()
        smtp_server = os.getenv("SMTP_SERVER", "smtp.gmail.com")
        smtp_port = int(os.getenv("SMTP_PORT", "587"))
        smtp_username = os.getenv("SMTP_USERNAME")
        smtp_password = os.getenv("SMTP_PASSWORD")
        from_email = os.getenv("FROM_EMAIL") or smtp_username

        if enabled != "true":
            logging.info("Email disabled - would send confirmation to %s for appointment %s", patient_email, appointment_id)
            logging.debug("Email payload: patient=%s doctor=%s date=%s reason=%s", patient_name, doctor_name, appointment_date, reason)
            return {"status": "skipped", "reason": "email disabled"}

        # Build message
        msg = MIMEMultipart("alternative")
        msg["Subject"] = "Appointment Confirmation"
        if from_email:
            msg["From"] = from_email
        msg["To"] = patient_email

        html = f"""<html><body>
<h2>Appointment Confirmed!</h2>
<p>Dear {patient_name},</p>
<p>Your appointment has been successfully booked.</p>
<table>
  <tr><td>Doctor</td><td>{doctor_name}</td></tr>
  <tr><td>Date & Time</td><td>{appointment_date}</td></tr>
  <tr><td>Reason</td><td>{reason}</td></tr>
  <tr><td>Appointment ID</td><td>{appointment_id}</td></tr>
</table>
<p>Please arrive 10 minutes early.</p>
<p>AI Healthcare Assistant Team</p>
</body></html>"""

        part = MIMEText(html, "html")
        msg.attach(part)

        # Send via SMTP
        server = smtplib.SMTP(smtp_server, smtp_port, timeout=30)
        server.ehlo()
        server.starttls()
        server.ehlo()
        if smtp_username and smtp_password:
            server.login(smtp_username, smtp_password)
        server.sendmail(from_email or smtp_username, [patient_email], msg.as_string())
        server.quit()

        logging.info("Sent appointment confirmation to %s", patient_email)
        return {"status": "sent"}

    except Exception as e:
        logging.exception("Failed to send appointment confirmation")
        return {"status": "failed", "error": str(e)}
