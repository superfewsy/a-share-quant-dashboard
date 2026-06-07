from __future__ import annotations

from datetime import date
from decimal import Decimal

from sqlalchemy import Date, ForeignKey, Index, Numeric, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base
from app.models.mixins import TimestampMixin


class StockFinancialMetric(TimestampMixin, Base):
    __tablename__ = "stock_financial_metrics"
    __table_args__ = (
        UniqueConstraint("ts_code", "end_date", name="uq_stock_financial_metrics_code_end_date"),
        Index("ix_stock_financial_metrics_code_end_date", "ts_code", "end_date"),
    )

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    ts_code: Mapped[str] = mapped_column(String(16), ForeignKey("stocks.ts_code"), nullable=False, index=True)
    ann_date: Mapped[date | None] = mapped_column(Date)
    end_date: Mapped[date] = mapped_column(Date, nullable=False, index=True)
    eps: Mapped[Decimal | None] = mapped_column(Numeric(20, 4))
    roe: Mapped[Decimal | None] = mapped_column(Numeric(20, 4))
    roe_waa: Mapped[Decimal | None] = mapped_column(Numeric(20, 4))
    grossprofit_margin: Mapped[Decimal | None] = mapped_column(Numeric(20, 4))
    netprofit_margin: Mapped[Decimal | None] = mapped_column(Numeric(20, 4))
    debt_to_assets: Mapped[Decimal | None] = mapped_column(Numeric(20, 4))
    revenue_yoy: Mapped[Decimal | None] = mapped_column(Numeric(20, 4))
    netprofit_yoy: Mapped[Decimal | None] = mapped_column(Numeric(20, 4))
    eps_yoy: Mapped[Decimal | None] = mapped_column(Numeric(20, 4))
    dt_netprofit_yoy: Mapped[Decimal | None] = mapped_column(Numeric(20, 4))
