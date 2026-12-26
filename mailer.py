"""Sends OTP email. Needs SMTP settings in the .env file; without them codes are printed in the server window."""
import os
import smtplib
import threading
from email.message import EmailMessage


def ready():
    return bool(os.environ.get("SMTP_HOST") and os.environ.get("SMTP_USER"))


def _send(to, subject, body):
    msg = EmailMessage()
    msg["Subject"], msg["To"] = subject, to
    msg["From"] = os.environ.get("SMTP_FROM") or os.environ["SMTP_USER"]
    msg.set_content(body)
    try:
        with smtplib.SMTP(os.environ["SMTP_HOST"], int(os.environ.get("SMTP_PORT", "587")), timeout=20) as s:
            s.starttls()
            s.login(os.environ["SMTP_USER"], os.environ.get("SMTP_PASS", ""))
            s.send_message(msg)
    except (OSError, smtplib.SMTPException) as e:
        print(f"[mail] could not send to {to}: {e}", flush=True)


def send(to, subject, body):
    if ready() and "@" in to:
        threading.Thread(target=_send, args=(to, subject, body), daemon=True).start()
    else:
        print(f"\n[mail is not set up] To: {to}\n{subject}\n{body}\n", flush=True)
