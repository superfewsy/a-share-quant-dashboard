from __future__ import annotations

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models.snapshot import RankingSnapshot
from app.models.stock import Stock
from app.repositories.daily_bars import get_daily_bars, get_latest_daily_bar_date
from app.repositories.financial_metrics import get_latest_financial_metrics
from app.services.analysis_factors import (
    COMPLIANCE_NOTICE,
    MIN_REQUIRED_BARS,
    add_limit_features,
    build_analysis_result,
    date_text,
)


def analyze_stock(db: Session, stock: Stock) -> dict:
    bars = get_daily_bars(db, stock.ts_code, limit=260)
    try:
        financial_metrics = get_latest_financial_metrics(db, stock.ts_code)
    except Exception:
        financial_metrics = {}
    result = build_stock_analysis(stock, bars, financial_metrics=financial_metrics)
    individual_latest = get_latest_daily_bar_date(db, stock.ts_code)
    ranking_snapshot_date = _safe_ranking_snapshot_date(db)
    latest_text = date_text(individual_latest or result.get("trade_date"))
    ranking_text = date_text(ranking_snapshot_date)

    result["trade_date"] = latest_text
    result["stock"] = {
        "ts_code": stock.ts_code,
        "latest_trade_date": latest_text,
        "sample_size": len(bars),
    }
    result["data_dates"] = {
        "individual_latest_trade_date": latest_text,
        "ranking_snapshot_trade_date": ranking_text,
        "source_latest_trade_date": None,
    }
    if ranking_text and latest_text and ranking_text != latest_text:
        result["data_warnings"].append("排行快照日期与个股行情日期不一致，当前分析以个股行情日期为准。")
        watch_points = result["explanation"]["watch_points"]
        watch_points.append("观察排行快照是否及时刷新。")
    return result


def build_stock_analysis(stock: Stock, bars, financial_metrics: dict | None = None) -> dict:
    return build_analysis_result(stock, bars, financial_metrics=financial_metrics)


def _safe_ranking_snapshot_date(db: Session):
    try:
        return db.scalar(select(func.max(RankingSnapshot.trade_date)))
    except Exception:
        return None
