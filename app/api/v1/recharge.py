from __future__ import annotations

from fastapi import APIRouter, Depends, Request
from fastapi import HTTPException
from sqlalchemy.orm import Session

from app.api.deps import get_current_user, require_admin
from app.db.session import get_db
from app.models.user import User
from app.schemas.recharge import (
    RechargeCodeCreateRequest,
    RechargeCodeCreateResponse,
    RechargeRedeemRequest,
    RechargeRedeemResponse,
)
from app.services.recharge_service import create_recharge_codes, redeem_recharge_code
from app.services.recharge_risk import recharge_risk_guard


router = APIRouter()


@router.post("/redeem", response_model=RechargeRedeemResponse)
def redeem(
    payload: RechargeRedeemRequest,
    request: Request,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> RechargeRedeemResponse:
    client_ip = request.client.host if request.client else "unknown"
    recharge_risk_guard.assert_allowed(current_user.id, client_ip)
    try:
        expires_at, months, days = redeem_recharge_code(
            db,
            current_user,
            payload.code,
            risk_acknowledged=payload.risk_acknowledged,
            risk_acknowledged_ip=client_ip,
        )
    except HTTPException:
        recharge_risk_guard.record_failure(current_user.id, client_ip)
        raise
    recharge_risk_guard.clear_failures(current_user.id, client_ip)
    return RechargeRedeemResponse(duration_months=months, duration_days=days, subscription_expires_at=expires_at)


@router.post("/admin/codes", response_model=RechargeCodeCreateResponse)
def create_codes(
    payload: RechargeCodeCreateRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_admin),
) -> RechargeCodeCreateResponse:
    codes = create_recharge_codes(
        db,
        duration_months=payload.duration_months,
        duration_days=payload.duration_days,
        count=payload.count,
        created_by_user_id=current_user.id,
        batch_no=payload.batch_no,
        note=payload.note,
        expires_at=payload.expires_at,
    )
    return RechargeCodeCreateResponse(
        duration_months=payload.duration_months or 0,
        duration_days=payload.duration_days or (payload.duration_months or 0) * 30,
        count=len(codes),
        codes=codes,
    )
