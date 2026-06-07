"""add daily basic valuation fields

Revision ID: 20260606_0009
Revises: 20260603_0008
Create Date: 2026-06-06
"""
from __future__ import annotations

from alembic import op
import sqlalchemy as sa


revision = "20260606_0009"
down_revision = "20260603_0008"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("daily_bars", sa.Column("volume_ratio", sa.Numeric(18, 4), nullable=True))
    op.add_column("daily_bars", sa.Column("pe", sa.Numeric(20, 4), nullable=True))
    op.add_column("daily_bars", sa.Column("pe_ttm", sa.Numeric(20, 4), nullable=True))
    op.add_column("daily_bars", sa.Column("pb", sa.Numeric(20, 4), nullable=True))
    op.add_column("daily_bars", sa.Column("ps", sa.Numeric(20, 4), nullable=True))
    op.add_column("daily_bars", sa.Column("ps_ttm", sa.Numeric(20, 4), nullable=True))
    op.add_column("daily_bars", sa.Column("total_mv", sa.Numeric(20, 4), nullable=True))


def downgrade() -> None:
    op.drop_column("daily_bars", "total_mv")
    op.drop_column("daily_bars", "ps_ttm")
    op.drop_column("daily_bars", "ps")
    op.drop_column("daily_bars", "pb")
    op.drop_column("daily_bars", "pe_ttm")
    op.drop_column("daily_bars", "pe")
    op.drop_column("daily_bars", "volume_ratio")
