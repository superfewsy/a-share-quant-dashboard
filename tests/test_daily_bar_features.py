from __future__ import annotations

import pandas as pd
from app.models.stock import Stock
from app.repositories.daily_bars import apply_forward_adjustment
from app.services import analysis_service
from app.services.analysis_service import add_limit_features, analyze_stock, build_stock_analysis


def test_forward_adjustment_keeps_raw_prices() -> None:
    frame = pd.DataFrame(
        {
            "open": [10.0, 12.0],
            "high": [11.0, 13.0],
            "low": [9.0, 11.0],
            "close": [10.5, 12.5],
            "adj_factor": [2.0, 4.0],
        }
    )

    adjusted = apply_forward_adjustment(frame)

    assert adjusted.loc[0, "close"] == 10.5
    assert adjusted.loc[0, "adj_close"] == 5.25
    assert adjusted.loc[1, "close"] == 12.5
    assert adjusted.loc[1, "adj_close"] == 12.5


def test_limit_features_detect_close_limit_up_and_streak() -> None:
    frame = pd.DataFrame(
        {
            "trade_date": pd.to_datetime(["2026-05-27", "2026-05-28", "2026-05-29"]).date,
            "open": [10.0, 11.0, 12.1],
            "high": [11.0, 12.1, 13.31],
            "low": [9.8, 11.0, 12.0],
            "close": [11.0, 12.1, 13.31],
            "pre_close": [10.0, 11.0, 12.1],
        }
    )

    featured = add_limit_features(frame, "600000.SH", "浦发银行")

    assert featured["close_limit_up"].tolist() == [True, True, True]
    assert featured["limit_up_days"].tolist() == [1, 2, 3]


def test_limit_features_detect_one_word_limit_up() -> None:
    frame = pd.DataFrame(
        {
            "trade_date": pd.to_datetime(["2026-05-29"]).date,
            "open": [11.0],
            "high": [11.0],
            "low": [11.0],
            "close": [11.0],
            "pre_close": [10.0],
        }
    )

    featured = add_limit_features(frame, "600000.SH", "浦发银行")

    assert bool(featured.loc[0, "one_word_limit_up"]) is True


def test_risk_veto_prevents_positive_observation_level() -> None:
    dates = pd.date_range(end="2026-06-01", periods=100, freq="B").date
    closes = [10 + index * 0.05 for index in range(100)]
    frame = pd.DataFrame(
        {
            "trade_date": dates,
            "ts_code": ["600000.SH"] * 100,
            "open": [value * 0.99 for value in closes],
            "high": [value * 1.03 for value in closes],
            "low": [value * 0.98 for value in closes],
            "close": closes,
            "pre_close": [closes[0], *closes[:-1]],
            "change": [0.0] * 100,
            "pct_chg": [0.5] * 100,
            "vol": [100000.0] * 100,
            "amount": [500000.0] * 100,
            "turnover_rate": [3.0] * 100,
            "circulating_mkt_cap": [1000000.0] * 100,
            "adj_factor": [1.0] * 100,
        }
    )
    stock = Stock(ts_code="600000.SH", symbol="600000", name="ST测试", industry="银行")

    result = build_stock_analysis(stock, frame)

    assert result["risk_veto"] is True
    assert result["comprehensive_observation_level"] == "风险优先"
    assert result["technical_evidence"]["momentum"]["rsi_state"] in {"偏弱", "中性", "偏强", "过热", "数据不足"}
    assert "trend" in result["technical_evidence"]
    assert "本平台仅提供数据展示、指标计算和研究辅助服务" in result["compliance_notice"]


def test_technical_evidence_has_core_indicators_with_260_bars() -> None:
    dates = pd.date_range(end="2026-05-29", periods=260, freq="B").date
    closes = [10 + (index % 18) * 0.08 + index * 0.01 for index in range(260)]
    frame = pd.DataFrame(
        {
            "trade_date": dates,
            "ts_code": ["600000.SH"] * 260,
            "open": [value * 0.99 for value in closes],
            "high": [value * 1.02 for value in closes],
            "low": [value * 0.98 for value in closes],
            "close": closes,
            "pre_close": [closes[0], *closes[:-1]],
            "change": [0.0] * 260,
            "pct_chg": [0.5] * 260,
            "vol": [100000.0 + index * 200 for index in range(260)],
            "amount": [500000.0 + index * 800 for index in range(260)],
            "turnover_rate": [2.0 + (index % 5) * 0.2 for index in range(260)],
            "circulating_mkt_cap": [1000000.0] * 260,
            "adj_factor": [1.0] * 260,
        }
    )
    stock = Stock(ts_code="600000.SH", symbol="600000", name="浦发银行", industry="银行")

    result = build_stock_analysis(stock, frame)
    evidence = result["technical_evidence"]

    assert result["data_points"] == 260
    assert evidence["trend"]["ma20"] is not None
    assert evidence["trend"]["ma60"] is not None
    assert evidence["momentum"]["rsi6"] is not None
    assert evidence["momentum"]["rsi14"] is not None
    assert evidence["activity"]["volume_ma20"] is not None
    assert evidence["trend"]["prior_20d_high"] is not None


def test_break_20d_high_uses_prior_twenty_day_high_not_ma20() -> None:
    dates = pd.date_range(end="2026-06-04", periods=80, freq="B").date
    closes = [100.0] * 79 + [135.0]
    highs = [101.0] * 80
    highs[-10] = 188.0
    frame = pd.DataFrame(
        {
            "trade_date": dates,
            "ts_code": ["600000.SH"] * 80,
            "open": closes,
            "high": highs,
            "low": [value * 0.98 for value in closes],
            "close": closes,
            "pre_close": [closes[0], *closes[:-1]],
            "change": [0.0] * 80,
            "pct_chg": [0.5] * 80,
            "vol": [100000.0] * 80,
            "amount": [500000.0] * 80,
            "turnover_rate": [2.0] * 80,
            "circulating_mkt_cap": [1000000.0] * 80,
            "adj_factor": [1.0] * 80,
        }
    )
    stock = Stock(ts_code="600000.SH", symbol="600000", name="浦发银行", industry="银行")

    result = build_stock_analysis(stock, frame)
    trend = result["technical_evidence"]["trend"]

    assert trend["ma20"] < 135
    assert trend["prior_20d_high"] == 188.0
    assert trend["break_20d_high"] is False


def test_analysis_uses_individual_latest_trade_date_from_daily_bars_max(monkeypatch) -> None:
    dates = pd.date_range(end="2026-06-04", periods=260, freq="B").date
    closes = [10 + index * 0.01 for index in range(260)]
    frame = pd.DataFrame(
        {
            "trade_date": dates,
            "ts_code": ["600000.SH"] * 260,
            "open": closes,
            "high": [value * 1.01 for value in closes],
            "low": [value * 0.99 for value in closes],
            "close": closes,
            "pre_close": [closes[0], *closes[:-1]],
            "change": [0.0] * 260,
            "pct_chg": [0.2] * 260,
            "vol": [100000.0] * 260,
            "amount": [500000.0] * 260,
            "turnover_rate": [2.0] * 260,
            "circulating_mkt_cap": [1000000.0] * 260,
            "adj_factor": [1.0] * 260,
        }
    )
    stock = Stock(ts_code="600000.SH", symbol="600000", name="浦发银行", industry="银行")
    monkeypatch.setattr(analysis_service, "get_daily_bars", lambda db, code, limit=260: frame)
    monkeypatch.setattr(analysis_service, "get_latest_daily_bar_date", lambda db, code: pd.Timestamp("2026-06-04").date())

    class Db:
        def scalar(self, statement):
            return pd.Timestamp("2026-06-04").date()

    result = analyze_stock(Db(), stock)

    assert result["stock"]["latest_trade_date"] == "2026-06-04"
    assert result["stock"]["sample_size"] == 260
    assert result["data_dates"]["individual_latest_trade_date"] == "2026-06-04"
    assert result["data_dates"]["ranking_snapshot_trade_date"] == "2026-06-04"
    assert result["trade_date"] == "2026-06-04"


def test_analysis_keeps_individual_date_when_ranking_snapshot_is_stale(monkeypatch) -> None:
    dates = pd.date_range(end="2026-06-04", periods=260, freq="B").date
    frame = pd.DataFrame(
        {
            "trade_date": dates,
            "ts_code": ["600000.SH"] * 260,
            "open": [10.0] * 260,
            "high": [11.0] * 260,
            "low": [9.0] * 260,
            "close": [10.5] * 260,
            "pre_close": [10.0] * 260,
            "change": [0.0] * 260,
            "pct_chg": [0.2] * 260,
            "vol": [100000.0] * 260,
            "amount": [500000.0] * 260,
            "turnover_rate": [2.0] * 260,
            "circulating_mkt_cap": [1000000.0] * 260,
            "adj_factor": [1.0] * 260,
        }
    )
    stock = Stock(ts_code="600000.SH", symbol="600000", name="浦发银行", industry="银行")
    monkeypatch.setattr(analysis_service, "get_daily_bars", lambda db, code, limit=260: frame)
    monkeypatch.setattr(analysis_service, "get_latest_daily_bar_date", lambda db, code: pd.Timestamp("2026-06-04").date())

    class Db:
        def scalar(self, statement):
            return pd.Timestamp("2026-05-29").date()

    result = analyze_stock(Db(), stock)

    assert result["data_dates"]["individual_latest_trade_date"] == "2026-06-04"
    assert result["data_dates"]["ranking_snapshot_trade_date"] == "2026-05-29"
    assert result["trade_date"] == "2026-06-04"
    assert any("排行快照日期与个股行情日期不一致" in item for item in result["data_warnings"])


def test_analysis_does_not_fail_when_ranking_snapshot_date_query_fails(monkeypatch) -> None:
    dates = pd.date_range(end="2026-06-04", periods=260, freq="B").date
    frame = pd.DataFrame(
        {
            "trade_date": dates,
            "ts_code": ["600000.SH"] * 260,
            "open": [10.0] * 260,
            "high": [11.0] * 260,
            "low": [9.0] * 260,
            "close": [10.5] * 260,
            "pre_close": [10.0] * 260,
            "change": [0.0] * 260,
            "pct_chg": [0.2] * 260,
            "vol": [100000.0] * 260,
            "amount": [500000.0] * 260,
            "turnover_rate": [2.0] * 260,
            "circulating_mkt_cap": [1000000.0] * 260,
            "adj_factor": [1.0] * 260,
        }
    )
    stock = Stock(ts_code="600000.SH", symbol="600000", name="浦发银行", industry="银行")
    monkeypatch.setattr(analysis_service, "get_daily_bars", lambda db, code, limit=260: frame)
    monkeypatch.setattr(analysis_service, "get_latest_daily_bar_date", lambda db, code: pd.Timestamp("2026-06-04").date())

    class Db:
        def scalar(self, statement):
            raise RuntimeError("ranking snapshot table unavailable")

    result = analyze_stock(Db(), stock)

    assert result["data_dates"]["individual_latest_trade_date"] == "2026-06-04"
    assert result["data_dates"]["ranking_snapshot_trade_date"] is None
    assert result["stock"]["latest_trade_date"] == "2026-06-04"


def test_insufficient_daily_bars_returns_clear_message() -> None:
    frame = pd.DataFrame(
        {
            "trade_date": pd.date_range(end="2026-05-29", periods=59, freq="B").date,
            "close": [10.0] * 59,
        }
    )
    stock = Stock(ts_code="600000.SH", symbol="600000", name="浦发银行")

    result = build_stock_analysis(stock, frame)

    assert result["comprehensive_observation_level"] == "数据不足"
    assert result["explanation"]["data_explanation"]["summary"] == "本地日线样本不足，暂不生成完整分析。"
    assert "同步该股票日线数据" in result["suggestion"]
