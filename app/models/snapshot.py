from __future__ import annotations

from datetime import date

from sqlalchemy import Date, Index, Integer, JSON, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base
from app.models.mixins import TimestampMixin


class MarketStateSnapshot(TimestampMixin, Base):
    __tablename__ = "market_state_snapshot"
    __table_args__ = (UniqueConstraint("trade_date", name="uq_market_state_snapshot_trade_date"),)

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    trade_date: Mapped[date] = mapped_column(Date, nullable=False, index=True)
    payload: Mapped[dict] = mapped_column(JSON, nullable=False, default=dict)


class SectorHeatSnapshot(TimestampMixin, Base):
    __tablename__ = "sector_heat_snapshot"
    __table_args__ = (
        UniqueConstraint("trade_date", "industry", name="uq_sector_heat_snapshot_trade_date_industry"),
        Index("ix_sector_heat_snapshot_trade_date_industry", "trade_date", "industry"),
    )

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    trade_date: Mapped[date] = mapped_column(Date, nullable=False, index=True)
    industry: Mapped[str] = mapped_column(String(128), nullable=False, index=True)
    payload: Mapped[dict] = mapped_column(JSON, nullable=False, default=dict)


class RankingSnapshot(TimestampMixin, Base):
    __tablename__ = "ranking_snapshot"
    __table_args__ = (
        UniqueConstraint("trade_date", "ranking_type", "rank", name="uq_ranking_snapshot_trade_type_rank"),
        Index("ix_ranking_snapshot_trade_type_rank", "trade_date", "ranking_type", "rank"),
    )

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    trade_date: Mapped[date] = mapped_column(Date, nullable=False, index=True)
    ranking_type: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    rank: Mapped[int] = mapped_column(Integer, nullable=False, index=True)
    stock_code: Mapped[str] = mapped_column(String(16), nullable=False, index=True)
    payload: Mapped[dict] = mapped_column(JSON, nullable=False, default=dict)


class LimitChainSnapshot(TimestampMixin, Base):
    __tablename__ = "limit_chain_snapshot"
    __table_args__ = (
        UniqueConstraint("trade_date", "stock_code", name="uq_limit_chain_snapshot_trade_stock"),
        Index("ix_limit_chain_snapshot_trade_stock", "trade_date", "stock_code"),
    )

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    trade_date: Mapped[date] = mapped_column(Date, nullable=False, index=True)
    stock_code: Mapped[str] = mapped_column(String(16), nullable=False, index=True)
    payload: Mapped[dict] = mapped_column(JSON, nullable=False, default=dict)
