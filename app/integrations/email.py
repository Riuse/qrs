import logging

import aiosmtplib
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
from email.mime.base import MIMEBase
from email import encoders

from app.core.config import settings

logger = logging.getLogger(__name__)


async def _send(msg: MIMEMultipart) -> None:
    try:
        await aiosmtplib.send(
            msg,
            hostname=settings.smtp_host,
            port=settings.smtp_port,
            username=settings.smtp_user or None,
            password=settings.smtp_password or None,
            start_tls=True,
        )
    except Exception as exc:
        logger.error("Failed to send email to %s: %s", msg["To"], exc)


async def send_qr_ticket(to_email: str, user_name: str, event_title: str, qr_png: bytes) -> None:
    msg = MIMEMultipart()
    msg["From"] = settings.smtp_from
    msg["To"] = to_email
    msg["Subject"] = f"Ваш QR-билет на «{event_title}»"

    body = MIMEText(
        f"Привет, {user_name}!\n\nВаш QR-билет на мероприятие «{event_title}» прикреплён к письму.\n\nПоказывайте его на входе.",
        "plain",
        "utf-8",
    )
    msg.attach(body)

    attachment = MIMEBase("image", "png")
    attachment.set_payload(qr_png)
    encoders.encode_base64(attachment)
    attachment.add_header("Content-Disposition", "attachment", filename="ticket.png")
    msg.attach(attachment)

    await _send(msg)


async def send_registration_confirmation(to_email: str, user_name: str, event_title: str) -> None:
    msg = MIMEMultipart()
    msg["From"] = settings.smtp_from
    msg["To"] = to_email
    msg["Subject"] = f"Регистрация на «{event_title}» подтверждена"

    body = MIMEText(
        f"Привет, {user_name}!\n\nВы успешно зарегистрировались на «{event_title}».\nQR-билет доступен в личном кабинете.",
        "plain",
        "utf-8",
    )
    msg.attach(body)
    await _send(msg)


async def send_order_status(to_email: str, user_name: str, order_id: int, status: str) -> None:
    msg = MIMEMultipart()
    msg["From"] = settings.smtp_from
    msg["To"] = to_email
    msg["Subject"] = f"Статус заказа #{order_id}: {status}"

    body = MIMEText(
        f"Привет, {user_name}!\n\nСтатус вашего заказа #{order_id} обновлён: {status}.",
        "plain",
        "utf-8",
    )
    msg.attach(body)
    await _send(msg)
