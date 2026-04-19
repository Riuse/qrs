from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel

from app.modules.registrations.models import RegistrationStatus


class RegistrationRead(BaseModel):
    model_config = {"from_attributes": True}

    id: int
    user_id: int
    event_id: int
    qr_code: str
    status: RegistrationStatus
    created_at: datetime


class ScanRequest(BaseModel):
    qr_code: str


class ScanResult(BaseModel):
    registration_id: int
    user_id: int
    event_id: int
    points_awarded: int
