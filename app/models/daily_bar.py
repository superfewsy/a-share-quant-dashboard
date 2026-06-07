from __future__ import annotations

from datetime import date
from decimal import Decimal

from sqlalchemy import Date, ForeignKey, Index, Numeric, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base
from app.models.mixins import TimestampMixin


class DailyBar(TimestampMixin, Base):
    __tablename__ = "daily_bars"
    __table_args__ = (
        UniqueConstraint("ts_code", "trade_date", name="uq_daily_bars_ts_code_trade_date"),
        Index("ix_daily_bars_ts_code_trade_date", "ts_code", "trade_date"),
    )

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    ts_code: Mapped[str] = mapped_column(String(16), ForeignKey("stocks.ts_code"), nullable=False)
    trade_date: Mapped[date] = mapped_column(Date, nullable=False)
    open: Mapped[Decimal | None] = mapped_column(Numeric(18, 4))
    high: Mapped[Decimal | None] = mapped_column(Numeric(18, 4))
    low: Mapped[Decimal | None] = mapped_column(Numeric(18, 4))
    close: Mapped[Decimal | None] = mapped_column(Numeric(18, 4))
    pre_close: Mapped[Decimal | None] = mapped_column(Numeric(18, 4))
    change: Mapped[Decimal | None] = mapped_column(Numeric(18, 4))
    pct_chg: Mapped[Decimal | None] = mapped_column(Numeric(18, 4))
    vol: Mapped[Decimal | None] = mapped_column(Numeric(20, 4))
    amount: Mapped[Decimal | None] = mapped_column(Numeric(20, 4))
    turnover_rate: Mapped[Decimal | None] = mapped_column(Numeric(18, 4))
    volume_ratio: Mapped[Decimal | None] = mapped_column(Numeric(18, 4))
    pe: Mapped[Decimal | None] = mapped_column(Numeric(20, 4))
    pe_ttm: Mapped[Decimal | None] = mapped_column(Numeric(20, 4))
    pb: Mapped[Decimal | None] = mapped_column(Numeric(20, 4))
    ps: Mapped[Decimal | None] = mapped_column(Numeric(20, 4))
    ps_ttm: Mapped[Decimal | None] = mapped_column(Numeric(20, 4))
    total_mv: Mapped[Decimal | None] = mapped_column(Numeric(20, 4))
    circulating_mkt_cap: Mapped[Decimal | None] = mapped_column(Numeric(20, 4))
    adj_factor: Mapped[Decimal | None] = mapped_column(Numeric(18, 6))
