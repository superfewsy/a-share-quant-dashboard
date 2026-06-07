"""single active session for regular users

Revision ID: 20260603_0007
Revises: 20260603_0006
Create Date: 2026-06-03
"""
from __future__ import annotations

from alembic import op
import sqlalchemy as sa


revision = "20260603_0007"
down_revision = "20260603_0006"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("users", sa.Column("active_session_id", sa.String(length=64), nullable=True))
    op.add_column("users", sa.Column("active_login_ip", sa.String(length=64), nullable=True))
    op.add_column("users", sa.Column("active_user_agent", sa.String(length=255), nullable=True))
    op.add_column("users", sa.Column("active_login_at", sa.DateTime(timezone=True), nullable=True))
    op.create_index(
        op.f("ix_users_active_session_id"),
        "users",
        ["active_session_id"],
        unique=False,
    )


def downgrade() -> None:
    op.drop_index(op.f("ix_users_active_session_id"), table_name="users")
    op.drop_column("users", "active_login_at")
    op.drop_column("users", "active_user_agent")
    op.drop_column("users", "active_login_ip")
    op.drop_column("users", "active_session_id")
