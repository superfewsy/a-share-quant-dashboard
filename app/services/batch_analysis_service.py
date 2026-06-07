from __future__ import annotations

from sqlalchemy.orm import Session

from app.models.stock import Stock
from app.repositories.daily_bars import get_daily_bars_for_codes
from app.repositories.financial_metrics import get_latest_financial_metrics_for_codes
from app.services.analysis_factors import MIN_REQUIRED_BARS, build_analysis_result


def analyze_stocks_batch(
    db: Session,
    stocks: list[Stock],
    notes: dict[str, str | None] | None = None,
    *,
    detail: bool = False,
) -> list[dict]:
    notes = notes or {}
    stock_map = {stock.ts_code: stock for stock in stocks}
    frame = get_daily_bars_for_codes(db, list(stock_map), limit=260)
    if frame.empty:
        return []
    try:
        financial_metrics = get_latest_financial_metrics_for_codes(db, list(stock_map))
    except Exception:
        financial_metrics = {}

    rows: list[dict] = []
    for ts_code, bars in frame.groupby("ts_code", sort=False):
        if len(bars) < MIN_REQUIRED_BARS:
            continue
        result = build_analysis_result(
            stock_map[ts_code],
            bars.reset_index(drop=True),
            financial_metrics=financial_metrics.get(ts_code),
            detail=detail,
        )
        result["note"] = notes.get(ts_code)
        rows.append(result)

    rows.sort(key=lambda item: item["score"], reverse=True)
    for index, row in enumerate(rows, start=1):
        row["rank"] = index
    return rows
