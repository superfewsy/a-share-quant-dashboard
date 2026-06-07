from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.models.daily_bar import DailyBar


router = APIRouter()


@router.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


@router.get("/data-model-status")
def data_model_status(db: Session = Depends(get_db)) -> dict:
    latest_daily_date = db.scalar(select(func.max(DailyBar.trade_date)))
    return {
        "data_source": "Tushare Pro / 本地行情快照",
        "is_local_snapshot": True,
        "is_realtime": False,
        "latest_data_date": latest_daily_date,
        "data_guidance_url": "/data-sources",
        "scoring_guidance_url": "/score-methodology",
        "risk_notice": "所有评分仅用于数据观察和研究辅助，不构成投资建议。",
        "message": "本平台基于本地行情快照、历史行情和模型计算结果展示数据。",
    }
