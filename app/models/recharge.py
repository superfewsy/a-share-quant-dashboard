from __future__ import annotations

from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, Integer, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base
from app.models.mixins import TimestampMixin


class RechargeCode(TimestampMixin, Base):
    __tablename__ = "recharge_codes"
    __table_args__ = (
        UniqueConstraint("code_hash", name="uq_recharge_codes_code_hash"),
    )

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    code_hash: Mapped[str] = mapped_column(String(128), nullable=False, index=True)
    code_preview: Mapped[str | None] = mapped_column(String(32), index=True)
    code_type: Mapped[str] = mapped_column(String(32), default="days", nullable=False)
    code_value: Mapped[int | None] = mapped_column(Integer)
    duration_months: Mapped[int] = mapped_column(Integer, nullable=False)
    status: Mapped[str] = mapped_column(String(32), default="available", nullable=False, index=True)
    batch_no: Mapped[str | None] = mapped_column(String(64), index=True)
    note: Mapped[str | None] = mapped_column(Text)
    created_by_user_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"), index=True)
    expires_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), index=True)
    redeemed_by_user_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"))
    redeemed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    creator: Mapped["User | None"] = relationship(
        back_populates="created_recharge_codes",
        foreign_keys=[created_by_user_id],
    )
    redeemed_by: Mapped["User | None"] = relationship(foreign_keys=[redeemed_by_user_id])
    redemption: Mapped["RechargeRedemption | None"] = relationship(back_populates="recharge_code")


class RechargeRedemption(TimestampMixin, Base):
    __tablename__ = "recharge_redemptions"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), nullable=False, index=True)
    recharge_code_id: Mapped[int] = mapped_column(ForeignKey("recharge_codes.id"), nullable=False, index=True)
    duration_months: Mapped[int] = mapped_column(Integer, nullable=False)
    before_expires_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    after_expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    risk_acknowledged: Mapped[bool] = mapped_column(default=False, nullable=False)
    risk_acknowledged_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    risk_acknowledged_ip: Mapped[str | None] = mapped_column(String(64))

    user: Mapped["User"] = relationship(back_populates="redemptions")
    recharge_code: Mapped["RechargeCode"] = relationship(back_populates="redemption")
