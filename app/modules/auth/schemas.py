from __future__ import annotations

from datetime import datetime
from typing import Optional

from pydantic import BaseModel, EmailStr

from app.modules.auth.models import UserRole


class UserCreate(BaseModel):
    name: str
    email: EmailStr
    password: str


class UserRead(BaseModel):
    model_config = {"from_attributes": True}

    id: int
    name: str
    email: EmailStr
    role: UserRole
    points: int
    created_at: datetime


class LoginRequest(BaseModel):
    email: EmailStr
    password: str


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"


class OrganizerCreate(BaseModel):
    display_name: str
    organization: Optional[str] = None


class OrganizerRead(BaseModel):
    model_config = {"from_attributes": True}

    id: int
    user_id: int
    display_name: str
    organization: Optional[str]
