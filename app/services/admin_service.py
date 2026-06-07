from __future__ import annotations

from datetime import datetime, timedelta, timezone

from sqlalchemy import func, inspect, select
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session, joinedload

from app.core.config import settings
from app.models.daily_bar import DailyBar
from app.models.recharge import RechargeCode
from app.models.snapshot import LimitChainSnapshot, MarketStateSnapshot, RankingSnapshot, SectorHeatSnapshot
from app.models.stock import Stock
from app.models.sync_run import SyncRun
from app.models.user import User


def admin_overview(db: Session) -> dict:
    now = datetime.now(timezone.utc)
    today_start = now.replace(hour=0, minute=0, second=0, microsecond=0)
    total_users = _safe_scalar(db, select(func.count()).select_from(User), default=0) or 0
    today_users = (
        _safe_scalar(
            db,
            select(func.count()).select_from(User).where(User.created_at >= today_start),
            default=0,
        )
        or 0
    )
    member_users = (
        _safe_scalar(
            db,
            select(func.count())
            .select_from(User)
            .where(User.subscription_expires_at.is_not(None), User.subscription_expires_at > now),
            default=0,
        )
        or 0
    )
    total_codes = _safe_scalar(db, select(func.count()).select_from(RechargeCode), default=0) or 0
    used_codes = (
        _safe_scalar(
            db,
            select(func.count()).select_from(RechargeCode).where(RechargeCode.status == "redeemed"),
            default=0,
        )
        or 0
    )
    unused_codes = (
        _safe_scalar(
            db,
            select(func.count()).select_from(RechargeCode).where(RechargeCode.status == "available"),
            default=0,
        )
        or 0
    )
    return {
        "total_users": total_users,
        "today_new_users": today_users,
        "member_users": member_users,
        "total_recharge_codes": total_codes,
        "used_recharge_codes": used_codes,
        "unused_recharge_codes": unused_codes,
        "generated_at": now,
    }


def list_users(db: Session, *, limit: int = 100, offset: int = 0) -> list[dict]:
    users = db.scalars(select(User).order_by(User.created_at.desc()).limit(limit).offset(offset)).all()
    now = datetime.now(timezone.utc)
    return [
        {
            "id": user.id,
            "email": user.email,
            "username": user.username,
            "role": "admin" if user.is_admin else "user",
            "is_active": user.is_active,
            "is_member": user.subscription_expires_at is not None and user.subscription_expires_at > now,
            "subscription_expires_at": user.subscription_expires_at,
            "created_at": user.created_at,
            "last_login_at": user.last_login_at,
            "risk_acknowledged": user.risk_acknowledged,
            "terms_accepted": user.terms_accepted,
        }
        for user in users
    ]


def list_recharge_codes(db: Session, *, limit: int = 100, offset: int = 0) -> list[dict]:
    codes = db.scalars(
        select(RechargeCode)
        .options(joinedload(RechargeCode.creator), joinedload(RechargeCode.redeemed_by))
        .order_by(RechargeCode.created_at.desc())
        .limit(limit)
        .offset(offset)
    ).all()
    return [
        {
            "id": code.id,
            "code_preview": code.code_preview,
            "code_type": code.code_type,
            "code_value": code.code_value,
            "duration_months": code.duration_months,
            "status": code.status,
            "batch_no": code.batch_no,
            "note": code.note,
            "created_by_user_id": code.created_by_user_id,
            "created_by_username": code.creator.username if code.creator else None,
            "redeemed_by_user_id": code.redeemed_by_user_id,
            "redeemed_by_username": code.redeemed_by.username if code.redeemed_by else None,
            "created_at": code.created_at,
            "expires_at": code.expires_at,
            "redeemed_at": code.redeemed_at,
        }
        for code in codes
    ]


def default_code_expires_at(months: int = 12) -> datetime:
    return datetime.now(timezone.utc) + timedelta(days=months * 30)


def data_model_status(db: Session) -> dict:
    latest_daily_date = _safe_scalar(db, select(func.max(DailyBar.trade_date)))
    stock_count = _safe_scalar(db, select(func.count()).select_from(Stock), default=0) or 0
    daily_bar_count = _safe_scalar(db, select(func.count()).select_from(DailyBar), default=0) or 0
    latest_single_sync = _latest_sync(db, "sync_daily_bars")
    latest_market_sync = _latest_sync(db, "sync_market_daily")

    snapshot_tables = {
        "market_state_snapshot": MarketStateSnapshot,
        "sector_heat_snapshot": SectorHeatSnapshot,
        "ranking_snapshot": RankingSnapshot,
        "limit_chain_snapshot": LimitChainSnapshot,
    }
    snapshot_table_status = {
        name: _table_exists(db, model)
        for name, model in snapshot_tables.items()
    }

    ranking_available = snapshot_table_status["ranking_snapshot"]
    sector_heat_available = snapshot_table_status["sector_heat_snapshot"]
    latest_ranking_snapshot = (
        _safe_scalar(db, select(func.max(RankingSnapshot.created_at))) if ranking_available else None
    )
    latest_ranking_snapshot_date = (
        _safe_scalar(db, select(func.max(RankingSnapshot.trade_date))) if ranking_available else None
    )
    snapshot_stock_count = (
        _safe_scalar(db, select(func.count()).select_from(RankingSnapshot), default=0)
        if ranking_available
        else 0
    ) or 0
    sector_heat_count = (
        _safe_scalar(db, select(func.count()).select_from(SectorHeatSnapshot), default=0)
        if sector_heat_available
        else 0
    ) or 0
    latest_error = _safe_scalar(
        db,
        select(SyncRun.message)
        .where(SyncRun.status == "failed")
        .order_by(SyncRun.started_at.desc())
        .limit(1),
    )
    missing_snapshot_tables = [name for name, exists in snapshot_table_status.items() if not exists]

    return {
        "latest_daily_data_date": latest_daily_date,
        "stock_basic_count": stock_count,
        "daily_bar_sample_count": daily_bar_count,
        "last_single_stock_sync_at": latest_single_sync,
        "last_market_sync_at": latest_market_sync,
        "last_ranking_snapshot_at": latest_ranking_snapshot,
        "ranking_snapshot_latest_date": latest_ranking_snapshot_date,
        "tushare_token_configured": bool(settings.tushare_token),
        "ranking_snapshot_stale": bool(
            latest_daily_date
            and latest_ranking_snapshot_date
            and latest_ranking_snapshot_date < latest_daily_date
        ),
        "diagnostic_message": _diagnostic_message(
            missing_snapshot_tables,
            latest_daily_date,
            latest_ranking_snapshot_date,
        ),
        "snapshot_tables_available": snapshot_table_status,
        "missing_snapshot_tables": missing_snapshot_tables,
        "snapshots": {
            name: _has_rows(db, model)
            for name, model in snapshot_tables.items()
        },
        "snapshot_stock_count": snapshot_stock_count,
        "sector_heat_count": sector_heat_count,
        "recent_sync_error": _safe_sync_error_message(latest_error),
        "insufficient_data_stock_count": None,
        "high_risk_stock_count": None,
        "high_emotion_stock_count": None,
        "message": "本平台基于本地行情快照、历史行情和模型计算结果展示数据。",
    }


def _latest_sync(db: Session, job_name: str):
    return _safe_scalar(
        db,
        select(SyncRun.finished_at)
        .where(SyncRun.job_name == job_name, SyncRun.status == "success")
        .order_by(SyncRun.finished_at.desc())
        .limit(1),
    )


def _has_rows(db: Session, model) -> bool:
    if not _table_exists(db, model):
        return False
    return bool(_safe_scalar(db, select(func.count()).select_from(model).limit(1), default=0) or 0)


def _table_exists(db: Session, model) -> bool:
    try:
        return inspect(db.get_bind()).has_table(model.__tablename__)
    except SQLAlchemyError:
        db.rollback()
        return False


def _safe_scalar(db: Session, statement, default=None):
    try:
        return db.scalar(statement)
    except SQLAlchemyError:
        db.rollback()
        return default


def _safe_sync_error_message(message: str | None) -> str | None:
    if not message:
        return None
    text = str(message).strip()
    lower_text = text.lower()
    blocked_tokens = (
        "sqlalchemy",
        "psycopg",
        "traceback",
        "redis",
        "celery",
        "[sql:",
        "operationalerror",
        "programmingerror",
        "integrityerror",
    )
    if any(token in lower_text for token in blocked_tokens):
        return "最近同步存在异常，详情请查看服务器日志。"
    return text[:240]


def _diagnostic_message(
    missing_snapshot_tables: list[str],
    latest_daily_date,
    latest_ranking_snapshot_date,
) -> str:
    if missing_snapshot_tables:
        names = "、".join(missing_snapshot_tables)
        return f"快照表暂不可用：{names}。请先初始化快照表或执行数据库迁移。"
    if latest_daily_date and latest_ranking_snapshot_date and latest_ranking_snapshot_date < latest_daily_date:
        return "个股行情数据已更新，但排行快照尚未刷新。"
    return "数据日期一致或暂无排行快照。"
