# utils/email_service.py
import smtplib
from email.mime.text import MIMEText
from string import Template
import os

def send_otp_email(to_email, otp):
    sender_email = os.getenv("SMTP_EMAIL")
    sender_password = os.getenv("SMTP_PASSWORD")

    # Read and render template
    with open("templates/email_otp.html", "r", encoding="utf-8") as f:
        template = Template(f.read())
    
    html_body = template.substitute(OTP=otp)

    msg = MIMEText(html_body, "html")
    msg["Subject"] = "Your Pragya Verse OTP - Complete Your Login"
    msg["From"] = sender_email
    msg["To"] = to_email

    try:
        with smtplib.SMTP_SSL("smtp.gmail.com", 465) as server:
            server.login(sender_email, sender_password)
            server.send_message(msg)
        print(f"OTP email sent to {to_email}")
    except Exception as e:
        print(f"Failed to send email: {e}")