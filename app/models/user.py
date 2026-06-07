from __future__ import annotations

from datetime import datetime

from sqlalchemy import DateTime, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base
from app.models.mixins import TimestampMixin


class User(TimestampMixin, Base):
    __tablename__ = "users"
    __table_args__ = (
        UniqueConstraint("email", name="uq_users_email"),
        UniqueConstraint("username", name="uq_users_username"),
    )

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    email: Mapped[str] = mapped_column(String(255), nullable=False, index=True)
    username: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    password_hash: Mapped[str] = mapped_column(String(255), nullable=False)
    is_active: Mapped[bool] = mapped_column(default=True, nullable=False)
    is_admin: Mapped[bool] = mapped_column(default=False, nullable=False)
    subscription_expires_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), index=True)
    last_login_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    active_session_id: Mapped[str | None] = mapped_column(String(64), index=True)
    active_login_ip: Mapped[str | None] = mapped_column(String(64))
    active_user_agent: Mapped[str | None] = mapped_column(String(255))
    active_login_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    risk_acknowledged: Mapped[bool] = mapped_column(default=False, nullable=False)
    risk_acknowledged_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    risk_acknowledged_ip: Mapped[str | None] = mapped_column(String(64))
    terms_accepted: Mapped[bool] = mapped_column(default=False, nullable=False)
    terms_accepted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    redemptions: Mapped[list["RechargeRedemption"]] = relationship(back_populates="user")
    created_recharge_codes: Mapped[list["RechargeCode"]] = relationship(
        back_populates="creator",
        foreign_keys="RechargeCode.created_by_user_id",
    )
    watchlist_items: Mapped[list["WatchlistItem"]] = relationship(
        back_populates="user",
        cascade="all, delete-orphan",
    )
