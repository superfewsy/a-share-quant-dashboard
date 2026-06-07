"""create auth and recharge tables

Revision ID: 20260530_0002
Revises: 20260530_0001
Create Date: 2026-05-30
"""
from __future__ import annotations

from alembic import op
import sqlalchemy as sa


revision = "20260530_0002"
down_revision = "20260530_0001"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "users",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("email", sa.String(length=255), nullable=False),
        sa.Column("username", sa.String(length=64), nullable=False),
        sa.Column("password_hash", sa.String(length=255), nullable=False),
        sa.Column("is_active", sa.Boolean(), nullable=False),
        sa.Column("is_admin", sa.Boolean(), nullable=False),
        sa.Column("subscription_expires_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("last_login_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("email", name="uq_users_email"),
        sa.UniqueConstraint("username", name="uq_users_username"),
    )
    op.create_index("ix_users_email", "users", ["email"], unique=False)
    op.create_index("ix_users_subscription_expires_at", "users", ["subscription_expires_at"], unique=False)
    op.create_index("ix_users_username", "users", ["username"], unique=False)

    op.create_table(
        "recharge_codes",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("code_hash", sa.String(length=128), nullable=False),
        sa.Column("duration_months", sa.Integer(), nullable=False),
        sa.Column("status", sa.String(length=32), nullable=False),
        sa.Column("batch_no", sa.String(length=64), nullable=True),
        sa.Column("note", sa.Text(), nullable=True),
        sa.Column("redeemed_by_user_id", sa.Integer(), nullable=True),
        sa.Column("redeemed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(["redeemed_by_user_id"], ["users.id"]),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("code_hash", name="uq_recharge_codes_code_hash"),
    )
    op.create_index("ix_recharge_codes_batch_no", "recharge_codes", ["batch_no"], unique=False)
    op.create_index("ix_recharge_codes_code_hash", "recharge_codes", ["code_hash"], unique=False)
    op.create_index("ix_recharge_codes_status", "recharge_codes", ["status"], unique=False)

    op.create_table(
        "recharge_redemptions",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("user_id", sa.Integer(), nullable=False),
        sa.Column("recharge_code_id", sa.Integer(), nullable=False),
        sa.Column("duration_months", sa.Integer(), nullable=False),
        sa.Column("before_expires_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("after_expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(["recharge_code_id"], ["recharge_codes.id"]),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"]),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_recharge_redemptions_recharge_code_id", "recharge_redemptions", ["recharge_code_id"], unique=False)
    op.create_index("ix_recharge_redemptions_user_id", "recharge_redemptions", ["user_id"], unique=False)


def downgrade() -> None:
    op.drop_index("ix_recharge_redemptions_user_id", table_name="recharge_redemptions")
    op.drop_index("ix_recharge_redemptions_recharge_code_id", table_name="recharge_redemptions")
    op.drop_table("recharge_redemptions")
    op.drop_index("ix_recharge_codes_status", table_name="recharge_codes")
    op.drop_index("ix_recharge_codes_code_hash", table_name="recharge_codes")
    op.drop_index("ix_recharge_codes_batch_no", table_name="recharge_codes")
    op.drop_table("recharge_codes")
    op.drop_index("ix_users_username", table_name="users")
    op.drop_index("ix_users_subscription_expires_at", table_name="users")
    op.drop_index("ix_users_email", table_name="users")
    op.drop_table("users")

