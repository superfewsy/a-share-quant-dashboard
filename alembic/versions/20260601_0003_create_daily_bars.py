"""create daily bars

Revision ID: 20260601_0003
Revises: 20260530_0002
Create Date: 2026-06-01
"""
from __future__ import annotations

from alembic import op
import sqlalchemy as sa


revision = "20260601_0003"
down_revision = "20260530_0002"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "daily_bars",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("ts_code", sa.String(length=16), nullable=False),
        sa.Column("trade_date", sa.Date(), nullable=False),
        sa.Column("open", sa.Numeric(18, 4), nullable=True),
        sa.Column("high", sa.Numeric(18, 4), nullable=True),
        sa.Column("low", sa.Numeric(18, 4), nullable=True),
        sa.Column("close", sa.Numeric(18, 4), nullable=True),
        sa.Column("pre_close", sa.Numeric(18, 4), nullable=True),
        sa.Column("change", sa.Numeric(18, 4), nullable=True),
        sa.Column("pct_chg", sa.Numeric(18, 4), nullable=True),
        sa.Column("vol", sa.Numeric(20, 4), nullable=True),
        sa.Column("amount", sa.Numeric(20, 4), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(["ts_code"], ["stocks.ts_code"]),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("ts_code", "trade_date", name="uq_daily_bars_ts_code_trade_date"),
    )
    op.create_index("ix_daily_bars_ts_code_trade_date", "daily_bars", ["ts_code", "trade_date"], unique=False)


def downgrade() -> None:
    op.drop_index("ix_daily_bars_ts_code_trade_date", table_name="daily_bars")
    op.drop_table("daily_bars")
