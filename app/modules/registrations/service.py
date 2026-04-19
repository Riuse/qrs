"""
Сервисный слой модуля регистраций и QR-кодов.

Реализует регистрацию участников на события, генерацию уникальных
HMAC-подписанных QR-токенов, сканирование QR и начисление баллов.
"""
from __future__ import annotations

import hashlib
import hmac
import io
import uuid
from datetime import datetime, timedelta, timezone

from fastapi import HTTPException, status
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.modules.events.models import Event, EventStatus
from app.modules.registrations.models import Registration, RegistrationStatus
from app.modules.registrations.schemas import ScanResult


def _generate_qr_token(user_id: int, event_id: int) -> str:
    """
    Генерирует уникальный HMAC-SHA256 подписанный токен для QR-кода.

    Формат токена: ``{user_id}:{event_id}:{nonce}:{hmac_signature}``

    Каждый токен уникален благодаря случайному nonce (uuid4 hex).
    Подпись предотвращает подделку: изменение любого поля делает
    токен невалидным при верификации.

    Args:
        user_id: ID пользователя-участника.
        event_id: ID события.

    Returns:
        Подписанная строка токена для кодирования в QR.

    Example:
        >>> token = _generate_qr_token(1, 42)
        >>> result = _verify_qr_token(token)
        >>> assert result == (1, 42)
    """
    nonce = uuid.uuid4().hex
    raw = f"{user_id}:{event_id}:{nonce}"
    sig = hmac.new(settings.jwt_secret.encode(), raw.encode(), hashlib.sha256).hexdigest()
    return f"{raw}:{sig}"


def _verify_qr_token(token: str) -> tuple[int, int] | None:
    """
    Верифицирует HMAC-подпись QR-токена и извлекает данные.

    Args:
        token: Строка токена из QR-кода.

    Returns:
        Кортеж (user_id, event_id) если подпись валидна,
        None если токен невалиден или подпись не совпадает.
    """
    parts = token.split(":")
    if len(parts) != 4:
        return None
    user_id_s, event_id_s, nonce, sig = parts
    raw = f"{user_id_s}:{event_id_s}:{nonce}"
    expected = hmac.new(settings.jwt_secret.encode(), raw.encode(), hashlib.sha256).hexdigest()
    if not hmac.compare_digest(sig, expected):
        return None
    return int(user_id_s), int(event_id_s)


def generate_qr_image_bytes(token: str) -> bytes:
    """
    Генерирует QR-код в формате PNG из строки токена.

    Использует библиотеку segno с уровнем коррекции ошибок H (30%),
    масштаб 8x (подходит для печати и отображения на экране).

    Args:
        token: Строка данных для кодирования в QR.

    Returns:
        PNG-изображение QR-кода в виде байтовой строки.
    """
    import segno

    qr = segno.make_qr(token, error="H")
    buf = io.BytesIO()
    qr.save(buf, kind="png", scale=8)
    return buf.getvalue()


class RegistrationService:
    """
    Сервис регистрации участников на события и QR-сканирования.

    Attributes:
        db: Асинхронная сессия SQLAlchemy.
    """

    def __init__(self, db: AsyncSession) -> None:
        self.db = db

    async def register(self, user_id: int, event_id: int) -> Registration:
        """
        Регистрирует пользователя на событие и генерирует QR-токен.

        Выполняет последовательные проверки:

        1. Событие существует и имеет статус published
        2. Пользователь ещё не зарегистрирован на это событие
        3. Количество активных регистраций не превышает capacity

        Args:
            user_id: ID участника.
            event_id: ID события.

        Returns:
            Созданная регистрация с HMAC-подписанным QR-токеном.

        Raises:
            HTTPException(404): Событие не найдено.
            HTTPException(400): Событие не опубликовано.
            HTTPException(409): Дублирующаяся регистрация или нет мест.
        """
        event = await self.db.get(Event, event_id)
        if not event:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Event not found")
        if event.status != EventStatus.published:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Event is not open for registration")

        existing = await self.db.execute(
            select(Registration).where(
                Registration.user_id == user_id,
                Registration.event_id == event_id,
                Registration.status == RegistrationStatus.active,
            )
        )
        if existing.scalar_one_or_none():
            raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Already registered")

        cnt = await self.db.execute(
            select(func.count(Registration.id)).where(
                Registration.event_id == event_id,
                Registration.status == RegistrationStatus.active,
            )
        )
        if cnt.scalar() >= event.capacity:
            raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Event is full")

        token = _generate_qr_token(user_id, event_id)
        reg = Registration(user_id=user_id, event_id=event_id, qr_code=token)
        self.db.add(reg)
        await self.db.commit()
        await self.db.refresh(reg)
        return reg

    async def cancel(self, registration_id: int, user_id: int) -> None:
        """
        Отменяет регистрацию участника.

        Отмена запрещена менее чем за 2 часа до начала события.

        Args:
            registration_id: ID регистрации.
            user_id: ID пользователя (для проверки владения).

        Raises:
            HTTPException(400): Менее 2 ч до события или регистрация неактивна.
            HTTPException(404): Регистрация не найдена или принадлежит другому.
        """
        reg = await self.db.get(Registration, registration_id)
        if not reg or reg.user_id != user_id:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Registration not found")
        if reg.status != RegistrationStatus.active:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Registration is not active")

        event = await self.db.get(Event, reg.event_id)
        deadline = event.date - timedelta(hours=2)
        if datetime.now(timezone.utc) >= deadline:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Cannot cancel less than 2 hours before the event",
            )

        reg.status = RegistrationStatus.cancelled
        await self.db.commit()

    async def scan(self, qr_code: str, organizer_user_id: int) -> ScanResult:
        """
        Обрабатывает сканирование QR-кода организатором.

        Последовательность действий:

        1. Верификация HMAC-подписи токена
        2. Проверка, что событие принадлежит данному организатору
        3. Поиск активной регистрации (status=active)
        4. Перевод статуса регистрации → attended
        5. Начисление баллов: user.points += POINTS_PER_VISIT

        Args:
            qr_code: Строка QR-кода, считанная сканером.
            organizer_user_id: ID пользователя-организатора.

        Returns:
            ScanResult с количеством начисленных баллов.

        Raises:
            HTTPException(400): Невалидный или подделанный QR-код.
            HTTPException(403): Событие принадлежит другому организатору.
            HTTPException(404): Активная регистрация не найдена.
        """
        parsed = _verify_qr_token(qr_code)
        if not parsed:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid QR code")

        user_id, event_id = parsed

        from app.modules.auth.models import Organizer
        from sqlalchemy import select as _select

        org_result = await self.db.execute(_select(Organizer).where(Organizer.user_id == organizer_user_id))
        organizer = org_result.scalar_one_or_none()
        if not organizer:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Not an organizer")

        event = await self.db.get(Event, event_id)
        if not event or event.organizer_id != organizer.id:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Event does not belong to you")

        reg_result = await self.db.execute(
            select(Registration).where(
                Registration.user_id == user_id,
                Registration.event_id == event_id,
                Registration.status == RegistrationStatus.active,
            )
        )
        reg = reg_result.scalar_one_or_none()
        if not reg:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Active registration not found")

        reg.status = RegistrationStatus.attended

        from app.modules.auth.models import User

        user = await self.db.get(User, user_id)
        user.points += settings.points_per_visit

        await self.db.commit()

        return ScanResult(
            registration_id=reg.id,
            user_id=user_id,
            event_id=event_id,
            points_awarded=settings.points_per_visit,
        )

    async def get_user_registrations(self, user_id: int) -> list[Registration]:
        """
        Возвращает все регистрации пользователя, отсортированные по дате создания.

        Args:
            user_id: ID пользователя.

        Returns:
            Список объектов Registration (все статусы).
        """
        result = await self.db.execute(
            select(Registration).where(Registration.user_id == user_id).order_by(Registration.created_at.desc())
        )
        return list(result.scalars().all())
