from __future__ import annotations

from datetime import datetime
from typing import Optional

from pydantic import BaseModel, field_validator

from app.modules.events.models import EventStatus


class EventCreate(BaseModel):
    title: str
    description: Optional[str] = None
    date: datetime
    location: str
    city: Optional[str] = None
    topic: Optional[str] = None
    capacity: int

    @field_validator("capacity")
    @classmethod
    def capacity_positive(cls, v: int) -> int:
        if v <= 0:
            raise ValueError("capacity must be positive")
        return v


class EventUpdate(BaseModel):
    title: Optional[str] = None
    description: Optional[str] = None
    date: Optional[datetime] = None
    location: Optional[str] = None
    city: Optional[str] = None
    topic: Optional[str] = None
    capacity: Optional[int] = None
    status: Optional[EventStatus] = None


class EventRead(BaseModel):
    model_config = {"from_attributes": True}

    id: int
    organizer_id: int
    title: str
    description: Optional[str]
    date: datetime
    location: str
    city: Optional[str]
    topic: Optional[str]
    capacity: int
    status: EventStatus
    created_at: datetime
    registered_count: int = 0


class EventFilter(BaseModel):
    city: Optional[str] = None
    topic: Optional[str] = None
    date_from: Optional[datetime] = None
    date_to: Optional[datetime] = None
    status: Optional[EventStatus] = EventStatus.published
