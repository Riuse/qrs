from typing import Annotated

from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.dependencies import get_current_user, require_role
from app.db.session import get_db
from app.modules.auth.schemas import (
    LoginRequest,
    OrganizerCreate,
    OrganizerRead,
    TokenResponse,
    UserCreate,
    UserRead,
)
from app.modules.auth.service import AuthService

router = APIRouter(prefix="/auth", tags=["auth"])


@router.post("/register", response_model=UserRead, status_code=201)
async def register(data: UserCreate, db: Annotated[AsyncSession, Depends(get_db)]):
    return await AuthService(db).register(data)


@router.post("/login", response_model=TokenResponse)
async def login(data: LoginRequest, db: Annotated[AsyncSession, Depends(get_db)]):
    token = await AuthService(db).login(data.email, data.password)
    return TokenResponse(access_token=token)


@router.get("/me", response_model=UserRead)
async def me(user=Depends(get_current_user)):
    return user


@router.post("/organizer-profile", response_model=OrganizerRead, status_code=201)
async def create_organizer_profile(
    data: OrganizerCreate,
    db: Annotated[AsyncSession, Depends(get_db)],
    user=Depends(get_current_user),
):
    return await AuthService(db).create_organizer_profile(user, data)
