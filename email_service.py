import os
import smtplib
from email.message import EmailMessage
from typing import Optional


def send_email(to_email: str, subject: str, body: str, *, reply_to: Optional[str] = None) -> None:
    """Send a plain-text email using SMTP settings from environment variables.

    Required env vars:
    - SMTP_HOST
    - SMTP_PORT
    - SMTP_USER
    - SMTP_PASSWORD
    - SMTP_FROM (displayed From address)
    """
    host = os.getenv("SMTP_HOST")
    port = int(os.getenv("SMTP_PORT", "587"))
    user = os.getenv("SMTP_USER")
    password = os.getenv("SMTP_PASSWORD")
    from_addr = os.getenv("SMTP_FROM", user or "no-reply@example.com")

    if not (host and user and password):
        # In development we fail silently to avoid breaking the app.
        # You can log or raise here if you prefer strict behavior.
        print("[email_service] SMTP not fully configured. Email not sent.")
        return

    msg = EmailMessage()
    msg["Subject"] = subject
    msg["From"] = from_addr
    msg["To"] = to_email
    if reply_to:
        msg["Reply-To"] = reply_to
    msg.set_content(body)

    with smtplib.SMTP(host, port) as server:
        server.starttls()
        server.login(user, password)
        server.send_message(msg)
