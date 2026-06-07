from __future__ import annotations

from datetime import date

import pandas as pd

from app.services import market_data_sync
from app.repositories.daily_bars import normalize_daily_bar_frame
from app.services.tushare_client import DAILY_BASIC_FIELDS, TushareTokenMissingError


class FakeDb:
    def __init__(self) -> None:
        self.commits = 0
        self.rollbacks = 0

    def commit(self) -> None:
        self.commits += 1

    def rollback(self) -> None:
        self.rollbacks += 1


def test_single_stock_sync_reports_missing_tushare_token(monkeypatch) -> None:
    monkeypatch.setattr(market_data_sync, "get_latest_daily_bar_date", lambda db, code: None)

    def missing_client():
        raise TushareTokenMissingError("missing")

    monkeypatch.setattr(market_data_sync, "TushareClient", missing_client)

    result = market_data_sync.sync_single_stock_daily_bars_in_session(FakeDb(), "600519.SH")

    assert result["synced"] is False
    assert "Tushare token 不可用" in result["message"]


def test_single_stock_sync_reports_empty_data_source(monkeypatch) -> None:
    monkeypatch.setattr(market_data_sync, "get_latest_daily_bar_date", lambda db, code: None)

    class EmptyClient:
        def fetch_daily(self, ts_code: str, start_date: str, end_date: str) -> pd.DataFrame:
            return pd.DataFrame()

    monkeypatch.setattr(market_data_sync, "TushareClient", EmptyClient)

    result = market_data_sync.sync_single_stock_daily_bars_in_session(FakeDb(), "600519.SH")

    assert result["synced"] is False
    assert "数据源返回为空" in result["message"]


def test_single_stock_sync_counts_inserted_and_updated_rows(monkeypatch) -> None:
    latest_values = iter([None, date(2026, 5, 29)])
    monkeypatch.setattr(market_data_sync, "get_latest_daily_bar_date", lambda db, code: next(latest_values))

    class Client:
        def fetch_daily(self, ts_code: str, start_date: str, end_date: str) -> pd.DataFrame:
            return pd.DataFrame(
                {
                    "ts_code": [ts_code, ts_code],
                    "trade_date": ["20260528", "20260529"],
                    "open": [10, 11],
                    "high": [11, 12],
                    "low": [9, 10],
                    "close": [10.5, 11.5],
                    "pre_close": [10, 10.5],
                    "change": [0.5, 1.0],
                    "pct_chg": [5.0, 9.52],
                    "vol": [1000, 1200],
                    "amount": [10000, 15000],
                }
            )

        def fetch_daily_basic(self, ts_code: str, start_date: str, end_date: str) -> pd.DataFrame:
            return pd.DataFrame()

        def fetch_adj_factor(self, ts_code: str, start_date: str, end_date: str) -> pd.DataFrame:
            return pd.DataFrame()

    monkeypatch.setattr(market_data_sync, "TushareClient", Client)
    monkeypatch.setattr(
        market_data_sync,
        "get_existing_daily_bar_dates",
        lambda db, code, trade_dates: {date(2026, 5, 28)},
    )
    monkeypatch.setattr(market_data_sync, "upsert_daily_bars", lambda db, frame: len(frame))

    db = FakeDb()
    result = market_data_sync.sync_single_stock_daily_bars_in_session(
        db,
        "600519.SH",
        min_bars=2,
    )

    assert result["synced"] is True
    assert result["inserted_count"] == 1
    assert result["updated_count"] == 1
    assert result["latest_trade_date_after"] == "2026-05-29"
    assert result["message"] == "已完成该股票日线数据同步。"
    assert db.commits == 1
    assert db.rollbacks == 0
    assert result["source_latest_trade_date"] == "2026-05-29"


def test_single_stock_sync_reports_when_source_latest_is_already_local(monkeypatch) -> None:
    latest_values = iter([date(2026, 5, 29), date(2026, 5, 29)])
    monkeypatch.setattr(market_data_sync, "get_latest_daily_bar_date", lambda db, code: next(latest_values))

    class Client:
        def fetch_daily(self, ts_code: str, start_date: str, end_date: str) -> pd.DataFrame:
            start_dt = pd.to_datetime(start_date, format="%Y%m%d").date()
            end_dt = pd.to_datetime(end_date, format="%Y%m%d").date()
            assert (end_dt - start_dt).days >= 800
            return pd.DataFrame(
                {
                    "ts_code": [ts_code],
                    "trade_date": ["20260529"],
                    "open": [10],
                    "high": [11],
                    "low": [9],
                    "close": [10.5],
                    "pre_close": [10],
                    "change": [0.5],
                    "pct_chg": [5.0],
                    "vol": [1200],
                    "amount": [15000],
                }
            )

        def fetch_daily_basic(self, ts_code: str, start_date: str, end_date: str) -> pd.DataFrame:
            return pd.DataFrame()

        def fetch_adj_factor(self, ts_code: str, start_date: str, end_date: str) -> pd.DataFrame:
            return pd.DataFrame()

    monkeypatch.setattr(market_data_sync, "TushareClient", Client)
    monkeypatch.setattr(market_data_sync, "get_existing_daily_bar_dates", lambda db, code, trade_dates: {date(2026, 5, 29)})
    monkeypatch.setattr(market_data_sync, "upsert_daily_bars", lambda db, frame: len(frame))

    result = market_data_sync.sync_single_stock_daily_bars_in_session(FakeDb(), "600519.SH", min_bars=1)

    assert result["synced"] is True
    assert result["latest_trade_date_before"] == "2026-05-29"
    assert result["latest_trade_date_after"] == "2026-05-29"
    assert result["source_latest_trade_date"] == "2026-05-29"
    assert result["message"] == "数据源返回最新交易日为 2026-05-29，本地已是该日期。"


def test_daily_bar_normalize_maps_tushare_fields_and_dates() -> None:
    frame = pd.DataFrame(
        {
            "ts_code": ["000408.SZ"],
            "trade_date": ["20260529"],
            "open": [10],
            "high": [11],
            "low": [9],
            "close": [10.5],
            "pre_close": [10],
            "change": [0.5],
            "pct_chg": [5],
            "volume": [1200],
            "turnover_amount": [15000],
            "pe": [18.2],
            "pe_ttm": [19.1],
            "pb": [2.3],
            "ps": [3.4],
            "ps_ttm": [3.6],
            "total_mv": [500000],
            "circ_mv": [350000],
            "volume_ratio": [1.2],
        }
    )

    normalized = normalize_daily_bar_frame(frame)

    assert normalized.iloc[0]["ts_code"] == "000408.SZ"
    assert normalized.iloc[0]["trade_date"] == date(2026, 5, 29)
    assert normalized.iloc[0]["vol"] == 1200
    assert normalized.iloc[0]["amount"] == 15000
    assert normalized.iloc[0]["pct_chg"] == 5
    assert normalized.iloc[0]["pe_ttm"] == 19.1
    assert normalized.iloc[0]["total_mv"] == 500000
    assert normalized.iloc[0]["circulating_mkt_cap"] == 350000
    assert normalized.iloc[0]["volume_ratio"] == 1.2


def test_merge_market_data_keeps_available_daily_basic_fields_only() -> None:
    daily = pd.DataFrame({"ts_code": ["600519.SH"], "trade_date": ["20260605"], "close": [1500]})
    daily_basic = pd.DataFrame(
        {
            "ts_code": ["600519.SH"],
            "trade_date": ["20260605"],
            "turnover_rate": [0.8],
            "volume_ratio": [1.3],
            "pe": [21.0],
            "pe_ttm": [22.5],
            "pb": [8.2],
            "ps": [6.0],
            "ps_ttm": [6.2],
            "total_mv": [18000000],
            "circ_mv": [16000000],
        }
    )

    merged = market_data_sync.merge_market_data(daily, daily_basic, pd.DataFrame())

    assert merged.iloc[0]["volume_ratio"] == 1.3
    assert merged.iloc[0]["pe"] == 21.0
    assert merged.iloc[0]["pe_ttm"] == 22.5
    assert merged.iloc[0]["pb"] == 8.2
    assert merged.iloc[0]["ps"] == 6.0
    assert merged.iloc[0]["ps_ttm"] == 6.2
    assert merged.iloc[0]["total_mv"] == 18000000
    assert merged.iloc[0]["circulating_mkt_cap"] == 16000000
    assert "roe" not in merged.columns
    assert all(field in DAILY_BASIC_FIELDS.split(",") for field in ("pe", "pe_ttm", "pb", "ps", "ps_ttm", "total_mv", "volume_ratio"))


def test_single_stock_sync_preserves_ts_code_for_write_and_latest_query(monkeypatch) -> None:
    latest_values = iter([None, date(2026, 5, 29)])
    written = {}
    queried = []
    monkeypatch.setattr(
        market_data_sync,
        "get_latest_daily_bar_date",
        lambda db, code: queried.append(code) or next(latest_values),
    )

    class Client:
        def fetch_daily(self, ts_code: str, start_date: str, end_date: str) -> pd.DataFrame:
            return pd.DataFrame(
                {
                    "ts_code": [" 000408.SZ "],
                    "trade_date": ["20260529"],
                    "open": [10],
                    "high": [11],
                    "low": [9],
                    "close": [10.5],
                    "pre_close": [10],
                    "change": [0.5],
                    "pct_chg": [5.0],
                    "vol": [1200],
                    "amount": [15000],
                }
            )

        def fetch_daily_basic(self, ts_code: str, start_date: str, end_date: str) -> pd.DataFrame:
            return pd.DataFrame()

        def fetch_adj_factor(self, ts_code: str, start_date: str, end_date: str) -> pd.DataFrame:
            return pd.DataFrame()

    monkeypatch.setattr(market_data_sync, "TushareClient", Client)
    monkeypatch.setattr(market_data_sync, "get_existing_daily_bar_dates", lambda db, code, trade_dates: set())

    def fake_upsert(db, frame):
        written["ts_codes"] = frame["ts_code"].tolist()
        written["trade_dates"] = frame["trade_date"].tolist()
        return len(frame)

    monkeypatch.setattr(market_data_sync, "upsert_daily_bars", fake_upsert)

    result = market_data_sync.sync_single_stock_daily_bars_in_session(FakeDb(), "000408.SZ", min_bars=1)

    assert result["latest_trade_date_after"] == "2026-05-29"
    assert written["ts_codes"] == ["000408.SZ"]
    assert written["trade_dates"] == [date(2026, 5, 29)]
    assert queried == ["000408.SZ", "000408.SZ"]


def test_single_stock_sync_rolls_back_on_write_failure(monkeypatch) -> None:
    monkeypatch.setattr(market_data_sync, "get_latest_daily_bar_date", lambda db, code: None)

    class Client:
        def fetch_daily(self, ts_code: str, start_date: str, end_date: str) -> pd.DataFrame:
            return pd.DataFrame(
                {
                    "ts_code": [ts_code],
                    "trade_date": ["20260529"],
                    "open": [10],
                    "high": [11],
                    "low": [9],
                    "close": [10.5],
                    "pre_close": [10],
                    "change": [0.5],
                    "pct_chg": [5.0],
                    "vol": [1200],
                    "amount": [15000],
                }
            )

        def fetch_daily_basic(self, ts_code: str, start_date: str, end_date: str) -> pd.DataFrame:
            return pd.DataFrame()

        def fetch_adj_factor(self, ts_code: str, start_date: str, end_date: str) -> pd.DataFrame:
            return pd.DataFrame()

    monkeypatch.setattr(market_data_sync, "TushareClient", Client)
    monkeypatch.setattr(market_data_sync, "get_existing_daily_bar_dates", lambda db, code, trade_dates: set())

    def fail_upsert(db, frame):
        raise RuntimeError("insert exploded")

    monkeypatch.setattr(market_data_sync, "upsert_daily_bars", fail_upsert)

    db = FakeDb()
    result = market_data_sync.sync_single_stock_daily_bars_in_session(db, "600519.SH")

    assert result["synced"] is False
    assert result["message"] == "写入 daily_bars 失败：数据源暂不可用，请稍后重试。"
    assert db.rollbacks == 1
    assert db.commits == 0


def test_single_stock_sync_reports_latest_query_missing_after_write(monkeypatch) -> None:
    monkeypatch.setattr(market_data_sync, "get_latest_daily_bar_date", lambda db, code: None)

    class Client:
        def fetch_daily(self, ts_code: str, start_date: str, end_date: str) -> pd.DataFrame:
            return pd.DataFrame(
                {
                    "ts_code": [ts_code],
                    "trade_date": ["20260529"],
                    "open": [10],
                    "high": [11],
                    "low": [9],
                    "close": [10.5],
                    "pre_close": [10],
                    "change": [0.5],
                    "pct_chg": [5.0],
                    "vol": [1200],
                    "amount": [15000],
                }
            )

        def fetch_daily_basic(self, ts_code: str, start_date: str, end_date: str) -> pd.DataFrame:
            return pd.DataFrame()

        def fetch_adj_factor(self, ts_code: str, start_date: str, end_date: str) -> pd.DataFrame:
            return pd.DataFrame()

    monkeypatch.setattr(market_data_sync, "TushareClient", Client)
    monkeypatch.setattr(market_data_sync, "get_existing_daily_bar_dates", lambda db, code, trade_dates: set())
    monkeypatch.setattr(market_data_sync, "upsert_daily_bars", lambda db, frame: len(frame))

    result = market_data_sync.sync_single_stock_daily_bars_in_session(FakeDb(), "600519.SH", min_bars=1)

    assert result["synced"] is False
    assert result["message"] == "写入后未查询到最新交易日，请检查 ts_code 或 trade_date 映射。"
