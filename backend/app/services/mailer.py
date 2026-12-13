"""Security alert email over SMTP (stdlib). No-op unless configured."""
import smtplib
import ssl
from concurrent.futures import ThreadPoolExecutor
from email.message import EmailMessage

from app.config import settings, logger
from app.demo_policy import is_demo_email

_pool = ThreadPoolExecutor(max_workers=2, thread_name_prefix="mail")


def _deliver(recipient: str, subject: str, body: str) -> None:
    try:
        msg = EmailMessage()
        msg["From"], msg["To"], msg["Subject"] = settings.smtp_from, recipient, subject
        msg.set_content(body)
        context = ssl.create_default_context()
        if settings.smtp_port == 465:
            server = smtplib.SMTP_SSL(settings.smtp_host, 465, timeout=10, context=context)
        else:
            server = smtplib.SMTP(settings.smtp_host, settings.smtp_port, timeout=10)
        with server:
            if settings.smtp_port != 465:
                server.starttls(context=context)  # never send credentials in clear text
            if settings.smtp_username:
                server.login(settings.smtp_username, settings.smtp_password)
            server.send_message(msg)
    except Exception as exc:
        # Type only: SMTP errors can echo addresses or server banners.
        logger.error("security alert email failed: %s", type(exc).__name__)


def send_alert(recipients: list, subject: str, body: str) -> None:
    """Queue in the background so SMTP latency never delays a sign-in."""
    if not (settings.smtp_host and settings.smtp_from):
        return
    for recipient in {r for r in recipients if r and not is_demo_email(r)}:
        _pool.submit(_deliver, recipient, subject, body)
