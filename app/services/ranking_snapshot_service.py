from __future__ import annotations

from datetime import date

from sqlalchemy import delete, func, inspect, select
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.models.daily_bar import DailyBar
from app.models.snapshot import RankingSnapshot
from app.models.stock import Stock
from app.services.batch_analysis_service import analyze_stocks_batch


BATCH_SIZE = 300


def refresh_ranking_snapshot(db: Session, *, ranking_type: str = "comprehensive", limit: int = 500) -> dict:
    if not _ranking_snapshot_table_exists(db):
        return _result(
            None,
            None,
            0,
            0,
            0,
            "ranking_snapshot 快照表暂不可用，请先初始化快照表或执行数据库迁移。",
        )

    try:
        snapshot_before = db.scalar(
            select(func.max(RankingSnapshot.trade_date)).where(RankingSnapshot.ranking_type == ranking_type)
        )
        latest_daily_date = db.scalar(select(func.max(DailyBar.trade_date)))
    except SQLAlchemyError as exc:
        db.rollback()
        return _result(None, None, 0, 0, 0, f"ranking_snapshot 状态读取失败：{_safe_message(exc)}。")

    if latest_daily_date is None:
        return _result(snapshot_before, None, 0, 0, 0, "当前没有足够 daily_bars 数据。")

    eligible_codes = (
        select(DailyBar.ts_code)
        .group_by(DailyBar.ts_code)
        .having(func.count(DailyBar.id) >= 60)
        .having(func.max(DailyBar.trade_date) == latest_daily_date)
    )
    stocks = list(
        db.scalars(
            select(Stock)
            .where(Stock.ts_code.in_(eligible_codes))
            .order_by(Stock.ts_code)
        ).all()
    )
    if not stocks:
        return _result(snapshot_before, None, 0, 0, 0, "当前没有足够 daily_bars 数据。")

    try:
        rows = []
        for start in range(0, len(stocks), BATCH_SIZE):
            rows.extend(analyze_stocks_batch(db, stocks[start : start + BATCH_SIZE], detail=False))
        rows.sort(key=lambda item: item["score"], reverse=True)
        rows = rows[:limit]
    except Exception as exc:
        db.rollback()
        return _result(snapshot_before, None, 0, 0, len(stocks), f"ranking_snapshot 生成失败：{_safe_message(exc)}。")

    if not rows:
        return _result(snapshot_before, None, len(stocks), 0, len(stocks), "当前没有足够 daily_bars 数据。")

    try:
        db.execute(
            delete(RankingSnapshot).where(
                RankingSnapshot.trade_date == latest_daily_date,
                RankingSnapshot.ranking_type == ranking_type,
            )
        )
        for rank, row in enumerate(rows, start=1):
            row["rank"] = rank
            db.add(
                RankingSnapshot(
                    trade_date=latest_daily_date,
                    ranking_type=ranking_type,
                    rank=rank,
                    stock_code=row["ts_code"],
                    payload=_json_ready_payload(row),
                )
            )
        db.commit()
    except Exception as exc:
        db.rollback()
        return _result(snapshot_before, None, len(stocks), 0, len(stocks), f"ranking_snapshot 生成失败：{_safe_message(exc)}。")

    return _result(
        snapshot_before,
        latest_daily_date,
        len(stocks),
        len(rows),
        max(0, len(stocks) - len(rows)),
        "已刷新当前排行快照。",
    )


def _result(
    before: date | None,
    after: date | None,
    stocks_scored: int,
    success_count: int,
    failed_count: int,
    message: str,
) -> dict:
    return {
        "snapshot_trade_date_before": before,
        "snapshot_trade_date_after": after,
        "stocks_scored": stocks_scored,
        "success_count": success_count,
        "failed_count": failed_count,
        "message": message,
    }


def _ranking_snapshot_table_exists(db: Session) -> bool:
    if not hasattr(db, "get_bind"):
        return True
    try:
        return inspect(db.get_bind()).has_table(RankingSnapshot.__tablename__)
    except SQLAlchemyError:
        db.rollback()
        return False


def _json_ready_payload(row: dict) -> dict:
    payload = {}
    for key, value in row.items():
        if isinstance(value, date):
            payload[key] = value.isoformat()
        else:
            payload[key] = value
    return payload


def _safe_message(exc: Exception) -> str:
    text = str(exc).strip().splitlines()[0] if str(exc).strip() else exc.__class__.__name__
    lowered = text.lower()
    blocked_tokens = ("traceback", "sqlalchemy", "psycopg", "redis", "celery", "[sql:")
    if any(token in lowered for token in blocked_tokens):
        return "后端服务暂不可用"
    return text[:120]
