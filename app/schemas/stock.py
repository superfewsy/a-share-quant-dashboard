from __future__ import annotations

from datetime import date, datetime

from pydantic import BaseModel, ConfigDict


class StockRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    ts_code: str
    symbol: str
    name: str
    area: str | None = None
    industry: str | None = None
    market: str | None = None
    exchange: str | None = None
    list_status: str | None = None
    list_date: date | None = None
    created_at: datetime
    updated_at: datetime

