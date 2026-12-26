"""Optional. Connects a Gmail account and switches email OTP on:  py setup_email.py
It asks for the Gmail address and an App password, sends one test email, and only then saves them in .env in this folder."""
import getpass
import os
import pathlib
import re
import smtplib

import mailer

ENV = pathlib.Path(__file__).with_name(".env")


def save(values, file=ENV):
    """Set these lines in .env and leave every other line as it is."""
    lines = file.read_text(encoding="utf-8").splitlines() if file.exists() else []
    lines = [x for x in lines if x.split("=", 1)[0].strip() not in values]
    file.write_text("\n".join(lines + [f"{k}={v}" for k, v in values.items()]) + "\n", encoding="utf-8")


def main():
    print("\nThis Gmail account will send the OTP emails. Students see its address, so a new Gmail made only for this app is best.")
    print("You need an App password for it (not your normal password):")
    print("  1. Turn on 2-Step Verification:  https://myaccount.google.com/security")
    print("  2. Make an App password:         https://myaccount.google.com/apppasswords\n")
    while True:
        user = input("Gmail address: ").strip().lower()
        if not re.fullmatch(r"[a-z0-9._%+-]+@[a-z0-9.-]+\.[a-z]{2,}", user):
            print("That does not look like an email address. Try again.\n")
            continue
        code = re.sub(r"\s", "", getpass.getpass("App password, 16 characters (it stays hidden while you type or paste): "))
        if not re.fullmatch(r"[A-Za-z0-9]{16}", code):
            print("An App password has exactly 16 characters. Your normal Gmail password does not work here. Try again.\n")
            continue
        values = {"SMTP_HOST": "smtp.gmail.com", "SMTP_PORT": "587", "SMTP_USER": user, "SMTP_PASS": code, "SMTP_FROM": "", "EMAIL_OTP": "1"}
        os.environ.update(values)
        print("Sending a test email...", flush=True)
        try:
            mailer.deliver(user, "Your app can send emails now", "This is the test email of your e-learning app. Students will now get their OTP from this address.")
        except smtplib.SMTPAuthenticationError:
            print("Gmail did not accept this address and App password. Check both and try again.\n")
            continue
        except (OSError, smtplib.SMTPException) as e:
            return print(f"Gmail could not be reached ({type(e).__name__}). Check the internet and run this again. Nothing was saved.")
        save(values)
        return print(f"\nDone. A test email was sent to {user}. Stop the app with Ctrl+C if it is running, and start it again:  py app.py")


if __name__ == "__main__":
    try:
        main()
    except (KeyboardInterrupt, EOFError):
        print("\nStopped. Nothing was changed.")
