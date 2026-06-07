"""create snapshot cache tables

Revision ID: 20260603_0008
Revises: 20260603_0007
Create Date: 2026-06-03
"""
from __future__ import annotations

from alembic import op
import sqlalchemy as sa


revision = "20260603_0008"
down_revision = "20260603_0007"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "market_state_snapshot",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("trade_date", sa.Date(), nullable=False),
        sa.Column("payload", sa.JSON(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("trade_date", name="uq_market_state_snapshot_trade_date"),
    )
    op.create_index(op.f("ix_market_state_snapshot_trade_date"), "market_state_snapshot", ["trade_date"], unique=False)

    op.create_table(
        "sector_heat_snapshot",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("trade_date", sa.Date(), nullable=False),
        sa.Column("industry", sa.String(length=128), nullable=False),
        sa.Column("payload", sa.JSON(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("trade_date", "industry", name="uq_sector_heat_snapshot_trade_date_industry"),
    )
    op.create_index(op.f("ix_sector_heat_snapshot_trade_date"), "sector_heat_snapshot", ["trade_date"], unique=False)
    op.create_index(op.f("ix_sector_heat_snapshot_industry"), "sector_heat_snapshot", ["industry"], unique=False)
    op.create_index(
        "ix_sector_heat_snapshot_trade_date_industry",
        "sector_heat_snapshot",
        ["trade_date", "industry"],
        unique=False,
    )

    op.create_table(
        "ranking_snapshot",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("trade_date", sa.Date(), nullable=False),
        sa.Column("ranking_type", sa.String(length=64), nullable=False),
        sa.Column("rank", sa.Integer(), nullable=False),
        sa.Column("stock_code", sa.String(length=16), nullable=False),
        sa.Column("payload", sa.JSON(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("trade_date", "ranking_type", "rank", name="uq_ranking_snapshot_trade_type_rank"),
    )
    op.create_index(op.f("ix_ranking_snapshot_trade_date"), "ranking_snapshot", ["trade_date"], unique=False)
    op.create_index(op.f("ix_ranking_snapshot_ranking_type"), "ranking_snapshot", ["ranking_type"], unique=False)
    op.create_index(op.f("ix_ranking_snapshot_rank"), "ranking_snapshot", ["rank"], unique=False)
    op.create_index(op.f("ix_ranking_snapshot_stock_code"), "ranking_snapshot", ["stock_code"], unique=False)
    op.create_index(
        "ix_ranking_snapshot_trade_type_rank",
        "ranking_snapshot",
        ["trade_date", "ranking_type", "rank"],
        unique=False,
    )

    op.create_table(
        "limit_chain_snapshot",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("trade_date", sa.Date(), nullable=False),
        sa.Column("stock_code", sa.String(length=16), nullable=False),
        sa.Column("payload", sa.JSON(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("trade_date", "stock_code", name="uq_limit_chain_snapshot_trade_stock"),
    )
    op.create_index(op.f("ix_limit_chain_snapshot_trade_date"), "limit_chain_snapshot", ["trade_date"], unique=False)
    op.create_index(op.f("ix_limit_chain_snapshot_stock_code"), "limit_chain_snapshot", ["stock_code"], unique=False)
    op.create_index(
        "ix_limit_chain_snapshot_trade_stock",
        "limit_chain_snapshot",
        ["trade_date", "stock_code"],
        unique=False,
    )


def downgrade() -> None:
    op.drop_index("ix_limit_chain_snapshot_trade_stock", table_name="limit_chain_snapshot")
    op.drop_index(op.f("ix_limit_chain_snapshot_stock_code"), table_name="limit_chain_snapshot")
    op.drop_index(op.f("ix_limit_chain_snapshot_trade_date"), table_name="limit_chain_snapshot")
    op.drop_table("limit_chain_snapshot")

    op.drop_index("ix_ranking_snapshot_trade_type_rank", table_name="ranking_snapshot")
    op.drop_index(op.f("ix_ranking_snapshot_stock_code"), table_name="ranking_snapshot")
    op.drop_index(op.f("ix_ranking_snapshot_rank"), table_name="ranking_snapshot")
    op.drop_index(op.f("ix_ranking_snapshot_ranking_type"), table_name="ranking_snapshot")
    op.drop_index(op.f("ix_ranking_snapshot_trade_date"), table_name="ranking_snapshot")
    op.drop_table("ranking_snapshot")

    op.drop_index("ix_sector_heat_snapshot_trade_date_industry", table_name="sector_heat_snapshot")
    op.drop_index(op.f("ix_sector_heat_snapshot_industry"), table_name="sector_heat_snapshot")
    op.drop_index(op.f("ix_sector_heat_snapshot_trade_date"), table_name="sector_heat_snapshot")
    op.drop_table("sector_heat_snapshot")

    op.drop_index(op.f("ix_market_state_snapshot_trade_date"), table_name="market_state_snapshot")
    op.drop_table("market_state_snapshot")
