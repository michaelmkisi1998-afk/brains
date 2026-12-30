import http.client
import json
import smtplib
from email.message import EmailMessage
from urllib.parse import unquote, urlsplit

from core.settings import settings

RESEND = "api.resend.com"


class NotSent(Exception):
    """The supplier's own words stay out of it, because they may hold the address of a person."""


def send(to: str, subject: str, body: str) -> None:
    """The live host lets no program use SMTP, so there it goes to Resend over https."""
    url = urlsplit(settings().mail_url.get_secret_value())
    if url.scheme == "https":
        return _by_resend(url.hostname or "", unquote(url.password or ""), to, subject, body)
    if url.scheme != "smtp" or url.username:
        raise NotSent("BRAINS_MAIL_URL must be Resend's, or smtp:// with no login on this PC")
    message = EmailMessage()
    message["From"], message["To"], message["Subject"] = settings().mail_from, to, subject
    message.set_content(body)
    with smtplib.SMTP(url.hostname or "", url.port or 25, timeout=20) as server:
        server.send_message(message)


def _by_resend(host: str, key: str, to: str, subject: str, body: str) -> None:
    if host != RESEND:
        raise NotSent("BRAINS_MAIL_URL names another host than Resend")
    mail = {"from": settings().mail_from, "to": [to], "subject": subject, "text": body}
    headers = {
        "Authorization": f"Bearer {key}",
        "Content-Type": "application/json",
        "User-Agent": "BRAINS/1",  # Resend refuses a program that gives no name.
    }
    line = http.client.HTTPSConnection(host, timeout=20)  # It follows no redirect with our key.
    try:
        line.request("POST", "/emails", json.dumps(mail), headers)
        status = line.getresponse().status
    finally:
        line.close()
    if status != 200:
        raise NotSent(f"Resend answered {status}")
