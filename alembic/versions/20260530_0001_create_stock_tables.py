"""create stock tables

Revision ID: 20260530_0001
Revises:
Create Date: 2026-05-30
"""
from __future__ import annotations

from alembic import op
import sqlalchemy as sa


revision = "20260530_0001"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "stocks",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("ts_code", sa.String(length=16), nullable=False),
        sa.Column("symbol", sa.String(length=16), nullable=False),
        sa.Column("name", sa.String(length=64), nullable=False),
        sa.Column("area", sa.String(length=64), nullable=True),
        sa.Column("industry", sa.String(length=128), nullable=True),
        sa.Column("fullname", sa.String(length=128), nullable=True),
        sa.Column("enname", sa.String(length=256), nullable=True),
        sa.Column("cnspell", sa.String(length=64), nullable=True),
        sa.Column("market", sa.String(length=64), nullable=True),
        sa.Column("exchange", sa.String(length=16), nullable=True),
        sa.Column("curr_type", sa.String(length=16), nullable=True),
        sa.Column("list_status", sa.String(length=8), nullable=True),
        sa.Column("list_date", sa.Date(), nullable=True),
        sa.Column("delist_date", sa.Date(), nullable=True),
        sa.Column("is_hs", sa.String(length=8), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("ts_code", name="uq_stocks_ts_code"),
    )
    op.create_index("ix_stocks_exchange", "stocks", ["exchange"], unique=False)
    op.create_index("ix_stocks_industry", "stocks", ["industry"], unique=False)
    op.create_index("ix_stocks_list_status", "stocks", ["list_status"], unique=False)
    op.create_index("ix_stocks_market", "stocks", ["market"], unique=False)
    op.create_index("ix_stocks_name", "stocks", ["name"], unique=False)
    op.create_index("ix_stocks_symbol", "stocks", ["symbol"], unique=False)
    op.create_index("ix_stocks_ts_code", "stocks", ["ts_code"], unique=False)

    op.create_table(
        "sync_runs",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("job_name", sa.String(length=64), nullable=False),
        sa.Column("status", sa.String(length=32), nullable=False),
        sa.Column("rows_affected", sa.Integer(), nullable=False),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("finished_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("message", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_sync_runs_job_name", "sync_runs", ["job_name"], unique=False)
    op.create_index("ix_sync_runs_status", "sync_runs", ["status"], unique=False)


def downgrade() -> None:
    op.drop_index("ix_sync_runs_status", table_name="sync_runs")
    op.drop_index("ix_sync_runs_job_name", table_name="sync_runs")
    op.drop_table("sync_runs")
    op.drop_index("ix_stocks_ts_code", table_name="stocks")
    op.drop_index("ix_stocks_symbol", table_name="stocks")
    op.drop_index("ix_stocks_name", table_name="stocks")
    op.drop_index("ix_stocks_market", table_name="stocks")
    op.drop_index("ix_stocks_list_status", table_name="stocks")
    op.drop_index("ix_stocks_industry", table_name="stocks")
    op.drop_index("ix_stocks_exchange", table_name="stocks")
    op.drop_table("stocks")

