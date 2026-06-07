from __future__ import annotations

from datetime import date, timedelta

from sqlalchemy.orm import Session

from app.db.session import SessionLocal
from app.repositories.financial_metrics import (
    MAX_REPORT_PERIODS,
    normalize_financial_metrics_frame,
    prune_financial_metrics,
    upsert_financial_metrics,
)
from app.services.tushare_client import TushareClient, TushareTokenMissingError


FINANCIAL_LOOKBACK_DAYS = 1600


def sync_financial_metrics_for_codes(ts_codes: list[str]) -> dict:
    db = SessionLocal()
    try:
        result = sync_financial_metrics_in_session(db, ts_codes)
        db.commit()
        return result
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()


def sync_financial_metrics_in_session(db: Session, ts_codes: list[str]) -> dict:
    codes = sorted({code for code in ts_codes if code})
    if not codes:
        return {"stocks": 0, "rows": 0, "results": []}
    client = TushareClient()
    results = [_sync_one(db, client, ts_code) for ts_code in codes]
    prune_financial_metrics(db, codes, keep=MAX_REPORT_PERIODS)
    return {
        "stocks": len(codes),
        "rows": sum(item["rows"] for item in results),
        "results": results,
    }


def sync_single_stock_financial_metrics_in_session(db: Session, ts_code: str) -> dict:
    try:
        client = TushareClient()
    except TushareTokenMissingError:
        return _result(ts_code, False, 0, None, "财务数据源配置暂不可用。")
    try:
        result = _sync_one(db, client, ts_code)
        prune_financial_metrics(db, [ts_code], keep=MAX_REPORT_PERIODS)
        db.commit()
        return result
    except Exception:
        db.rollback()
        return _result(ts_code, False, 0, None, "财务指标同步暂不可用，请稍后重试。")


def _sync_one(db: Session, client: TushareClient, ts_code: str) -> dict:
    end = date.today()
    start = end - timedelta(days=FINANCIAL_LOOKBACK_DAYS)
    frame = client.fetch_fina_indicator(
        ts_code=ts_code,
        start_date=start.strftime("%Y%m%d"),
        end_date=end.strftime("%Y%m%d"),
    )
    normalized = normalize_financial_metrics_frame(frame)
    if normalized.empty:
        return _result(ts_code, False, 0, None, "当前未获取到可用财务指标记录。")
    rows = upsert_financial_metrics(db, normalized)
    latest_end_date = normalized["end_date"].max()
    return _result(ts_code, rows > 0, rows, latest_end_date, "已更新最近财务指标。")


def _result(ts_code: str, synced: bool, rows: int, latest_end_date, message: str) -> dict:
    return {
        "stock_code": ts_code,
        "synced": synced,
        "rows": rows,
        "latest_end_date": latest_end_date.isoformat() if latest_end_date else None,
        "message": message,
    }
