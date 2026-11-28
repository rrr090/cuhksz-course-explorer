"""Send the login code: console (dev), SMTP, or Brevo's HTTP API (free hosts often block SMTP)."""
from __future__ import annotations

import smtplib
import ssl
from email.message import EmailMessage

import requests

SUBJECT = "Your CUHK-SZ Course Explorer login code"


def body(code: str) -> str:
    return (f"Your login code is {code}\n\nIt expires in 10 minutes. "
            "If you did not ask for it, ignore this email.\n\n— CUHK-SZ Course Explorer (student project)")


def send_code(settings, email: str, code: str, log=print) -> None:
    mode = settings.mail
    if mode == "console":
        log(f"[login code] {email}: {code}")
        return
    if mode == "smtp":
        s = settings.smtp
        msg = EmailMessage()
        msg["From"], msg["To"], msg["Subject"] = settings.mail_from or s["user"], email, SUBJECT
        msg.set_content(body(code))
        if s["port"] == 465:
            with smtplib.SMTP_SSL(s["host"], s["port"], context=ssl.create_default_context(), timeout=20) as srv:
                srv.login(s["user"], s["password"])
                srv.send_message(msg)
        else:
            with smtplib.SMTP(s["host"], s["port"], timeout=20) as srv:
                srv.starttls(context=ssl.create_default_context())
                srv.login(s["user"], s["password"])
                srv.send_message(msg)
        return
    if mode == "brevo":
        r = requests.post(
            "https://api.brevo.com/v3/smtp/email",
            headers={"api-key": settings.brevo_key, "accept": "application/json"},
            json={"sender": {"email": settings.mail_from, "name": "CUHK-SZ Course Explorer"},
                  "to": [{"email": email}], "subject": SUBJECT, "textContent": body(code)},
            timeout=20,
        )
        r.raise_for_status()
        return
    raise ValueError(f"unknown COURSES_MAIL mode: {mode}")
