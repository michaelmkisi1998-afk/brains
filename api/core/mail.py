import smtplib
from email.message import EmailMessage
from urllib.parse import unquote, urlsplit

from core.settings import settings


def send(to: str, subject: str, body: str) -> None:
    url = urlsplit(settings().mail_url.get_secret_value())
    message = EmailMessage()
    message["From"], message["To"], message["Subject"] = settings().mail_from, to, subject
    message.set_content(body)
    secure = url.scheme == "smtps"
    client = smtplib.SMTP_SSL if secure else smtplib.SMTP
    with client(url.hostname or "", url.port or (465 if secure else 25), timeout=20) as server:
        if url.username:
            server.login(unquote(url.username), unquote(url.password or ""))
        server.send_message(message)
