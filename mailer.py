"""Sends the OTP emails from a Gmail account. SMTP_USER and SMTP_PASS (an App password) come from .env, which setup_email.py writes, or from Vercel's settings.
Email codes are off until EMAIL_OTP=1 is set there too (setup_email.py does it). On your laptop, while they are off, codes are printed in the server window."""
import os
import smtplib
import ssl
import threading
from email.message import EmailMessage
from email.utils import formataddr


def ready():
    """True when email codes are switched on. The demo never sends anything: its sample students have made-up addresses."""
    return os.environ.get("EMAIL_OTP") == "1" and bool(os.environ.get("SMTP_USER") and os.environ.get("SMTP_PASS")) and not os.environ.get("APP_DEMO")


def deliver(to, subject, body):
    """Send now. Raises OSError or smtplib.SMTPException when it does not work."""
    user = os.environ["SMTP_USER"]
    msg = EmailMessage()
    msg["Subject"], msg["To"] = subject, to
    msg["From"] = formataddr(("E-Learning Recommender", os.environ.get("SMTP_FROM") or user))
    msg.set_content(body)
    with smtplib.SMTP(os.environ.get("SMTP_HOST") or "smtp.gmail.com", int(os.environ.get("SMTP_PORT") or 587), timeout=15) as s:
        s.starttls(context=ssl.create_default_context())
        s.login(user, os.environ["SMTP_PASS"].replace(" ", ""))
        s.send_message(msg)


def _send(to, subject, body):
    try:
        deliver(to, subject, body)
        return True
    except (OSError, smtplib.SMTPException) as e:
        print(f"[mail] could not send: {type(e).__name__}", flush=True)      # no address and no code in the log
        return False


def send(to, subject, body, wait=False):
    """wait=True tells whether the email went out."""
    online = os.environ.get("VERCEL")
    if ready() and "@" in to:
        if online or wait:      # nothing may run after the answer online, so it is sent first
            return _send(to, subject, body)
        threading.Thread(target=_send, args=(to, subject, body), daemon=True).start()
        return True
    if not online:                          # a code must never end up in an online log
        print(f"\n[mail is not set up] To: {to}\n{subject}\n{body}\n", flush=True)
    return False
