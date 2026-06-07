"""extend daily bars short term fields

Revision ID: 20260601_0004
Revises: 20260601_0003
Create Date: 2026-06-01
"""
from __future__ import annotations

from alembic import op
import sqlalchemy as sa


revision = "20260601_0004"
down_revision = "20260601_0003"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("daily_bars", sa.Column("turnover_rate", sa.Numeric(18, 4), nullable=True))
    op.add_column("daily_bars", sa.Column("circulating_mkt_cap", sa.Numeric(20, 4), nullable=True))
    op.add_column("daily_bars", sa.Column("adj_factor", sa.Numeric(18, 6), nullable=True))


def downgrade() -> None:
    op.drop_column("daily_bars", "adj_factor")
    op.drop_column("daily_bars", "circulating_mkt_cap")
    op.drop_column("daily_bars", "turnover_rate")
