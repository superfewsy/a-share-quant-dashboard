from __future__ import annotations

from app.services.market_data_sync import sync_daily_bars_for_codes, sync_market_daily_by_trade_date
from app.worker.celery_app import celery_app


@celery_app.task(name="ashare.sync_daily_bars")
def sync_daily_bars_task(ts_codes: list[str], days: int = 430) -> dict:
    return sync_daily_bars_for_codes(ts_codes, days=days)


@celery_app.task(name="ashare.sync_market_daily")
def sync_market_daily_task(trade_date: str) -> dict:
    return sync_market_daily_by_trade_date(trade_date)
