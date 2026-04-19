from __future__ import annotations

from typing import Annotated, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.dependencies import get_current_user, require_role
from app.db.session import get_db
from app.integrations.redis import get_redis
from app.modules.auth.models import Organizer
from app.modules.events.schemas import EventCreate, EventFilter, EventRead, EventUpdate
from app.modules.events.service import EventService

router = APIRouter(prefix="/events", tags=["events"])


async def get_service(db: Annotated[AsyncSession, Depends(get_db)], redis=Depends(get_redis)):
    return EventService(db, redis)


@router.get("", response_model=list)
async def list_events(
    city: Optional[str] = Query(None),
    topic: Optional[str] = Query(None),
    date_from: Optional[str] = Query(None),
    date_to: Optional[str] = Query(None),
    service: EventService = Depends(get_service),
):
    filters = EventFilter(city=city, topic=topic, date_from=date_from, date_to=date_to)
    return await service.list_events(filters)


@router.get("/{event_id}", response_model=EventRead)
async def get_event(event_id: int, service: EventService = Depends(get_service)):
    event = await service.get_or_404(event_id)
    return EventRead.model_validate({**event.__dict__, "registered_count": 0})


@router.post("", response_model=EventRead, status_code=201)
async def create_event(
    data: EventCreate,
    db: Annotated[AsyncSession, Depends(get_db)],
    service: EventService = Depends(get_service),
    user=Depends(require_role("organizer", "admin")),
):
    result = await db.execute(select(Organizer).where(Organizer.user_id == user.id))
    organizer = result.scalar_one_or_none()
    if not organizer:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Organizer profile not found")
    event = await service.create(organizer.id, data)
    return EventRead.model_validate({**event.__dict__, "registered_count": 0})


@router.put("/{event_id}", response_model=EventRead)
async def update_event(
    event_id: int,
    data: EventUpdate,
    db: Annotated[AsyncSession, Depends(get_db)],
    service: EventService = Depends(get_service),
    user=Depends(require_role("organizer", "admin")),
):
    result = await db.execute(select(Organizer).where(Organizer.user_id == user.id))
    organizer = result.scalar_one_or_none()
    if not organizer:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Organizer profile not found")
    event = await service.update(event_id, organizer.id, data)
    return EventRead.model_validate({**event.__dict__, "registered_count": 0})


@router.delete("/{event_id}", status_code=204)
async def delete_event(
    event_id: int,
    db: Annotated[AsyncSession, Depends(get_db)],
    service: EventService = Depends(get_service),
    user=Depends(require_role("organizer", "admin")),
):
    result = await db.execute(select(Organizer).where(Organizer.user_id == user.id))
    organizer = result.scalar_one_or_none()
    if not organizer:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Organizer profile not found")
    await service.delete(event_id, organizer.id)
