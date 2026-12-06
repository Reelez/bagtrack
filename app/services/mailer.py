"""SMTP delivery through the configured host (ADR-0004). Raises on any failure."""

import smtplib
from email.message import EmailMessage

from app.core.config import get_settings

SMTP_TIMEOUT_SECONDS = 2


def send_email(to_address: str, subject: str, body: str) -> None:
    """Send a plain-text message via `SMTP_HOST`:`SMTP_PORT` (MailHog in development).

    The caller decides what to do with the exception; this function never swallows it.
    """
    settings = get_settings()
    message = EmailMessage()
    message["From"] = settings.smtp_from
    message["To"] = to_address
    message["Subject"] = subject
    message.set_content(body)
    with smtplib.SMTP(
        settings.smtp_host, settings.smtp_port, timeout=SMTP_TIMEOUT_SECONDS
    ) as smtp:
        smtp.send_message(message)
