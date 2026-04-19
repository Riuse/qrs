from typing import Annotated

from fastapi import APIRouter, Depends
from fastapi.responses import Response
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.dependencies import get_current_user, require_role
from app.db.session import get_db
from app.modules.registrations.schemas import RegistrationRead, ScanRequest, ScanResult
from app.modules.registrations.service import RegistrationService, generate_qr_image_bytes

router = APIRouter(tags=["registrations"])


@router.post("/events/{event_id}/register", response_model=RegistrationRead, status_code=201)
async def register_for_event(
    event_id: int,
    db: Annotated[AsyncSession, Depends(get_db)],
    user=Depends(get_current_user),
):
    return await RegistrationService(db).register(user.id, event_id)


@router.get("/registrations/my", response_model=list[RegistrationRead])
async def my_registrations(
    db: Annotated[AsyncSession, Depends(get_db)],
    user=Depends(get_current_user),
):
    return await RegistrationService(db).get_user_registrations(user.id)


@router.get("/registrations/{registration_id}/qr")
async def get_qr_image(
    registration_id: int,
    db: Annotated[AsyncSession, Depends(get_db)],
    user=Depends(get_current_user),
):
    from fastapi import HTTPException, status
    from app.modules.registrations.models import Registration

    reg = await db.get(Registration, registration_id)
    if not reg or reg.user_id != user.id:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Registration not found")

    png = generate_qr_image_bytes(reg.qr_code)
    return Response(content=png, media_type="image/png")


@router.delete("/registrations/{registration_id}", status_code=204)
async def cancel_registration(
    registration_id: int,
    db: Annotated[AsyncSession, Depends(get_db)],
    user=Depends(get_current_user),
):
    await RegistrationService(db).cancel(registration_id, user.id)


@router.post("/registrations/scan", response_model=ScanResult)
async def scan_qr(
    data: ScanRequest,
    db: Annotated[AsyncSession, Depends(get_db)],
    user=Depends(require_role("organizer", "admin")),
):
    return await RegistrationService(db).scan(data.qr_code, user.id)
