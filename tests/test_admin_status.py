from __future__ import annotations

from app.models.snapshot import LimitChainSnapshot, MarketStateSnapshot, RankingSnapshot, SectorHeatSnapshot
from app.services import admin_service


def test_admin_data_model_status_survives_missing_snapshot_tables(monkeypatch) -> None:
    snapshot_models = {MarketStateSnapshot, SectorHeatSnapshot, RankingSnapshot, LimitChainSnapshot}

    monkeypatch.setattr(admin_service, "_table_exists", lambda db, model: model not in snapshot_models)
    monkeypatch.setattr(admin_service, "_safe_scalar", lambda db, statement, default=None: default)

    result = admin_service.data_model_status(object())

    assert result["snapshots"]["ranking_snapshot"] is False
    assert result["snapshot_tables_available"]["ranking_snapshot"] is False
    assert "ranking_snapshot" in result["missing_snapshot_tables"]
    assert "快照表暂不可用" in result["diagnostic_message"]


def test_admin_sync_error_message_is_sanitized() -> None:
    raw_error = "sqlalchemy.exc.OperationalError: (psycopg.errors.UndefinedTable) [SQL: select *]"

    assert admin_service._safe_sync_error_message(raw_error) == "最近同步存在异常，详情请查看服务器日志。"
    assert admin_service._safe_sync_error_message("普通同步失败") == "普通同步失败"
