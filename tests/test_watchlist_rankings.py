from __future__ import annotations

from datetime import date, datetime, timedelta, timezone
from types import SimpleNamespace

from app.api.v1 import watchlist
from app.models.stock import Stock
from app.models.user import User


def test_pending_watchlist_row_keeps_new_stock_visible() -> None:
    stock = Stock(ts_code="000001.SZ", symbol="000001", name="平安银行", industry="银行")

    row = watchlist._pending_ranking_row(
        stock,
        {"latest_trade_date": date(2026, 6, 4), "sample_size": 12},
        note="观察",
    )

    assert row["ts_code"] == "000001.SZ"
    assert row["trade_date"] == date(2026, 6, 4)
    assert row["rating"] == "数据不足"
    assert row["needs_sync"] is True
    assert row["data_points"] == 12
    assert "本地日线数据不足" in row["suggestion"]


def test_watchlist_sync_runs_without_celery_queue_dependency() -> None:
    source = watchlist.__loader__.get_source(watchlist.__name__) or ""

    assert "sync_daily_bars_in_session" in source
    assert "sync_daily_bars_task.delay" not in source


def test_watchlist_sync_window_uses_pre_open_local_only_and_post_close() -> None:
    codes = ["000001.SZ", "600519.SH", "000001.SZ"]

    pre_open = watchlist._watchlist_sync_window_key(1, codes, datetime(2026, 6, 5, 8, 30))
    market_hours = watchlist._watchlist_sync_window_key(1, codes, datetime(2026, 6, 5, 14, 30))
    after_close = watchlist._watchlist_sync_window_key(1, codes, datetime(2026, 6, 5, 16, 30))
    evening = watchlist._watchlist_sync_window_key(1, codes, datetime(2026, 6, 5, 20, 30))
    weekend = watchlist._watchlist_sync_window_key(1, codes, datetime(2026, 6, 7, 14, 30))

    assert pre_open[2] == "pre_open"
    assert market_hours[2] == "local_only"
    assert after_close[2] == "post_close"
    assert evening[2] == "post_close"
    assert weekend[2] == "post_close"
    assert pre_open[3] == ("000001.SZ", "600519.SH")


def test_watchlist_sync_uses_local_snapshot_and_fills_missing_financials_during_market_hours(monkeypatch) -> None:
    class ScalarRows:
        def all(self) -> list[str]:
            return ["000001.SZ", "600519.SH"]

    class FakeDb:
        def __init__(self) -> None:
            self.commits = 0

        def scalars(self, statement) -> ScalarRows:
            return ScalarRows()

        def commit(self) -> None:
            self.commits += 1

        def rollback(self) -> None:
            pass

    monkeypatch.setattr(watchlist, "_watchlist_sync_window", lambda now=None: "local_only")
    monkeypatch.setattr(
        watchlist,
        "_missing_financial_metric_codes",
        lambda db, codes: ["600519.SH"],
    )
    monkeypatch.setattr(
        watchlist,
        "sync_financial_metrics_in_session",
        lambda db, codes: {"stocks": len(codes), "rows": 6, "results": []},
    )
    monkeypatch.setattr(
        watchlist,
        "sync_daily_bars_in_session",
        lambda db, codes: (_ for _ in ()).throw(AssertionError("交易时段不应请求数据源")),
    )

    result = watchlist.sync_watchlist_daily_bars(FakeDb(), User(id=1, username="member"))

    assert result["status"] == "local_snapshot"
    assert result["cached"] is True
    assert result["rows"] == 6
    assert result["daily_rows"] == 0
    assert result["financial_rows"] == 6
    assert result["sync_window"] == "local_only"
    assert "交易时段继续使用本地行情数据" in result["message"]


def test_watchlist_update_writes_daily_and_financial_data(monkeypatch) -> None:
    class ScalarRows:
        def all(self) -> list[str]:
            return ["000001.SZ", "600519.SH"]

    class FakeDb:
        def __init__(self) -> None:
            self.commits = 0
            self.rollbacks = 0

        def scalars(self, statement) -> ScalarRows:
            return ScalarRows()

        def commit(self) -> None:
            self.commits += 1

        def rollback(self) -> None:
            self.rollbacks += 1

    monkeypatch.setattr(watchlist, "_watchlist_sync_window", lambda now=None: "post_close")
    monkeypatch.setattr(
        watchlist,
        "_missing_financial_metric_codes",
        lambda db, codes: list(codes),
    )
    monkeypatch.setattr(watchlist, "sync_daily_bars_in_session", lambda db, codes: 20)
    monkeypatch.setattr(
        watchlist,
        "sync_financial_metrics_in_session",
        lambda db, codes: {"stocks": len(codes), "rows": 6, "results": []},
    )
    watchlist._watchlist_sync_cache.clear()

    result = watchlist.sync_watchlist_daily_bars(FakeDb(), User(id=9, username="member"))

    assert result["daily_rows"] == 20
    assert result["financial_rows"] == 6
    assert result["rows"] == 26


def test_watchlist_rankings_reuse_same_user_list_and_trade_date(monkeypatch) -> None:
    stock = Stock(ts_code="000001.SZ", symbol="000001", name="平安银行", industry="银行")
    items = [SimpleNamespace(stock=stock, note="观察")]
    calls = []

    class Rows:
        def all(self):
            return items

    class Db:
        def scalars(self, statement):
            return Rows()

    monkeypatch.setattr(
        watchlist,
        "_watchlist_daily_status",
        lambda db, codes: {"000001.SZ": {"latest_trade_date": date(2026, 6, 5), "sample_size": 260}},
    )
    monkeypatch.setattr(
        watchlist,
        "analyze_stocks_batch",
        lambda db, stocks, notes=None: calls.append(tuple(stock.ts_code for stock in stocks))
        or [
            {
                "ts_code": "000001.SZ",
                "name": "平安银行",
                "trade_date": date(2026, 6, 5),
                "score": 70,
                "rating": "中性观察",
                "suggestion": "观察",
                "volume_price_label": "温和放量",
                "davis_label": "估值量价版观察",
                "risk_health_score": 80,
                "data_confidence_score": 100,
                "limit_up_days": 0,
            }
        ],
    )
    watchlist._watchlist_ranking_cache.clear()
    user = User(
        id=1,
        username="member",
        subscription_expires_at=datetime.now(timezone.utc) + timedelta(days=1),
    )

    first = watchlist.rank_watchlist(Db(), user, limit=20)
    second = watchlist.rank_watchlist(Db(), user, limit=20)

    assert calls == [("000001.SZ",)]
    assert first["meta"]["is_cached"] is False
    assert second["meta"]["is_cached"] is True
