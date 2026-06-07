from __future__ import annotations

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.api.deps import require_admin
from app.db.session import get_db
from app.models.user import User
from app.schemas.recharge import (
    RechargeCodeAdminRead,
    RechargeCodeCreateRequest,
    RechargeCodeCreateResponse,
)
from app.services.admin_service import admin_overview, data_model_status, list_recharge_codes, list_users
from app.services.ranking_snapshot_service import refresh_ranking_snapshot
from app.services.recharge_service import create_recharge_codes


router = APIRouter()


@router.get("/overview")
def overview(
    db: Session = Depends(get_db),
    current_user: User = Depends(require_admin),
) -> dict:
    _ = current_user
    return admin_overview(db)


@router.get("/users")
def users(
    db: Session = Depends(get_db),
    current_user: User = Depends(require_admin),
    limit: int = Query(default=100, ge=1, le=500),
    offset: int = Query(default=0, ge=0),
) -> list[dict]:
    _ = current_user
    return list_users(db, limit=limit, offset=offset)


@router.get("/recharge-codes", response_model=list[RechargeCodeAdminRead])
def recharge_codes(
    db: Session = Depends(get_db),
    current_user: User = Depends(require_admin),
    limit: int = Query(default=100, ge=1, le=500),
    offset: int = Query(default=0, ge=0),
) -> list[dict]:
    _ = current_user
    return list_recharge_codes(db, limit=limit, offset=offset)


@router.post("/recharge-codes", response_model=RechargeCodeCreateResponse)
def create_admin_recharge_codes(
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


@router.get("/system")
def system_status(
    current_user: User = Depends(require_admin),
) -> dict:
    _ = current_user
    return {
        "status": "ok",
        "data_source": "Tushare Pro",
        "message": "系统运行正常",
    }


@router.get("/data-model-status")
def admin_data_model_status(
    db: Session = Depends(get_db),
    current_user: User = Depends(require_admin),
) -> dict:
    _ = current_user
    return data_model_status(db)


@router.post("/ranking-snapshot/refresh")
def refresh_current_ranking_snapshot(
    db: Session = Depends(get_db),
    current_user: User = Depends(require_admin),
) -> dict:
    _ = current_user
    return refresh_ranking_snapshot(db)
