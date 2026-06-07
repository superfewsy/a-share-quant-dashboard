"""commercial SaaS upgrade fields

Revision ID: 20260603_0006
Revises: 20260601_0005
Create Date: 2026-06-03
"""
from __future__ import annotations

from alembic import op
import sqlalchemy as sa


revision = "20260603_0006"
down_revision = "20260601_0005"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "users",
        sa.Column("risk_acknowledged", sa.Boolean(), server_default=sa.false(), nullable=False),
    )
    op.add_column("users", sa.Column("risk_acknowledged_at", sa.DateTime(timezone=True), nullable=True))
    op.add_column("users", sa.Column("risk_acknowledged_ip", sa.String(length=64), nullable=True))
    op.add_column(
        "users",
        sa.Column("terms_accepted", sa.Boolean(), server_default=sa.false(), nullable=False),
    )
    op.add_column("users", sa.Column("terms_accepted_at", sa.DateTime(timezone=True), nullable=True))

    op.add_column("recharge_codes", sa.Column("code_preview", sa.String(length=32), nullable=True))
    op.add_column(
        "recharge_codes",
        sa.Column("code_type", sa.String(length=32), server_default="days", nullable=False),
    )
    op.add_column("recharge_codes", sa.Column("code_value", sa.Integer(), nullable=True))
    op.add_column("recharge_codes", sa.Column("created_by_user_id", sa.Integer(), nullable=True))
    op.add_column("recharge_codes", sa.Column("expires_at", sa.DateTime(timezone=True), nullable=True))
    op.create_foreign_key(
        "fk_recharge_codes_created_by_user_id_users",
        "recharge_codes",
        "users",
        ["created_by_user_id"],
        ["id"],
    )
    op.create_index(
        op.f("ix_recharge_codes_created_by_user_id"),
        "recharge_codes",
        ["created_by_user_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_recharge_codes_code_preview"),
        "recharge_codes",
        ["code_preview"],
        unique=False,
    )
    op.create_index(
        op.f("ix_recharge_codes_expires_at"),
        "recharge_codes",
        ["expires_at"],
        unique=False,
    )

    op.add_column(
        "recharge_redemptions",
        sa.Column("risk_acknowledged", sa.Boolean(), server_default=sa.false(), nullable=False),
    )
    op.add_column(
        "recharge_redemptions",
        sa.Column("risk_acknowledged_at", sa.DateTime(timezone=True), nullable=True),
    )
    op.add_column(
        "recharge_redemptions",
        sa.Column("risk_acknowledged_ip", sa.String(length=64), nullable=True),
    )


def downgrade() -> None:
    op.drop_column("recharge_redemptions", "risk_acknowledged_ip")
    op.drop_column("recharge_redemptions", "risk_acknowledged_at")
    op.drop_column("recharge_redemptions", "risk_acknowledged")

    op.drop_index(op.f("ix_recharge_codes_expires_at"), table_name="recharge_codes")
    op.drop_index(op.f("ix_recharge_codes_code_preview"), table_name="recharge_codes")
    op.drop_index(op.f("ix_recharge_codes_created_by_user_id"), table_name="recharge_codes")
    op.drop_constraint(
        "fk_recharge_codes_created_by_user_id_users",
        "recharge_codes",
        type_="foreignkey",
    )
    op.drop_column("recharge_codes", "expires_at")
    op.drop_column("recharge_codes", "created_by_user_id")
    op.drop_column("recharge_codes", "code_value")
    op.drop_column("recharge_codes", "code_type")
    op.drop_column("recharge_codes", "code_preview")

    op.drop_column("users", "terms_accepted_at")
    op.drop_column("users", "terms_accepted")
    op.drop_column("users", "risk_acknowledged_ip")
    op.drop_column("users", "risk_acknowledged_at")
    op.drop_column("users", "risk_acknowledged")
