from __future__ import annotations

from typing import Annotated, List, Optional

from fastapi import APIRouter, Depends, Query, UploadFile
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.dependencies import get_current_user, require_role
from app.db.session import get_db
from app.integrations.redis import get_redis
from app.integrations.s3 import get_s3
from app.modules.merch.schemas import (
    MerchItemCreate,
    MerchItemRead,
    MerchItemUpdate,
    OrderCreate,
    OrderRead,
)
from app.modules.merch.service import MerchService

router = APIRouter(tags=["merch"])


async def get_service(
    db: Annotated[AsyncSession, Depends(get_db)],
    redis=Depends(get_redis),
    s3=Depends(get_s3),
):
    return MerchService(db, redis, s3)


# ── Merch items ────────────────────────────────────────────────────────────────

@router.get("/merch", response_model=List[MerchItemRead])
async def list_merch(
    category: Optional[str] = Query(None),
    service: MerchService = Depends(get_service),
):
    return await service.list_items(category)


@router.get("/merch/{item_id}", response_model=MerchItemRead)
async def get_merch_item(item_id: int, service: MerchService = Depends(get_service)):
    return await service.get_or_404(item_id)


@router.post("/merch", response_model=MerchItemRead, status_code=201)
async def create_merch_item(
    data: MerchItemCreate,
    service: MerchService = Depends(get_service),
    _user=Depends(require_role("organizer", "admin")),
):
    return await service.create_item(data)


@router.put("/merch/{item_id}", response_model=MerchItemRead)
async def update_merch_item(
    item_id: int,
    data: MerchItemUpdate,
    service: MerchService = Depends(get_service),
    _user=Depends(require_role("organizer", "admin")),
):
    return await service.update_item(item_id, data)


@router.delete("/merch/{item_id}", status_code=204)
async def delete_merch_item(
    item_id: int,
    service: MerchService = Depends(get_service),
    _user=Depends(require_role("organizer", "admin")),
):
    await service.delete_item(item_id)


@router.post("/merch/{item_id}/image", response_model=MerchItemRead)
async def upload_merch_image(
    item_id: int,
    file: UploadFile,
    service: MerchService = Depends(get_service),
    _user=Depends(require_role("organizer", "admin")),
):
    content = await file.read()
    return await service.upload_image(item_id, content, file.content_type or "image/jpeg")


# ── Orders ─────────────────────────────────────────────────────────────────────

@router.post("/orders", response_model=OrderRead, status_code=201)
async def create_order(
    data: OrderCreate,
    service: MerchService = Depends(get_service),
    user=Depends(get_current_user),
):
    return await service.create_order(user.id, data)


@router.get("/orders/my", response_model=List[OrderRead])
async def my_orders(
    service: MerchService = Depends(get_service),
    user=Depends(get_current_user),
):
    return await service.get_user_orders(user.id)


@router.get("/orders/{order_id}", response_model=OrderRead)
async def get_order(
    order_id: int,
    service: MerchService = Depends(get_service),
    user=Depends(get_current_user),
):
    return await service.get_order(order_id, user.id)
