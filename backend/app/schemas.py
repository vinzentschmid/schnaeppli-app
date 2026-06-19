"""Pydantic-Schemas für die API."""
from typing import Any, Optional

from pydantic import BaseModel


class RatingIn(BaseModel):
    value: int  # 1-10


class StatusIn(BaseModel):
    status: str  # active | sold | removed | hidden


class FindIn(BaseModel):
    """Format, in dem der Agent einen Fund meldet (auch als JSON in data/inbox/)."""
    title: str
    link: str
    external_id: Optional[str] = None  # wird sonst aus link abgeleitet
    price: Optional[str] = None
    market_price: Optional[str] = None
    savings_pct: Optional[float] = None
    location: Optional[str] = None
    designer: Optional[str] = None
    style_fit: Optional[int] = None
    score: Optional[int] = None
    reason: Optional[str] = None
    image_url: Optional[str] = None
    source: Optional[str] = None


class ConfigIn(BaseModel):
    data: dict[str, Any]
