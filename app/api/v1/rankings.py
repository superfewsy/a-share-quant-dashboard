from __future__ import annotations

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.api.deps import require_active_subscription
from app.db.session import get_db
from app.models.user import User
from app.services.snapshot_cache import list_ranking_snapshot


router = APIRouter()


@router.get("")
def rankings(
    db: Session = Depends(get_db),
    current_user: User = Depends(require_active_subscription),
    ranking_type: str = Query(default="comprehensive", max_length=64),
    limit: int = Query(default=50, ge=1, le=100),
) -> list[dict]:
    _ = current_user
    return list_ranking_snapshot(db, ranking_type=ranking_type, limit=limit)
