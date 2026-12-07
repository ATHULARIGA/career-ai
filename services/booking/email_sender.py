import json
import os
import re
import smtplib
import urllib.error
import urllib.request
from email.mime.text import MIMEText


def _strip_header_crlf(val: str) -> str:
    return re.sub(r"[\r\n]+", " ", str(val or "")).strip()


def send_mail(to, link=None, subject=None, body=None):
    clean_to = _strip_header_crlf(to)
    default_subject = "Mock Interview Booking"
    clean_subject = _strip_header_crlf(subject or default_subject)
    default_body = f"""
Your Mock Interview is Scheduled!

Join Here:
{link or "Link unavailable"}
"""

    msg = MIMEText(body or default_body)
    msg['Subject'] = clean_subject
    smtp_user = _strip_header_crlf(os.getenv("SMTP_USER") or "")
    smtp_pass = os.getenv("SMTP_PASS") or ""
    smtp_host = _strip_header_crlf(os.getenv("SMTP_HOST") or "smtp-relay.brevo.com")
    smtp_port = int(os.getenv("SMTP_PORT") or 587)
    brevo_api_key = (os.getenv("BREVO_API_KEY") or "").strip()
    sender_email = _strip_header_crlf(os.getenv("SENDER_EMAIL") or smtp_user)
    sender_name = _strip_header_crlf(os.getenv("SENDER_NAME") or "ResuMate")

    if brevo_api_key and sender_email:
        payload = {
            "sender": {"name": sender_name, "email": sender_email},
            "to": [{"email": clean_to}],
            "subject": clean_subject,
            "textContent": body or default_body,
        }
        req = urllib.request.Request(
            "https://api.brevo.com/v3/smtp/email",
            data=json.dumps(payload).encode("utf-8"),
            method="POST",
            headers={
                "accept": "application/json",
                "api-key": brevo_api_key,
                "content-type": "application/json",
            },
        )
        try:
            with urllib.request.urlopen(req, timeout=20) as resp:
                if 200 <= resp.status < 300:
                    print("MAIL SENT (BREVO API)")
                    return True
                print("MAIL ERROR (BREVO API):", resp.status)
        except urllib.error.HTTPError as e:
            error_body = ""
            try:
                error_body = e.read().decode("utf-8")
            except Exception:
                pass
            print("MAIL ERROR (BREVO API):", e.code, error_body)
        except Exception as e:
            print("MAIL ERROR (BREVO API):", e)

    if not smtp_user or not smtp_pass:
        print("MAIL ERROR: Missing SMTP credentials and Brevo API send failed/unavailable.")
        return False

    msg['From'] = f"{sender_name} <{sender_email}>" if sender_email else smtp_user
    msg['To'] = clean_to

    try:
        server = smtplib.SMTP(smtp_host, smtp_port, timeout=20)
        server.starttls()
        server.login(smtp_user, smtp_pass)
        server.send_message(msg)
        server.quit()
        print("MAIL SENT")
        return True
    except Exception as e:
        print("MAIL ERROR:", e)
        return False
