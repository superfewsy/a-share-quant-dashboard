from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deps import get_current_user, is_active_member
from app.core.config import settings
from app.db.session import get_db
from app.models.user import User
from app.models.stock import Stock
from app.schemas.stock import StockRead
from app.services.usage_limits import consume_free_search


router = APIRouter()


@router.get("", response_model=list[StockRead])
def list_stocks(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
    q: str | None = Query(default=None, description="Search by code or name"),
    limit: int = Query(default=100, ge=1, le=500),
    offset: int = Query(default=0, ge=0),
) -> list[Stock]:
    member = is_active_member(current_user)
    if not member:
        if not q:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="免费用户请先输入股票代码或名称搜索。")
        allowed, _remaining = consume_free_search(current_user.id)
        if not allowed:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"免费用户每日可搜索 {settings.free_daily_search_limit} 次，今日次数已用完。充值码激活后可解锁完整搜索。",
            )
        limit = min(limit, 10)
        offset = 0

    stmt = select(Stock).order_by(Stock.ts_code).limit(limit).offset(offset)
    if q:
        like = f"%{q}%"
        stmt = (
            select(Stock)
            .where(
                (Stock.ts_code.ilike(like))
                | (Stock.symbol.ilike(like))
                | (Stock.name.ilike(like))
                | (Stock.fullname.ilike(like))
                | (Stock.cnspell.ilike(like))
            )
            .order_by(Stock.ts_code)
            .limit(limit)
            .offset(offset)
        )
    return list(db.scalars(stmt).all())
