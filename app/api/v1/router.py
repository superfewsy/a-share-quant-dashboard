from __future__ import annotations

from fastapi import APIRouter

from app.api.v1 import admin, analysis, auth, rankings, recharge, stocks, system, watchlist


api_router = APIRouter()
api_router.include_router(system.router, tags=["system"])
api_router.include_router(auth.router, prefix="/auth", tags=["auth"])
api_router.include_router(recharge.router, prefix="/recharge", tags=["recharge"])
api_router.include_router(admin.router, prefix="/admin", tags=["admin"])
api_router.include_router(stocks.router, prefix="/stocks", tags=["stocks"])
api_router.include_router(analysis.router, prefix="/analysis", tags=["analysis"])
api_router.include_router(watchlist.router, prefix="/watchlist", tags=["watchlist"])
api_router.include_router(rankings.router, prefix="/rankings", tags=["rankings"])
