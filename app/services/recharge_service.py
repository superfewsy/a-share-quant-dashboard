from __future__ import annotations

from datetime import datetime, timedelta, timezone

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.security import generate_recharge_code, hash_recharge_code
from app.models.recharge import RechargeCode, RechargeRedemption
from app.models.user import User


def create_recharge_codes(
    db: Session,
    *,
    duration_months: int | None = None,
    duration_days: int | None = None,
    count: int,
    created_by_user_id: int | None = None,
    batch_no: str | None = None,
    note: str | None = None,
    expires_at: datetime | None = None,
) -> list[str]:
    effective_days = _effective_duration_days(duration_months=duration_months, duration_days=duration_days)
    legacy_months = duration_months or 0
    codes: list[str] = []
    while len(codes) < count:
        code = generate_recharge_code()
        recharge_code = RechargeCode(
            code_hash=hash_recharge_code(code),
            code_preview=_code_preview(code),
            code_type="days",
            code_value=effective_days,
            duration_months=legacy_months,
            created_by_user_id=created_by_user_id,
            batch_no=batch_no,
            note=note,
            expires_at=expires_at,
        )
        db.add(recharge_code)
        try:
            db.flush()
        except IntegrityError:
            db.rollback()
            continue
        codes.append(code)
    db.commit()
    return codes


def redeem_recharge_code(
    db: Session,
    user: User,
    code: str,
    *,
    risk_acknowledged: bool = False,
    risk_acknowledged_ip: str | None = None,
) -> tuple[datetime, int, int]:
    if not risk_acknowledged:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="请先勾选充值风险确认")

    code_hash = hash_recharge_code(code)
    recharge_code = db.scalar(
        select(RechargeCode).where(RechargeCode.code_hash == code_hash).with_for_update()
    )
    if recharge_code is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="充值码不存在")
    if recharge_code.status != "available":
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="充值码已使用或不可用")

    now = datetime.now(timezone.utc)
    if recharge_code.expires_at is not None and recharge_code.expires_at <= now:
        recharge_code.status = "expired"
        db.commit()
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="充值码已过期")

    base_time = user.subscription_expires_at
    if base_time is None or base_time < now:
        base_time = now
    duration_days = _recharge_code_duration_days(recharge_code)
    new_expires_at = base_time + timedelta(days=duration_days)

    redemption = RechargeRedemption(
        user_id=user.id,
        recharge_code_id=recharge_code.id,
        duration_months=recharge_code.duration_months,
        before_expires_at=user.subscription_expires_at,
        after_expires_at=new_expires_at,
        risk_acknowledged=True,
        risk_acknowledged_at=now,
        risk_acknowledged_ip=risk_acknowledged_ip,
    )
    recharge_code.status = "redeemed"
    recharge_code.redeemed_by_user_id = user.id
    recharge_code.redeemed_at = now
    user.subscription_expires_at = new_expires_at

    db.add(redemption)
    db.commit()
    db.refresh(user)
    return user.subscription_expires_at, recharge_code.duration_months, duration_days


def _effective_duration_days(*, duration_months: int | None = None, duration_days: int | None = None) -> int:
    if duration_days is not None and duration_days > 0:
        return duration_days
    if duration_months is not None and duration_months > 0:
        return duration_months * 30
    raise ValueError("请选择充值码时长")


def _recharge_code_duration_days(recharge_code: RechargeCode) -> int:
    if recharge_code.code_type == "days" and recharge_code.code_value and recharge_code.code_value > 0:
        return recharge_code.code_value
    return _effective_duration_days(duration_months=recharge_code.duration_months)


def _code_preview(code: str) -> str:
    parts = code.split("-")
    if len(parts) >= 2:
        return f"{parts[0]}-****-****-{parts[-1]}"
    normalized = code.strip()
    return f"{normalized[:4]}****{normalized[-4:]}"
