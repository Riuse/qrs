from __future__ import annotations

from datetime import datetime
from decimal import Decimal
from typing import List, Optional

from pydantic import BaseModel, field_validator

from app.modules.merch.models import OrderStatus


class MerchItemCreate(BaseModel):
    name: str
    description: Optional[str] = None
    price: Decimal
    stock: int
    category: Optional[str] = None

    @field_validator("price")
    @classmethod
    def price_positive(cls, v: Decimal) -> Decimal:
        if v <= 0:
            raise ValueError("price must be positive")
        return v

    @field_validator("stock")
    @classmethod
    def stock_non_negative(cls, v: int) -> int:
        if v < 0:
            raise ValueError("stock cannot be negative")
        return v


class MerchItemUpdate(BaseModel):
    name: Optional[str] = None
    description: Optional[str] = None
    price: Optional[Decimal] = None
    stock: Optional[int] = None
    category: Optional[str] = None
    is_active: Optional[bool] = None


class MerchItemRead(BaseModel):
    model_config = {"from_attributes": True}

    id: int
    name: str
    description: Optional[str]
    price: Decimal
    stock: int
    image_url: Optional[str]
    category: Optional[str]
    is_active: bool


class OrderItemCreate(BaseModel):
    merch_item_id: int
    quantity: int

    @field_validator("quantity")
    @classmethod
    def quantity_positive(cls, v: int) -> int:
        if v <= 0:
            raise ValueError("quantity must be positive")
        return v


class OrderCreate(BaseModel):
    items: List[OrderItemCreate]


class OrderItemRead(BaseModel):
    model_config = {"from_attributes": True}

    id: int
    merch_item_id: int
    quantity: int
    price: Decimal


class OrderRead(BaseModel):
    model_config = {"from_attributes": True}

    id: int
    user_id: int
    total_price: Decimal
    status: OrderStatus
    created_at: datetime
    items: List[OrderItemRead]
