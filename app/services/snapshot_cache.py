from __future__ import annotations

from fastapi import HTTPException, status
from sqlalchemy import func, select
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.models.daily_bar import DailyBar
from app.models.snapshot import RankingSnapshot


RANKING_PENDING_MESSAGE = "排行榜数据正在生成中，请稍后查看。"


def list_ranking_snapshot(db: Session, *, ranking_type: str = "comprehensive", limit: int = 50) -> dict:
    latest_trade_date = _safe_scalar(
        db,
        select(func.max(RankingSnapshot.trade_date)).where(RankingSnapshot.ranking_type == ranking_type),
    )
    if latest_trade_date is None:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=RANKING_PENDING_MESSAGE,
        )

    try:
        rows = db.scalars(
            select(RankingSnapshot)
            .where(RankingSnapshot.trade_date == latest_trade_date, RankingSnapshot.ranking_type == ranking_type)
            .order_by(RankingSnapshot.rank)
            .limit(limit)
        ).all()
    except SQLAlchemyError:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=RANKING_PENDING_MESSAGE,
        ) from None

    if not rows:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=RANKING_PENDING_MESSAGE,
        )

    latest_daily_date = _safe_scalar(db, select(func.max(DailyBar.trade_date)))
    is_stale = bool(latest_daily_date and latest_trade_date and latest_trade_date < latest_daily_date)
    warning = (
        f"当前排行快照日期为 {latest_trade_date.isoformat()}，"
        f"个股行情最新日期为 {latest_daily_date.isoformat()}，排行可能存在延迟。"
        if is_stale
        else None
    )
    items = [
        {
            "trade_date": row.trade_date,
            "ranking_snapshot_date": latest_trade_date,
            "daily_bar_latest_date": latest_daily_date,
            "ranking_type": row.ranking_type,
            "rank": row.rank,
            "stock_code": row.stock_code,
            **(row.payload or {}),
        }
        for row in rows
    ]
    return {
        "items": items,
        "meta": {
            "ranking_snapshot_date": latest_trade_date,
            "daily_bar_latest_date": latest_daily_date,
            "is_local_snapshot": True,
            "is_realtime": False,
            "is_stale": is_stale,
            "warning": warning,
        },
    }


def _safe_scalar(db: Session, statement, default=None):
    try:
        return db.scalar(statement)
    except SQLAlchemyError:
        db.rollback()
        return default
