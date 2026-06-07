from __future__ import annotations

from datetime import date

import pandas as pd
from sqlalchemy import delete, func, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session
from sqlalchemy.sql import over

from app.models.financial_metric import StockFinancialMetric


MAX_REPORT_PERIODS = 12
FINANCIAL_METRIC_COLUMNS = [
    "ts_code",
    "ann_date",
    "end_date",
    "eps",
    "roe",
    "roe_waa",
    "grossprofit_margin",
    "netprofit_margin",
    "debt_to_assets",
    "revenue_yoy",
    "netprofit_yoy",
    "eps_yoy",
    "dt_netprofit_yoy",
]


def normalize_financial_metrics_frame(frame: pd.DataFrame, *, keep: int = MAX_REPORT_PERIODS) -> pd.DataFrame:
    data = frame.copy()
    if data.empty:
        return pd.DataFrame(columns=FINANCIAL_METRIC_COLUMNS)

    for column in FINANCIAL_METRIC_COLUMNS:
        if column not in data.columns:
            data[column] = None

    or_yoy = pd.to_numeric(data["or_yoy"], errors="coerce") if "or_yoy" in data.columns else pd.Series(pd.NA, index=data.index)
    tr_yoy = pd.to_numeric(data["tr_yoy"], errors="coerce") if "tr_yoy" in data.columns else pd.Series(pd.NA, index=data.index)
    existing_revenue = pd.to_numeric(data["revenue_yoy"], errors="coerce")
    data["revenue_yoy"] = existing_revenue.combine_first(or_yoy).combine_first(tr_yoy)
    if "basic_eps_yoy" in data.columns:
        data["eps_yoy"] = pd.to_numeric(data["eps_yoy"], errors="coerce").combine_first(
            pd.to_numeric(data["basic_eps_yoy"], errors="coerce")
        )

    data["ts_code"] = data["ts_code"].astype(str).str.strip()
    data["ann_date"] = data["ann_date"].apply(_parse_date)
    data["end_date"] = data["end_date"].apply(_parse_date)
    for column in FINANCIAL_METRIC_COLUMNS:
        if column not in {"ts_code", "ann_date", "end_date"}:
            data[column] = pd.to_numeric(data[column], errors="coerce")

    data = data.dropna(subset=["ts_code", "end_date"])
    data = data.sort_values(["ts_code", "end_date", "ann_date"], ascending=[True, False, False])
    data = data.drop_duplicates(subset=["ts_code", "end_date"], keep="first")
    data = data.groupby("ts_code", sort=False).head(keep)
    return data[FINANCIAL_METRIC_COLUMNS].reset_index(drop=True)


def upsert_financial_metrics(db: Session, frame: pd.DataFrame) -> int:
    normalized = normalize_financial_metrics_frame(frame)
    if normalized.empty:
        return 0
    rows = normalized.astype(object).where(pd.notna(normalized), None).to_dict("records")
    stmt = insert(StockFinancialMetric).values(rows)
    update_columns = {
        column.name: getattr(stmt.excluded, column.name)
        for column in StockFinancialMetric.__table__.columns
        if column.name not in {"id", "ts_code", "end_date", "created_at", "updated_at"}
    }
    update_columns["updated_at"] = func.now()
    db.execute(
        stmt.on_conflict_do_update(
            constraint="uq_stock_financial_metrics_code_end_date",
            set_=update_columns,
        )
    )
    return len(rows)


def prune_financial_metrics(db: Session, ts_codes: list[str], *, keep: int = MAX_REPORT_PERIODS) -> None:
    for ts_code in sorted(set(ts_codes)):
        stale_ids = list(
            db.scalars(
                select(StockFinancialMetric.id)
                .where(StockFinancialMetric.ts_code == ts_code)
                .order_by(StockFinancialMetric.end_date.desc())
                .offset(keep)
            ).all()
        )
        if stale_ids:
            db.execute(delete(StockFinancialMetric).where(StockFinancialMetric.id.in_(stale_ids)))


def get_latest_financial_metrics(db: Session, ts_code: str) -> dict:
    row = db.scalar(
        select(StockFinancialMetric)
        .where(StockFinancialMetric.ts_code == ts_code)
        .order_by(StockFinancialMetric.end_date.desc())
        .limit(1)
    )
    return _metric_dict(row) if isinstance(row, StockFinancialMetric) else {}


def get_latest_financial_metrics_for_codes(db: Session, ts_codes: list[str]) -> dict[str, dict]:
    if not ts_codes:
        return {}
    row_number = over(
        func.row_number(),
        partition_by=StockFinancialMetric.ts_code,
        order_by=StockFinancialMetric.end_date.desc(),
    ).label("row_number")
    subquery = select(StockFinancialMetric, row_number).where(StockFinancialMetric.ts_code.in_(ts_codes)).subquery()
    rows = db.execute(select(subquery).where(subquery.c.row_number == 1)).mappings().all()
    return {row["ts_code"]: _mapping_metric_dict(row) for row in rows}


def _metric_dict(row: StockFinancialMetric) -> dict:
    return {
        column: getattr(row, column)
        if column in {"ann_date", "end_date"}
        else _float_or_none(getattr(row, column))
        for column in FINANCIAL_METRIC_COLUMNS
        if column != "ts_code"
    } | {"ts_code": row.ts_code}


def _mapping_metric_dict(row: dict) -> dict:
    return {
        column: row.get(column)
        if column in {"ts_code", "ann_date", "end_date"}
        else _float_or_none(row.get(column))
        for column in FINANCIAL_METRIC_COLUMNS
    }


def _parse_date(value) -> date | None:
    if value is None or pd.isna(value) or str(value).strip() == "":
        return None
    if isinstance(value, date):
        return value
    parsed = pd.to_datetime(str(value).strip(), format="%Y%m%d", errors="coerce")
    if pd.isna(parsed):
        parsed = pd.to_datetime(value, errors="coerce")
    return None if pd.isna(parsed) else parsed.date()


def _float_or_none(value) -> float | None:
    return None if value is None else float(value)
