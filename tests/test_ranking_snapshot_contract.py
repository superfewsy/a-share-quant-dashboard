from __future__ import annotations

from datetime import date
from types import SimpleNamespace

import pytest
from fastapi import HTTPException
from sqlalchemy.exc import SQLAlchemyError

from app.services import ranking_snapshot_service
from app.services.snapshot_cache import list_ranking_snapshot


class ScalarRows:
    def __init__(self, rows):
        self._rows = rows

    def all(self):
        return self._rows


class FakeSnapshotDb:
    def __init__(self):
        self.scalar_values = iter([date(2026, 5, 29), date(2026, 6, 4)])

    def scalar(self, statement):
        return next(self.scalar_values)

    def scalars(self, statement):
        row = SimpleNamespace(
            trade_date=date(2026, 5, 29),
            ranking_type="comprehensive",
            rank=1,
            stock_code="600519.SH",
            payload={"ts_code": "600519.SH", "name": "贵州茅台", "score": 80},
        )
        return ScalarRows([row])


def test_ranking_snapshot_returns_snapshot_date_and_stale_warning() -> None:
    result = list_ranking_snapshot(FakeSnapshotDb(), ranking_type="comprehensive", limit=10)

    assert result["items"][0]["ranking_snapshot_date"] == date(2026, 5, 29)
    assert result["items"][0]["daily_bar_latest_date"] == date(2026, 6, 4)
    assert result["meta"]["is_stale"] is True
    assert "排行快照日期为 2026-05-29" in result["meta"]["warning"]


class MissingSnapshotDb:
    def __init__(self):
        self.rollbacks = 0

    def scalar(self, statement):
        raise SQLAlchemyError("ranking_snapshot missing")

    def rollback(self):
        self.rollbacks += 1


def test_ranking_snapshot_missing_table_returns_friendly_message() -> None:
    db = MissingSnapshotDb()

    with pytest.raises(HTTPException) as exc:
        list_ranking_snapshot(db, ranking_type="comprehensive", limit=10)

    assert exc.value.status_code == 503
    assert exc.value.detail == "排行榜数据正在生成中，请稍后查看。"
    assert db.rollbacks == 1


class FakeRefreshDb:
    def __init__(self):
        self.scalar_values = iter([date(2026, 5, 29), date(2026, 6, 4)])
        self.added = []
        self.commits = 0
        self.rollbacks = 0
        self.executed = 0

    def scalar(self, statement):
        return next(self.scalar_values)

    def scalars(self, statement):
        return ScalarRows([SimpleNamespace(ts_code="600519.SH", name="贵州茅台")])

    def execute(self, statement):
        self.executed += 1

    def add(self, item):
        self.added.append(item)

    def commit(self):
        self.commits += 1

    def rollback(self):
        self.rollbacks += 1


def test_admin_refresh_ranking_snapshot_uses_local_daily_bars_only(monkeypatch) -> None:
    calls = []

    def fake_batch(db, stocks, *, detail=False):
        calls.append(detail)
        return [
            {
                "ts_code": "600519.SH",
                "name": "贵州茅台",
                "trade_date": date(2026, 6, 4),
                "score": 88,
                "rank": 1,
            }
        ]

    monkeypatch.setattr(ranking_snapshot_service, "analyze_stocks_batch", fake_batch)
    db = FakeRefreshDb()

    result = ranking_snapshot_service.refresh_ranking_snapshot(db)

    assert result["snapshot_trade_date_before"] == date(2026, 5, 29)
    assert result["snapshot_trade_date_after"] == date(2026, 6, 4)
    assert result["success_count"] == 1
    assert result["failed_count"] == 0
    assert db.commits == 1
    assert db.rollbacks == 0
    assert db.added[0].trade_date == date(2026, 6, 4)
    assert calls == [False]


def test_admin_refresh_ranking_snapshot_handles_missing_table(monkeypatch) -> None:
    monkeypatch.setattr(ranking_snapshot_service, "_ranking_snapshot_table_exists", lambda db: False)

    result = ranking_snapshot_service.refresh_ranking_snapshot(object())

    assert result["snapshot_trade_date_after"] is None
    assert result["success_count"] == 0
    assert "快照表暂不可用" in result["message"]


def test_ranking_snapshot_processes_eligible_stocks_in_light_batches(monkeypatch) -> None:
    stocks = [SimpleNamespace(ts_code=f"{index:06d}.SZ", name=f"股票{index}") for index in range(650)]
    batch_sizes = []

    class Db(FakeRefreshDb):
        def scalars(self, statement):
            return ScalarRows(stocks)

    def fake_batch(db, batch, *, detail=False):
        batch_sizes.append((len(batch), detail))
        return [
            {
                "ts_code": stock.ts_code,
                "name": stock.name,
                "trade_date": date(2026, 6, 4),
                "score": index,
                "rating": "中性观察",
                "suggestion": "观察",
                "volume_price_label": "温和放量",
                "davis_label": "估值量价版观察",
                "risk_health_score": 80,
                "data_confidence_score": 100,
                "limit_up_days": 0,
            }
            for index, stock in enumerate(batch)
        ]

    monkeypatch.setattr(ranking_snapshot_service, "analyze_stocks_batch", fake_batch)

    result = ranking_snapshot_service.refresh_ranking_snapshot(Db(), limit=10)

    assert batch_sizes == [(300, False), (300, False), (50, False)]
    assert result["stocks_scored"] == 650
    assert result["success_count"] == 10
