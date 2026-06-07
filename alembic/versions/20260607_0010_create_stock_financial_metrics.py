"""create stock financial metrics

Revision ID: 20260607_0010
Revises: 20260606_0009
Create Date: 2026-06-07
"""
from __future__ import annotations

from alembic import op
import sqlalchemy as sa


revision = "20260607_0010"
down_revision = "20260606_0009"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "stock_financial_metrics",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("ts_code", sa.String(length=16), nullable=False),
        sa.Column("ann_date", sa.Date(), nullable=True),
        sa.Column("end_date", sa.Date(), nullable=False),
        sa.Column("eps", sa.Numeric(20, 4), nullable=True),
        sa.Column("roe", sa.Numeric(20, 4), nullable=True),
        sa.Column("roe_waa", sa.Numeric(20, 4), nullable=True),
        sa.Column("grossprofit_margin", sa.Numeric(20, 4), nullable=True),
        sa.Column("netprofit_margin", sa.Numeric(20, 4), nullable=True),
        sa.Column("debt_to_assets", sa.Numeric(20, 4), nullable=True),
        sa.Column("revenue_yoy", sa.Numeric(20, 4), nullable=True),
        sa.Column("netprofit_yoy", sa.Numeric(20, 4), nullable=True),
        sa.Column("eps_yoy", sa.Numeric(20, 4), nullable=True),
        sa.Column("dt_netprofit_yoy", sa.Numeric(20, 4), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(["ts_code"], ["stocks.ts_code"]),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("ts_code", "end_date", name="uq_stock_financial_metrics_code_end_date"),
    )
    op.create_index(op.f("ix_stock_financial_metrics_ts_code"), "stock_financial_metrics", ["ts_code"], unique=False)
    op.create_index(op.f("ix_stock_financial_metrics_end_date"), "stock_financial_metrics", ["end_date"], unique=False)
    op.create_index(
        "ix_stock_financial_metrics_code_end_date",
        "stock_financial_metrics",
        ["ts_code", "end_date"],
        unique=False,
    )


def downgrade() -> None:
    op.drop_index("ix_stock_financial_metrics_code_end_date", table_name="stock_financial_metrics")
    op.drop_index(op.f("ix_stock_financial_metrics_end_date"), table_name="stock_financial_metrics")
    op.drop_index(op.f("ix_stock_financial_metrics_ts_code"), table_name="stock_financial_metrics")
    op.drop_table("stock_financial_metrics")
