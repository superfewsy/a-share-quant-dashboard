from __future__ import annotations

from datetime import date, timedelta

import pandas as pd
import structlog
from sqlalchemy.orm import Session

from app.db.session import SessionLocal
from app.repositories.daily_bars import (
    get_existing_daily_bar_dates,
    get_latest_daily_bar_date,
    normalize_daily_bar_frame,
    upsert_daily_bars,
)
from app.services.tushare_client import TushareClient, TushareTokenMissingError


MIN_SINGLE_STOCK_BARS = 260
SINGLE_STOCK_LOOKBACK_DAYS = 900
logger = structlog.get_logger(__name__)
DAILY_REQUIRED_COLUMNS = {
    "ts_code",
    "trade_date",
    "open",
    "high",
    "low",
    "close",
    "pre_close",
    "change",
    "pct_chg",
    "vol",
    "amount",
}


def sync_daily_bars_for_codes(ts_codes: list[str], days: int = 430) -> dict:
    unique_codes = sorted({code for code in ts_codes if code})
    if not unique_codes:
        return {"stocks": 0, "rows": 0}

    db = SessionLocal()
    try:
        rows = sync_daily_bars_in_session(db, unique_codes, days=days)
        db.commit()
        return {"stocks": len(unique_codes), "rows": rows}
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()


def sync_market_daily_by_trade_date(trade_date: str) -> dict:
    db = SessionLocal()
    try:
        rows = sync_market_daily_in_session(db, trade_date)
        db.commit()
        return {"trade_date": trade_date, "rows": rows}
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()


def sync_market_daily_in_session(db: Session, trade_date: str) -> int:
    client = TushareClient()
    daily = client.fetch_daily_by_trade_date(trade_date=trade_date)
    if daily.empty:
        return 0

    daily_basic = client.fetch_daily_basic_by_trade_date(trade_date=trade_date)
    adj_factor = client.fetch_adj_factor_by_trade_date(trade_date=trade_date)
    frame = merge_market_data(daily, daily_basic, adj_factor)
    return upsert_daily_bars(db, frame)


def sync_daily_bars_in_session(db: Session, ts_codes: list[str], days: int = 430) -> int:
    end = date.today()
    start = end - timedelta(days=days)
    start_text = start.strftime("%Y%m%d")
    end_text = end.strftime("%Y%m%d")
    client = TushareClient()

    total_rows = 0
    for ts_code in ts_codes:
        daily = client.fetch_daily(ts_code=ts_code, start_date=start_text, end_date=end_text)
        if daily.empty:
            continue

        daily_basic = client.fetch_daily_basic(ts_code=ts_code, start_date=start_text, end_date=end_text)
        adj_factor = client.fetch_adj_factor(ts_code=ts_code, start_date=start_text, end_date=end_text)
        frame = merge_market_data(daily, daily_basic, adj_factor)
        total_rows += upsert_daily_bars(db, frame)
    return total_rows


def sync_single_stock_daily_bars_in_session(
    db: Session,
    ts_code: str,
    *,
    days: int = SINGLE_STOCK_LOOKBACK_DAYS,
    min_bars: int = MIN_SINGLE_STOCK_BARS,
) -> dict:
    latest_before = get_latest_daily_bar_date(db, ts_code)
    result = {
        "stock_code": ts_code,
        "synced": False,
        "latest_trade_date_before": _date_text(latest_before),
        "latest_trade_date_after": _date_text(latest_before),
        "source_latest_trade_date": None,
        "inserted_count": 0,
        "updated_count": 0,
        "message": "",
    }

    end = date.today()
    start = end - timedelta(days=days)
    start_text = start.strftime("%Y%m%d")
    end_text = end.strftime("%Y%m%d")

    try:
        client = TushareClient()
    except TushareTokenMissingError:
        result["message"] = "Tushare token 不可用，请检查 TUSHARE_TOKEN 配置。"
        return result

    try:
        daily = client.fetch_daily(ts_code=ts_code, start_date=start_text, end_date=end_text)
        logger.info("single_stock_daily_sync_source_fields", ts_code=ts_code, columns=list(daily.columns))
        if daily.empty:
            result["message"] = "数据源返回为空，可能是股票代码、交易日历或接口权限问题。"
            return result

        mapped_daily = _map_daily_columns(daily)
        missing = sorted(column for column in DAILY_REQUIRED_COLUMNS if column not in mapped_daily.columns)
        if missing:
            result["message"] = f"日线字段映射失败：缺少 {', '.join(missing)} 字段。"
            return result

        daily_basic = client.fetch_daily_basic(ts_code=ts_code, start_date=start_text, end_date=end_text)
        adj_factor = client.fetch_adj_factor(ts_code=ts_code, start_date=start_text, end_date=end_text)
        frame = merge_market_data(mapped_daily, daily_basic, adj_factor)
        frame["ts_code"] = ts_code
        normalized = normalize_daily_bar_frame(frame)
        if not normalized.empty:
            normalized["ts_code"] = ts_code
            source_latest = max(normalized["trade_date"])
            result["source_latest_trade_date"] = _date_text(source_latest)
        if normalized.empty:
            result["message"] = "日线字段映射失败：trade_date、close 或 ts_code 规范化后为空。"
            return result
    except Exception as exc:
        result["message"] = f"数据源请求失败：{_safe_error_message(exc)}"
        return result

    try:
        trade_dates = list(normalized["trade_date"])
        existing_dates = get_existing_daily_bar_dates(db, ts_code, trade_dates)
        rows = upsert_daily_bars(db, normalized)
        db.commit()
    except Exception as exc:
        db.rollback()
        result["message"] = f"写入 daily_bars 失败：{_safe_error_message(exc)}。"
        return result

    latest_after = get_latest_daily_bar_date(db, ts_code)
    inserted_count = sum(1 for value in trade_dates if value not in existing_dates)
    updated_count = max(0, rows - inserted_count)
    source_latest = max(trade_dates) if trade_dates else None

    result.update(
        {
            "synced": rows > 0,
            "latest_trade_date_after": _date_text(latest_after),
            "source_latest_trade_date": _date_text(source_latest),
            "inserted_count": inserted_count,
            "updated_count": updated_count,
        }
    )

    if rows <= 0:
        result["message"] = "写入 daily_bars 失败：规范化后没有可写入记录。"
        result["synced"] = False
    elif latest_after is None:
        result["message"] = "写入后未查询到最新交易日，请检查 ts_code 或 trade_date 映射。"
        result["synced"] = False
    elif source_latest is not None and latest_after < source_latest:
        result["message"] = (
            f"写入后最新交易日仍为 {_date_text(latest_after)}，低于数据源返回最新交易日 "
            f"{_date_text(source_latest)}，请检查 ts_code 或 trade_date 映射。"
        )
        result["synced"] = False
    elif len(normalized) < min_bars:
        result["message"] = f"历史行情不足，数据源本次仅返回 {len(normalized)} 个交易日，可能影响模型分析。"
    elif latest_before == latest_after and source_latest == latest_after:
        result["message"] = f"数据源返回最新交易日为 {_date_text(source_latest)}，本地已是该日期。"
    else:
        result["message"] = "已完成该股票日线数据同步。"

    return result


def _map_daily_columns(frame: pd.DataFrame) -> pd.DataFrame:
    mapped = frame.copy()
    aliases = {
        "volume": "vol",
        "turnover_amount": "amount",
        "pct_change": "pct_chg",
        "change_pct": "pct_chg",
    }
    for source, target in aliases.items():
        if source in mapped.columns and target not in mapped.columns:
            mapped[target] = mapped[source]
    return mapped


def merge_market_data(
    daily: pd.DataFrame,
    daily_basic: pd.DataFrame,
    adj_factor: pd.DataFrame,
) -> pd.DataFrame:
    frame = daily.copy()
    keys = ["ts_code", "trade_date"]
    if not daily_basic.empty and all(key in daily_basic.columns for key in keys):
        basic = daily_basic.rename(columns={"circ_mv": "circulating_mkt_cap"})
        requested = [
            "turnover_rate",
            "volume_ratio",
            "pe",
            "pe_ttm",
            "pb",
            "ps",
            "ps_ttm",
            "total_mv",
            "circulating_mkt_cap",
        ]
        available = [column for column in requested if column in basic.columns and column not in frame.columns]
        if available:
            frame = frame.merge(basic[keys + available], on=keys, how="left")
    if not adj_factor.empty and all(key in adj_factor.columns for key in keys) and "adj_factor" in adj_factor.columns:
        frame = frame.merge(adj_factor[keys + ["adj_factor"]], on=keys, how="left")
    return frame


def _date_text(value: date | None) -> str | None:
    return value.isoformat() if value else None


def _safe_error_message(exc: Exception) -> str:
    text = str(exc).strip().splitlines()[0] if str(exc).strip() else exc.__class__.__name__
    lowered = text.lower()
    blocked_tokens = (
        "traceback",
        "sqlalchemy",
        "psycopg",
        "redis",
        "celery",
        "connection",
        "timeout",
        "internal server error",
        "failed to fetch",
        "[sql:",
    )
    if any(token in lowered for token in blocked_tokens):
        return "数据源或后端服务暂不可用，请稍后重试"
    return text[:180] if any("\u4e00" <= char <= "\u9fff" for char in text) else "数据源暂不可用，请稍后重试"
