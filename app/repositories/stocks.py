from __future__ import annotations

from datetime import date

import pandas as pd
from sqlalchemy import func
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from app.models.stock import Stock


DATE_COLUMNS = ["list_date", "delist_date"]
UPSERT_BATCH_SIZE = 1000


def upsert_stocks(db: Session, frame: pd.DataFrame) -> int:
    if frame.empty:
        return 0

    normalized = _normalize(frame)
    total = 0
    for start in range(0, len(normalized), UPSERT_BATCH_SIZE):
        batch = normalized.iloc[start : start + UPSERT_BATCH_SIZE]
        total += _upsert_stock_batch(db, batch.to_dict("records"))
    return total


def _upsert_stock_batch(db: Session, rows: list[dict]) -> int:
    if not rows:
        return 0

    stmt = insert(Stock).values(rows)
    update_columns = {
        column.name: getattr(stmt.excluded, column.name)
        for column in Stock.__table__.columns
        if column.name not in {"id", "ts_code", "created_at", "updated_at"}
    }
    update_columns["updated_at"] = func.now()
    stmt = stmt.on_conflict_do_update(
        constraint="uq_stocks_ts_code",
        set_=update_columns,
    )
    db.execute(stmt)
    return len(rows)


def _normalize(frame: pd.DataFrame) -> pd.DataFrame:
    data = frame.copy()
    expected = [column.name for column in Stock.__table__.columns if column.name not in {"id", "created_at", "updated_at"}]
    for column in expected:
        if column not in data.columns:
            data[column] = None

    for column in ["ts_code", "symbol", "name"]:
        data[column] = data[column].astype(str).str.strip()
    for column in DATE_COLUMNS:
        data[column] = data[column].apply(_parse_date)

    data = data[data["ts_code"].str.len() > 0]
    return data[expected]


def _parse_date(value) -> date | None:
    if value is None or pd.isna(value) or str(value).strip() == "":
        return None
    parsed = pd.to_datetime(str(value), format="%Y%m%d", errors="coerce")
    if pd.isna(parsed):
        return None
    return parsed.date()
