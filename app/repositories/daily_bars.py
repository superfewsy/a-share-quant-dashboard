from __future__ import annotations

from datetime import date

import pandas as pd
from sqlalchemy import func, select
from sqlalchemy.sql import over
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from app.models.daily_bar import DailyBar


UPSERT_BATCH_SIZE = 1000


def upsert_daily_bars(db: Session, frame: pd.DataFrame) -> int:
    if frame.empty:
        return 0
    normalized = normalize_daily_bar_frame(frame)
    total = 0
    for start in range(0, len(normalized), UPSERT_BATCH_SIZE):
        rows = normalized.iloc[start : start + UPSERT_BATCH_SIZE].to_dict("records")
        total += _upsert_batch(db, rows)
    return total


def get_daily_bars(db: Session, ts_code: str, limit: int = 260) -> pd.DataFrame:
    stmt = (
        select(DailyBar)
        .where(DailyBar.ts_code == ts_code)
        .order_by(DailyBar.trade_date.desc())
        .limit(limit)
    )
    rows = list(db.scalars(stmt).all())
    if not rows:
        return pd.DataFrame()
    data = [
        {
            "trade_date": row.trade_date,
            "ts_code": row.ts_code,
            "open": float(row.open or 0),
            "high": float(row.high or 0),
            "low": float(row.low or 0),
            "close": float(row.close or 0),
            "pre_close": float(row.pre_close or 0),
            "change": float(row.change or 0),
            "pct_chg": float(row.pct_chg or 0),
            "vol": float(row.vol or 0),
            "amount": float(row.amount or 0),
            "turnover_rate": float(row.turnover_rate or 0),
            "volume_ratio": _float_or_none(row.volume_ratio),
            "pe": _float_or_none(row.pe),
            "pe_ttm": _float_or_none(row.pe_ttm),
            "pb": _float_or_none(row.pb),
            "ps": _float_or_none(row.ps),
            "ps_ttm": _float_or_none(row.ps_ttm),
            "total_mv": _float_or_none(row.total_mv),
            "circulating_mkt_cap": float(row.circulating_mkt_cap or 0),
            "adj_factor": float(row.adj_factor or 0),
        }
        for row in rows
    ]
    frame = pd.DataFrame(data).sort_values("trade_date").reset_index(drop=True)
    return apply_forward_adjustment(frame)


def get_latest_daily_bar_date(db: Session, ts_code: str) -> date | None:
    return db.scalar(select(func.max(DailyBar.trade_date)).where(DailyBar.ts_code == ts_code))


def get_existing_daily_bar_dates(db: Session, ts_code: str, trade_dates: list[date]) -> set[date]:
    if not trade_dates:
        return set()
    rows = db.scalars(
        select(DailyBar.trade_date).where(
            DailyBar.ts_code == ts_code,
            DailyBar.trade_date.in_(trade_dates),
        )
    ).all()
    return set(rows)


def _upsert_batch(db: Session, rows: list[dict]) -> int:
    if not rows:
        return 0
    stmt = insert(DailyBar).values(rows)
    update_columns = {
        column.name: getattr(stmt.excluded, column.name)
        for column in DailyBar.__table__.columns
        if column.name not in {"id", "ts_code", "trade_date", "created_at", "updated_at"}
    }
    update_columns["updated_at"] = func.now()
    stmt = stmt.on_conflict_do_update(
        constraint="uq_daily_bars_ts_code_trade_date",
        set_=update_columns,
    )
    db.execute(stmt)
    return len(rows)


def normalize_daily_bar_frame(frame: pd.DataFrame) -> pd.DataFrame:
    data = frame.copy()
    aliases = {
        "volume": "vol",
        "turnover_amount": "amount",
        "pct_change": "pct_chg",
        "change_pct": "pct_chg",
    }
    for source, target in aliases.items():
        if source in data.columns and target not in data.columns:
            data[target] = data[source]
    expected = [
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
        "turnover_rate",
        "volume_ratio",
        "pe",
        "pe_ttm",
        "pb",
        "ps",
        "ps_ttm",
        "total_mv",
        "circulating_mkt_cap",
        "adj_factor",
    ]
    if "circ_mv" in data.columns and "circulating_mkt_cap" not in data.columns:
        data["circulating_mkt_cap"] = data["circ_mv"]
    for column in expected:
        if column not in data.columns:
            data[column] = None
    data["ts_code"] = data["ts_code"].astype(str).str.strip()
    data["trade_date"] = data["trade_date"].apply(_parse_date)
    for column in expected:
        if column not in {"ts_code", "trade_date"}:
            data[column] = pd.to_numeric(data[column], errors="coerce")
    data = data.dropna(subset=["ts_code", "trade_date", "close"])
    return data[expected]


def apply_forward_adjustment(frame: pd.DataFrame) -> pd.DataFrame:
    data = frame.copy()
    for column in ["open", "high", "low", "close"]:
        data[column] = pd.to_numeric(data[column], errors="coerce")
        data[f"adj_{column}"] = data[column]

    if data.empty or "adj_factor" not in data.columns:
        return data

    factors = pd.to_numeric(data["adj_factor"], errors="coerce")
    if factors.dropna().empty:
        return data

    latest_factor = factors.dropna().iloc[-1]
    if not latest_factor:
        return data

    ratio = factors / latest_factor
    for column in ["open", "high", "low", "close"]:
        data[f"adj_{column}"] = data[column] * ratio
    return data


def get_daily_bars_for_codes(db: Session, ts_codes: list[str], limit: int = 260) -> pd.DataFrame:
    if not ts_codes:
        return pd.DataFrame()

    row_number = over(
        func.row_number(),
        partition_by=DailyBar.ts_code,
        order_by=DailyBar.trade_date.desc(),
    ).label("row_number")
    subquery = (
        select(
            DailyBar.ts_code,
            DailyBar.trade_date,
            DailyBar.open,
            DailyBar.high,
            DailyBar.low,
            DailyBar.close,
            DailyBar.pre_close,
            DailyBar.change,
            DailyBar.pct_chg,
            DailyBar.vol,
            DailyBar.amount,
            DailyBar.turnover_rate,
            DailyBar.volume_ratio,
            DailyBar.pe,
            DailyBar.pe_ttm,
            DailyBar.pb,
            DailyBar.ps,
            DailyBar.ps_ttm,
            DailyBar.total_mv,
            DailyBar.circulating_mkt_cap,
            DailyBar.adj_factor,
            row_number,
        )
        .where(DailyBar.ts_code.in_(ts_codes))
        .subquery()
    )
    rows = db.execute(select(subquery).where(subquery.c.row_number <= limit)).mappings().all()
    if not rows:
        return pd.DataFrame()

    frame = pd.DataFrame(list(rows)).drop(columns=["row_number"])
    frame = frame.sort_values(["ts_code", "trade_date"]).reset_index(drop=True)
    numeric_columns = [
        "open",
        "high",
        "low",
        "close",
        "pre_close",
        "change",
        "pct_chg",
        "vol",
        "amount",
        "turnover_rate",
        "circulating_mkt_cap",
        "adj_factor",
    ]
    for column in numeric_columns:
        frame[column] = pd.to_numeric(frame[column], errors="coerce").fillna(0)
    for column in ["volume_ratio", "pe", "pe_ttm", "pb", "ps", "ps_ttm", "total_mv"]:
        frame[column] = pd.to_numeric(frame[column], errors="coerce")

    adjusted = [apply_forward_adjustment(group) for _, group in frame.groupby("ts_code", sort=False)]
    return pd.concat(adjusted, ignore_index=True)


def _parse_date(value) -> date | None:
    if value is None or pd.isna(value) or str(value).strip() == "":
        return None
    if isinstance(value, date):
        return value
    text = str(value).strip()
    parsed = pd.to_datetime(text, format="%Y%m%d", errors="coerce")
    if pd.isna(parsed):
        parsed = pd.to_datetime(text, errors="coerce")
    if pd.isna(parsed):
        return None
    return parsed.date()


def _float_or_none(value) -> float | None:
    return None if value is None else float(value)
