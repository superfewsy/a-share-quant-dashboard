from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, Field

from app.schemas.analysis import StockAnalysisRead


class WatchlistItemCreate(BaseModel):
    ts_code: str = Field(min_length=1, max_length=32)
    note: str | None = Field(default=None, max_length=255)


class WatchlistItemRead(BaseModel):
    id: int
    ts_code: str
    symbol: str
    name: str
    area: str | None = None
    industry: str | None = None
    market: str | None = None
    note: str | None = None
    created_at: datetime


class WatchlistAnalysisRead(StockAnalysisRead):
    rank: int
    note: str | None = None
