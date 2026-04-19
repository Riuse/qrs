"""
Сервисный слой модуля событий (митапов).

Реализует CRUD-операции для событий с поддержкой Redis-кэширования
списков и автоматической инвалидацией кэша при изменениях.
"""
from __future__ import annotations

import json
from datetime import datetime, timezone

from fastapi import HTTPException, status
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.events.models import Event, EventStatus
from app.modules.events.schemas import EventCreate, EventFilter, EventRead, EventUpdate
from app.modules.registrations.models import Registration, RegistrationStatus


class EventService:
    """
    Сервис управления событиями с Redis-кэшированием.

    Attributes:
        db: Асинхронная сессия SQLAlchemy.
        redis: Клиент Redis. При None кэш отключён (graceful degradation).
        CACHE_TTL: Время жизни кэша списка событий в секундах.
    """

    CACHE_TTL = 60

    def __init__(self, db: AsyncSession, redis=None) -> None:
        self.db = db
        self.redis = redis

    async def create(self, organizer_id: int, data: EventCreate) -> Event:
        """
        Создаёт новое событие и инвалидирует Redis-кэш списков.

        Args:
            organizer_id: ID организатора-создателя.
            data: Данные события (title, date, location, capacity и др.).

        Returns:
            Созданный объект Event со статусом draft.
        """
        event = Event(organizer_id=organizer_id, **data.model_dump())
        self.db.add(event)
        await self.db.commit()
        await self.db.refresh(event)
        await self._invalidate_list_cache()
        return event

    async def get_or_404(self, event_id: int) -> Event:
        """
        Получает событие по ID или выбрасывает HTTP 404.

        Args:
            event_id: ID события.

        Returns:
            Объект Event.

        Raises:
            HTTPException(404): Если событие не найдено.
        """
        event = await self.db.get(Event, event_id)
        if not event:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Event not found")
        return event

    async def list_events(self, filters: EventFilter) -> list[EventRead]:
        """
        Возвращает список событий с фильтрацией.

        Результат кэшируется в Redis по ключу ``events:list:{filters_json}``.
        При наличии кэша возвращает данные из Redis без обращения к БД.
        К каждому событию добавляется поле registered_count.

        Args:
            filters: Параметры фильтрации (city, topic, date_from, date_to, status).

        Returns:
            Список объектов EventRead с актуальным количеством регистраций.
        """
        cache_key = f"events:list:{filters.model_dump_json()}"
        if self.redis:
            cached = await self.redis.get(cache_key)
            if cached:
                return [EventRead.model_validate(item) for item in json.loads(cached)]

        q = select(Event)
        if filters.status:
            q = q.where(Event.status == filters.status)
        if filters.city:
            q = q.where(Event.city == filters.city)
        if filters.topic:
            q = q.where(Event.topic == filters.topic)
        if filters.date_from:
            q = q.where(Event.date >= filters.date_from)
        if filters.date_to:
            q = q.where(Event.date <= filters.date_to)
        q = q.order_by(Event.date)

        result = await self.db.execute(q)
        events = result.scalars().all()

        event_ids = [e.id for e in events]
        counts: dict[int, int] = {}
        if event_ids:
            cnt_result = await self.db.execute(
                select(Registration.event_id, func.count(Registration.id))
                .where(
                    Registration.event_id.in_(event_ids),
                    Registration.status == RegistrationStatus.active,
                )
                .group_by(Registration.event_id)
            )
            counts = dict(cnt_result.all())

        reads = [EventRead.model_validate({**e.__dict__, "registered_count": counts.get(e.id, 0)}) for e in events]

        if self.redis:
            await self.redis.set(cache_key, json.dumps([r.model_dump(mode="json") for r in reads]), ex=self.CACHE_TTL)

        return reads

    async def update(self, event_id: int, organizer_id: int, data: EventUpdate) -> Event:
        """
        Обновляет событие. Разрешено только владельцу и только до начала.

        Args:
            event_id: ID события.
            organizer_id: ID организатора (для проверки владения).
            data: Поля для обновления (все опциональны).

        Returns:
            Обновлённый объект Event.

        Raises:
            HTTPException(403): Если событие принадлежит другому организатору.
            HTTPException(400): Если событие уже началось.
        """
        event = await self.get_or_404(event_id)
        if event.organizer_id != organizer_id:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Not your event")
        if event.date <= datetime.now(timezone.utc) and event.status != EventStatus.draft:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Cannot edit a started event")

        for field, value in data.model_dump(exclude_none=True).items():
            setattr(event, field, value)
        await self.db.commit()
        await self.db.refresh(event)
        await self._invalidate_list_cache()
        return event

    async def delete(self, event_id: int, organizer_id: int) -> None:
        """
        Удаляет событие и все связанные регистрации (cascade).

        Args:
            event_id: ID события.
            organizer_id: ID организатора (для проверки владения).

        Raises:
            HTTPException(403): Если событие принадлежит другому организатору.
        """
        event = await self.get_or_404(event_id)
        if event.organizer_id != organizer_id:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Not your event")
        await self.db.delete(event)
        await self.db.commit()
        await self._invalidate_list_cache()

    async def _invalidate_list_cache(self) -> None:
        """Удаляет все ключи кэша списков событий из Redis."""
        if self.redis:
            keys = await self.redis.keys("events:list:*")
            if keys:
                await self.redis.delete(*keys)
