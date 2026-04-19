from __future__ import annotations

import json
from decimal import Decimal

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.modules.merch.models import MerchItem, Order, OrderItem
from app.modules.merch.schemas import MerchItemCreate, MerchItemUpdate, OrderCreate


class MerchService:
    CACHE_TTL = 120

    def __init__(self, db: AsyncSession, redis=None, s3=None) -> None:
        self.db = db
        self.redis = redis
        self.s3 = s3

    # ── Merch items ────────────────────────────────────────────────────────────

    async def list_items(self, category: str | None = None) -> list[MerchItem]:
        cache_key = f"merch:list:{category or 'all'}"
        if self.redis:
            cached = await self.redis.get(cache_key)
            if cached:
                # return raw dicts; router will validate via response_model
                return json.loads(cached)

        q = select(MerchItem).where(MerchItem.is_active == True)  # noqa: E712
        if category:
            q = q.where(MerchItem.category == category)
        result = await self.db.execute(q)
        items = list(result.scalars().all())

        if self.redis:
            data = [
                {
                    "id": i.id,
                    "name": i.name,
                    "description": i.description,
                    "price": str(i.price),
                    "stock": i.stock,
                    "image_url": i.image_url,
                    "category": i.category,
                    "is_active": i.is_active,
                }
                for i in items
            ]
            await self.redis.set(cache_key, json.dumps(data), ex=self.CACHE_TTL)

        return items

    async def get_or_404(self, item_id: int) -> MerchItem:
        item = await self.db.get(MerchItem, item_id)
        if not item:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Merch item not found")
        return item

    async def create_item(self, data: MerchItemCreate) -> MerchItem:
        item = MerchItem(**data.model_dump())
        self.db.add(item)
        await self.db.commit()
        await self.db.refresh(item)
        await self._invalidate_merch_cache()
        return item

    async def update_item(self, item_id: int, data: MerchItemUpdate) -> MerchItem:
        item = await self.get_or_404(item_id)
        for field, value in data.model_dump(exclude_none=True).items():
            setattr(item, field, value)
        await self.db.commit()
        await self.db.refresh(item)
        await self._invalidate_merch_cache()
        return item

    async def delete_item(self, item_id: int) -> None:
        item = await self.get_or_404(item_id)
        item.is_active = False
        await self.db.commit()
        await self._invalidate_merch_cache()

    async def upload_image(self, item_id: int, content: bytes, content_type: str) -> MerchItem:
        item = await self.get_or_404(item_id)
        if self.s3:
            url = await self.s3.upload(f"merch/{item_id}", content, content_type)
            item.image_url = url
            await self.db.commit()
            await self.db.refresh(item)
        return item

    # ── Orders ─────────────────────────────────────────────────────────────────

    async def create_order(self, user_id: int, data: OrderCreate) -> Order:
        from app.modules.auth.models import User

        user = await self.db.get(User, user_id)

        total = Decimal("0")
        line_items: list[tuple[MerchItem, int]] = []

        for line in data.items:
            merch = await self.get_or_404(line.merch_item_id)
            if merch.stock < line.quantity:
                raise HTTPException(
                    status_code=status.HTTP_409_CONFLICT,
                    detail=f"Not enough stock for '{merch.name}'",
                )
            total += merch.price * line.quantity
            line_items.append((merch, line.quantity))

        total_int = int(total)
        if user.points < total_int:
            raise HTTPException(
                status_code=status.HTTP_402_PAYMENT_REQUIRED,
                detail=f"Not enough points: need {total_int}, have {user.points}",
            )

        # deduct stock and points
        user.points -= total_int
        order = Order(user_id=user_id, total_price=total)
        self.db.add(order)
        await self.db.flush()  # get order.id

        for merch, qty in line_items:
            merch.stock -= qty
            oi = OrderItem(order_id=order.id, merch_item_id=merch.id, quantity=qty, price=merch.price)
            self.db.add(oi)

        await self.db.commit()
        await self.db.refresh(order)
        await self._invalidate_merch_cache()
        return order

    async def get_order(self, order_id: int, user_id: int) -> Order:
        result = await self.db.execute(
            select(Order).options(selectinload(Order.items)).where(Order.id == order_id)
        )
        order = result.scalar_one_or_none()
        if not order or order.user_id != user_id:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Order not found")
        return order

    async def get_user_orders(self, user_id: int) -> list[Order]:
        result = await self.db.execute(
            select(Order)
            .options(selectinload(Order.items))
            .where(Order.user_id == user_id)
            .order_by(Order.created_at.desc())
        )
        return list(result.scalars().all())

    async def _invalidate_merch_cache(self) -> None:
        if self.redis:
            keys = await self.redis.keys("merch:list:*")
            if keys:
                await self.redis.delete(*keys)
