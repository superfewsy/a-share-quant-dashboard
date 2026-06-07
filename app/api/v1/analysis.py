from __future__ import annotations

import re

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.api.deps import get_current_user, is_active_member, require_active_subscription
from app.core.config import settings
from app.db.session import get_db
from app.models.stock import Stock
from app.models.snapshot import RankingSnapshot
from app.models.user import User
from app.repositories.daily_bars import get_daily_bars, get_latest_daily_bar_date
from app.repositories.financial_metrics import get_latest_financial_metrics
from app.services.financial_metrics_sync import sync_single_stock_financial_metrics_in_session
from app.services.market_data_sync import sync_single_stock_daily_bars_in_session
from app.services.analysis_factors import build_analysis_result, date_text
from app.services.analysis_service import analyze_stock
from app.services.stock_code import normalize_a_share_code
from app.services.usage_limits import consume_free_search


router = APIRouter()
VALID_TS_CODE_RE = re.compile(r"^\d{6}\.(SH|SZ|BJ)$")


COMPLIANCE_NOTICE = "本平台仅提供数据展示、指标计算和研究辅助服务，不构成任何证券投资建议。"


@router.get("/{ts_code}")
def get_stock_analysis(
    ts_code: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> dict:
    normalized = normalize_a_share_code(ts_code)
    stock = db.scalar(select(Stock).where(Stock.ts_code == normalized))
    if stock is None and "." not in normalized and normalized.isdigit():
        stock = db.scalar(select(Stock).where(Stock.symbol == normalized.zfill(6)))
    if stock is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="股票不存在")
    if is_active_member(current_user):
        result = analyze_stock(db, stock)
        result["access_level"] = "member"
        result["locked"] = False
        result["compliance_notice"] = COMPLIANCE_NOTICE
        return result

    allowed, remaining = consume_free_search(current_user.id)
    if not allowed:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=f"免费用户每日可搜索 {settings.free_daily_search_limit} 次，今日次数已用完。充值码激活后可解锁完整模型评分。",
        )
    return _free_stock_analysis(db, stock, remaining)


@router.post("/{ts_code}/sync")
def sync_stock_analysis_data(
    ts_code: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_active_subscription),
) -> dict:
    _ = current_user
    stock = _find_stock(db, ts_code)
    daily = sync_single_stock_daily_bars_in_session(db, stock.ts_code)
    financial = sync_single_stock_financial_metrics_in_session(db, stock.ts_code)
    return {
        "stock_code": stock.ts_code,
        "synced": bool(daily.get("synced") or financial.get("synced")),
        "daily": daily,
        "financial": financial,
        "message": f"{daily.get('message', '')} {financial.get('message', '')}".strip(),
    }


def _find_stock(db: Session, value: str) -> Stock:
    normalized = normalize_a_share_code(value)
    if not VALID_TS_CODE_RE.match(normalized):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="股票代码格式错误，请输入 6 位 A股代码或 ts_code。")
    stock = db.scalar(select(Stock).where(Stock.ts_code == normalized))
    if stock is None and "." not in normalized and normalized.isdigit():
        stock = db.scalar(select(Stock).where(Stock.symbol == normalized.zfill(6)))
    if stock is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="股票不存在")
    return stock


def _free_stock_analysis(db: Session, stock: Stock, remaining: int) -> dict:
    bars = get_daily_bars(db, stock.ts_code, limit=260)
    latest = None if bars.empty else bars.iloc[-1]
    individual_latest = get_latest_daily_bar_date(db, stock.ts_code) if db is not None else (None if latest is None else latest["trade_date"])
    ranking_snapshot_date = _safe_ranking_snapshot_date(db)
    latest_text = _date_text(individual_latest)
    ranking_text = _date_text(ranking_snapshot_date)
    try:
        financial_metrics = get_latest_financial_metrics(db, stock.ts_code) if db is not None else {}
    except Exception:
        financial_metrics = {}
    basic_result = build_analysis_result(stock, bars, financial_metrics=financial_metrics)
    explanation = basic_result["explanation"]
    risk_summary = _basic_risk_summary(stock, len(bars))
    if latest is not None and float(latest.get("turnover_rate") or 0) < 0.5:
        risk_summary.append("近期换手水平偏低，流动性观察需谨慎。")
    return {
        "access_level": "free",
        "locked": True,
        "ts_code": stock.ts_code,
        "name": stock.name,
        "industry": stock.industry,
        "latest_data_date": latest_text,
        "stock": {
            "ts_code": stock.ts_code,
            "latest_trade_date": latest_text,
            "sample_size": len(bars),
        },
        "data_dates": {
            "individual_latest_trade_date": latest_text,
            "ranking_snapshot_trade_date": ranking_text,
            "source_latest_trade_date": None,
        },
        "risk_summary": risk_summary or ["基础风险摘要暂未发现特殊标记，完整风险排雷会员解锁。"],
        "technical_summary": _free_technical_summary(basic_result),
        "fundamental_debug": basic_result.get("fundamental_debug"),
        "basic_explanation": {
            "headline": explanation["headline"],
            "volume_price_explanation": explanation["volume_price_explanation"],
            "data_explanation": explanation["data_explanation"],
            "watch_points": explanation["watch_points"][:2],
        },
        "free_search_remaining": remaining,
        "locked_messages": {
            "score": "模型评分已生成，会员解锁。",
            "short_emotion": "完整短线情绪观察会员解锁。",
            "risk": "完整风险排雷会员解锁。",
            "explanation": "完整解释文案会员解锁。",
            "technical_evidence": "关键指标依据会员解锁。",
        },
        "paywall_message": "输入充值码，解锁完整模型评分、短线情绪观察、风险排雷、排行榜和批量分析功能。",
        "compliance_notice": COMPLIANCE_NOTICE,
    }


def _basic_risk_summary(stock: Stock, data_points: int) -> list[str]:
    notes: list[str] = []
    upper_name = stock.name.upper()
    if "ST" in upper_name or "退" in stock.name:
        notes.append("股票名称包含特殊风险标记，请谨慎观察。")
    if stock.list_status and stock.list_status != "L":
        notes.append("当前上市状态异常，完整风险排雷会员解锁。")
    if data_points < 80:
        notes.append("本地历史行情样本不足，模型可信度需要谨慎看待。")
    return notes


def _free_technical_summary(result: dict) -> dict:
    evidence = result.get("technical_evidence")
    if not evidence:
        return {"latest_close": None, "ma20": None, "turnover_rate": None, "message": "数据不足"}
    trend = evidence["trend"]
    momentum = evidence["momentum"]
    activity = evidence["activity"]
    limit = evidence["limit_behavior"]
    return {
        "latest_close": result.get("close"),
        "ma20": trend.get("ma20"),
        "ma60": trend.get("ma60"),
        "ma20_position": _position_from_ratio(trend.get("close_vs_ma20")),
        "ma60_position": _position_from_ratio(trend.get("close_vs_ma60")),
        "pct_20d": trend.get("pct_20d"),
        "trend_state": _trend_state_from_evidence(trend),
        "rsi14": momentum.get("rsi14"),
        "rsi_state": momentum.get("rsi_state"),
        "volume_ratio_20": activity.get("volume_ratio_20"),
        "latest_amount": activity.get("latest_amount"),
        "turnover_rate": activity.get("turnover_rate"),
        "activity_label": activity.get("activity_label"),
        "limit_status": _free_limit_status(limit),
        "limit_up_days": limit.get("limit_up_days", 0),
        "limit_up_count_5": limit.get("limit_up_count_5", 0),
        "limit_up_count_10": limit.get("limit_up_count_10", 0),
        "message": "完整关键指标依据会员解锁。",
    }


def _position_from_ratio(value) -> str:
    if value is None:
        return "数据不足"
    return "上方" if float(value) >= 0 else "下方"


def _trend_state_from_evidence(trend: dict) -> str:
    ma20 = trend.get("close_vs_ma20")
    ma60 = trend.get("close_vs_ma60")
    pct_20d = trend.get("pct_20d")
    if ma20 is None or ma60 is None or pct_20d is None:
        return "数据不足"
    if trend.get("below_ma20") or ma20 < 0 or pct_20d < -0.05:
        return "偏弱"
    if ma20 >= 0 and ma60 >= 0 and pct_20d > 0:
        return "偏强"
    return "中性"


def _free_limit_status(row) -> str:
    if bool(row.get("one_word_limit_up", False)):
        return "一字涨停"
    if bool(row.get("close_limit_up", False)):
        return "涨停"
    if bool(row.get("is_limit_down", False)):
        return "跌停"
    return "无涨停"


def _date_text(value) -> str | None:
    return date_text(value)


def _safe_ranking_snapshot_date(db: Session | None):
    if db is None:
        return None
    try:
        return db.scalar(select(func.max(RankingSnapshot.trade_date)))
    except Exception:
        return None
