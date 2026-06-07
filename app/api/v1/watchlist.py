from __future__ import annotations

import logging
from copy import deepcopy
from datetime import datetime, timedelta, timezone
from time import monotonic

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session, joinedload

from app.api.deps import get_current_user, is_active_member, require_active_subscription
from app.core.config import settings
from app.db.session import get_db
from app.models.daily_bar import DailyBar
from app.models.stock import Stock
from app.models.user import User
from app.models.watchlist import WatchlistItem
from app.repositories.financial_metrics import get_latest_financial_metrics_for_codes
from app.schemas.watchlist import WatchlistItemCreate, WatchlistItemRead
from app.services.batch_analysis_service import analyze_stocks_batch
from app.services.financial_metrics_sync import sync_financial_metrics_in_session
from app.services.market_data_sync import sync_daily_bars_in_session
from app.services.stock_code import normalize_a_share_code
from app.services.tushare_client import TushareTokenMissingError


router = APIRouter()
logger = logging.getLogger(__name__)
SYNC_TIMEZONE = timezone(timedelta(hours=8))
_watchlist_sync_cache: dict[tuple[int, str, str, tuple[str, ...]], dict] = {}
WATCHLIST_RANKING_CACHE_TTL_SECONDS = 600
_watchlist_ranking_cache: dict[tuple[int, str, tuple[str, ...], int], tuple[float, dict]] = {}


@router.get("", response_model=list[WatchlistItemRead])
def list_watchlist(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> list[dict]:
    items = db.scalars(
        select(WatchlistItem)
        .options(joinedload(WatchlistItem.stock))
        .where(WatchlistItem.user_id == current_user.id)
        .order_by(WatchlistItem.created_at.desc())
    ).all()
    return [_read_item(item) for item in items]


@router.post("", response_model=WatchlistItemRead, status_code=status.HTTP_201_CREATED)
def add_watchlist_item(
    payload: WatchlistItemCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> dict:
    stock = _find_stock(db, payload.ts_code)
    existing = db.scalar(
        select(WatchlistItem).where(
            WatchlistItem.user_id == current_user.id,
            WatchlistItem.stock_id == stock.id,
        )
    )
    if existing is not None:
        if payload.note is not None:
            existing.note = payload.note
            db.commit()
            db.refresh(existing)
            _clear_watchlist_ranking_cache(current_user.id)
        existing.stock = stock
        return _read_item(existing)

    if not is_active_member(current_user):
        current_count = db.scalar(
            select(func.count()).select_from(WatchlistItem).where(WatchlistItem.user_id == current_user.id)
        ) or 0
        if current_count >= settings.free_watchlist_limit:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"免费用户最多可添加 {settings.free_watchlist_limit} 只自选股。充值码激活后可解锁完整自选排行。",
            )

    item = WatchlistItem(user_id=current_user.id, stock_id=stock.id, note=payload.note)
    db.add(item)
    db.commit()
    db.refresh(item)
    _clear_watchlist_ranking_cache(current_user.id)
    item.stock = stock
    return _read_item(item)


@router.delete("/{ts_code}", status_code=status.HTTP_204_NO_CONTENT)
def remove_watchlist_item(
    ts_code: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> None:
    stock = _find_stock(db, ts_code)
    item = db.scalar(
        select(WatchlistItem).where(
            WatchlistItem.user_id == current_user.id,
            WatchlistItem.stock_id == stock.id,
        )
    )
    if item is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="自选股不存在")
    db.delete(item)
    db.commit()
    _clear_watchlist_ranking_cache(current_user.id)


@router.get("/rankings")
def rank_watchlist(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
    limit: int = Query(default=20, ge=1, le=50),
) -> dict:
    if not is_active_member(current_user):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="完整自选排行会员解锁。输入充值码可解锁排行榜和批量分析功能。",
        )
    items = db.scalars(
        select(WatchlistItem)
        .options(joinedload(WatchlistItem.stock))
        .where(WatchlistItem.user_id == current_user.id)
        .order_by(WatchlistItem.created_at.desc())
        .limit(limit)
    ).all()

    stocks = [item.stock for item in items]
    notes = {item.stock.ts_code: item.note for item in items}
    status_map = _watchlist_daily_status(db, [stock.ts_code for stock in stocks])
    latest_daily_date = max(
        (status["latest_trade_date"] for status in status_map.values() if status.get("latest_trade_date")),
        default=None,
    )
    cache_key = (
        current_user.id,
        latest_daily_date.isoformat() if latest_daily_date else "",
        tuple(sorted(stock.ts_code for stock in stocks)),
        limit,
    )
    cached = _watchlist_ranking_cache.get(cache_key)
    if cached and monotonic() - cached[0] <= WATCHLIST_RANKING_CACHE_TTL_SECONDS:
        payload = deepcopy(cached[1])
        payload["meta"]["is_cached"] = True
        return payload

    rows = analyze_stocks_batch(db, stocks, notes=notes)
    ranked_codes = {row["ts_code"] for row in rows}
    rows.extend(
        _pending_ranking_row(stock, status_map.get(stock.ts_code, {}), notes.get(stock.ts_code))
        for stock in stocks
        if stock.ts_code not in ranked_codes
    )
    watchlist_date = max((row["trade_date"] for row in rows if row.get("trade_date")), default=None)
    payload = {
        "items": rows,
        "meta": {
            "watchlist_ranking_date": watchlist_date,
            "daily_bar_latest_date": latest_daily_date,
            "is_local_snapshot": False,
            "is_realtime": False,
            "is_cached": False,
            "is_stale": bool(watchlist_date and latest_daily_date and watchlist_date < latest_daily_date),
            "warning": (
                f"当前自选排行日期为 {watchlist_date.isoformat()}，个股行情最新日期为 {latest_daily_date.isoformat()}，排行可能存在延迟。"
                if watchlist_date and latest_daily_date and watchlist_date < latest_daily_date
                else None
            ),
        },
    }
    _watchlist_ranking_cache[cache_key] = (monotonic(), deepcopy(payload))
    return payload


@router.post("/sync", status_code=status.HTTP_202_ACCEPTED)
def sync_watchlist_daily_bars(
    db: Session = Depends(get_db),
    current_user: User = Depends(require_active_subscription),
) -> dict:
    ts_codes = db.scalars(
        select(Stock.ts_code)
        .join(WatchlistItem, WatchlistItem.stock_id == Stock.id)
        .where(WatchlistItem.user_id == current_user.id)
    ).all()
    if not ts_codes:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="自选池为空")

    sync_window = _watchlist_sync_window()
    missing_financial_codes = _missing_financial_metric_codes(db, list(ts_codes))
    if sync_window == "local_only":
        financial_result = _sync_financial_metrics_safely(db, missing_financial_codes)
        _clear_watchlist_ranking_cache(current_user.id)
        return {
            "status": "local_snapshot",
            "stocks": len(ts_codes),
            "rows": financial_result["rows"],
            "daily_rows": 0,
            "financial_rows": financial_result["rows"],
            "cached": True,
            "sync_window": sync_window,
            "message": (
                f"交易时段继续使用本地行情数据；已补充 {financial_result['rows']} 条缺失财务指标记录。"
                if financial_result["rows"]
                else "交易时段继续使用本地行情数据，现有财务指标无需补充；收盘后可统一更新日线。"
            ),
            "next_update_hint": "建议收盘后更新；次日开盘前仅在需要补漏时再更新一次。",
        }

    sync_key = _watchlist_sync_window_key(current_user.id, list(ts_codes))
    cached = _watchlist_sync_cache.get(sync_key)
    if cached:
        financial_result = _sync_financial_metrics_safely(db, missing_financial_codes)
        if financial_result["rows"]:
            _clear_watchlist_ranking_cache(current_user.id)
        return {
            **cached,
            "rows": cached.get("rows", 0) + financial_result["rows"],
            "financial_rows": cached.get("financial_rows", 0) + financial_result["rows"],
            "cached": True,
            "message": (
                f"当前时段日线已更新过，并补充 {financial_result['rows']} 条缺失财务指标记录。"
                if financial_result["rows"]
                else "当前时段已更新过自选数据，继续使用本地数据。"
            ),
        }

    try:
        daily_rows = sync_daily_bars_in_session(db, list(ts_codes))
        db.commit()
    except TushareTokenMissingError:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Tushare token 不可用，请检查 TUSHARE_TOKEN 配置。",
        )
    except Exception:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="自选池日线数据同步失败，请检查数据源配置或稍后重试。",
        )

    financial_result = _sync_financial_metrics_safely(db, list(ts_codes))

    result = {
        "status": "completed",
        "stocks": len(ts_codes),
        "rows": daily_rows + financial_result["rows"],
        "daily_rows": daily_rows,
        "financial_rows": financial_result["rows"],
        "cached": False,
        "sync_window": sync_window,
        "next_update_hint": "本时段再次点击将继续使用本地数据。",
        "message": (
            f"已更新当前自选池 {len(ts_codes)} 只股票的日线数据，"
            f"并写入 {financial_result['rows']} 条财务指标记录。"
        ),
    }
    _watchlist_sync_cache[sync_key] = result
    _clear_watchlist_ranking_cache(current_user.id)
    return result


def _watchlist_sync_window(now: datetime | None = None) -> str:
    current = now or datetime.now(SYNC_TIMEZONE)
    if current.tzinfo is None:
        current = current.replace(tzinfo=SYNC_TIMEZONE)
    local_current = current.astimezone(SYNC_TIMEZONE)
    if local_current.weekday() >= 5:
        return "post_close"
    minute_of_day = local_current.hour * 60 + local_current.minute
    if minute_of_day < 9 * 60 + 30:
        return "pre_open"
    if minute_of_day >= 15 * 60:
        return "post_close"
    return "local_only"


def _missing_financial_metric_codes(db: Session, ts_codes: list[str]) -> list[str]:
    codes = sorted(set(ts_codes))
    if not codes:
        return []
    existing = get_latest_financial_metrics_for_codes(db, codes)
    return [code for code in codes if code not in existing]


def _sync_financial_metrics_safely(db: Session, ts_codes: list[str]) -> dict:
    codes = sorted(set(ts_codes))
    if not codes:
        return {"stocks": 0, "rows": 0, "results": []}
    try:
        result = sync_financial_metrics_in_session(db, codes)
        db.commit()
        return result
    except Exception as exc:
        db.rollback()
        logger.exception(
            "Watchlist financial metrics sync failed: stocks=%s error=%s: %s",
            len(codes),
            type(exc).__name__,
            exc,
        )
        return {"stocks": len(codes), "rows": 0, "results": [], "error": "财务指标同步暂不可用"}


def _watchlist_sync_window_key(
    user_id: int,
    ts_codes: list[str],
    now: datetime | None = None,
) -> tuple[int, str, str, tuple[str, ...]]:
    current = now or datetime.now(SYNC_TIMEZONE)
    if current.tzinfo is None:
        current = current.replace(tzinfo=SYNC_TIMEZONE)
    local_current = current.astimezone(SYNC_TIMEZONE)
    window = _watchlist_sync_window(local_current)
    return (user_id, local_current.date().isoformat(), window, tuple(sorted(set(ts_codes))))


def _watchlist_daily_status(db: Session, ts_codes: list[str]) -> dict[str, dict]:
    if not ts_codes:
        return {}
    rows = db.execute(
        select(DailyBar.ts_code, func.max(DailyBar.trade_date), func.count())
        .where(DailyBar.ts_code.in_(ts_codes))
        .group_by(DailyBar.ts_code)
    ).all()
    return {
        ts_code: {
            "latest_trade_date": latest_trade_date,
            "sample_size": int(sample_size or 0),
        }
        for ts_code, latest_trade_date, sample_size in rows
    }


def _clear_watchlist_ranking_cache(user_id: int) -> None:
    for key in [key for key in _watchlist_ranking_cache if key[0] == user_id]:
        _watchlist_ranking_cache.pop(key, None)


def _pending_ranking_row(stock: Stock, daily_status: dict, note: str | None) -> dict:
    sample_size = int(daily_status.get("sample_size") or 0)
    latest_trade_date = daily_status.get("latest_trade_date")
    return {
        "rank": "-",
        "ts_code": stock.ts_code,
        "name": stock.name,
        "trade_date": latest_trade_date,
        "close": None,
        "score": None,
        "rating": "待同步" if sample_size == 0 else "数据不足",
        "suggestion": "本地日线数据不足，请先同步该股票日线数据。",
        "observation_conclusion": "数据不足，先同步",
        "observation_tags": ["数据不足"],
        "volume_price_label": "数据不足",
        "davis_label": "数据不足",
        "davis_version": "数据不足",
        "trend_score": None,
        "momentum_score": None,
        "risk_score": None,
        "liquidity_score": None,
        "emotion_score": None,
        "limit_up_days": 0,
        "data_points": sample_size,
        "needs_sync": True,
        "sync_message": "本地尚无足够历史行情，完成同步后会进入自选排行评分。",
        "note": note,
    }


def _find_stock(db: Session, value: str) -> Stock:
    keyword = value.strip()
    if not keyword:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="股票不存在")

    normalized = normalize_a_share_code(value)
    stock = db.scalar(select(Stock).where(Stock.ts_code == normalized))
    if stock is None and "." not in normalized and normalized.isdigit():
        stock = db.scalar(select(Stock).where(Stock.symbol == normalized.zfill(6)))
    if stock is not None:
        return stock

    exact_stock = db.scalar(select(Stock).where(Stock.name == keyword).order_by(Stock.ts_code).limit(1))
    if exact_stock is not None:
        return exact_stock

    like = f"%{keyword}%"
    matches = list(
        db.scalars(
            select(Stock)
            .where(
                (Stock.name.ilike(like))
                | (Stock.fullname.ilike(like))
                | (Stock.cnspell.ilike(like))
            )
            .order_by(Stock.ts_code)
            .limit(3)
        ).all()
    )
    if not matches:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="股票不存在")
    if len(matches) > 1:
        names = "、".join(f"{stock.name}({stock.ts_code})" for stock in matches)
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"匹配到多只股票：{names}。请继续输入更完整名称或直接输入股票代码。",
        )
    return matches[0]


def _read_item(item: WatchlistItem) -> dict:
    stock = item.stock
    return {
        "id": item.id,
        "ts_code": stock.ts_code,
        "symbol": stock.symbol,
        "name": stock.name,
        "area": stock.area,
        "industry": stock.industry,
        "market": stock.market,
        "note": item.note,
        "created_at": item.created_at,
    }
