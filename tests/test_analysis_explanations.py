from __future__ import annotations

from pathlib import Path
from types import SimpleNamespace

import pandas as pd

from app.models.stock import Stock
from app.services import batch_analysis_service
from app.services.analysis_factors import (
    build_analysis_result,
    build_davis_observation,
    build_factor_frame,
    build_volume_price_observation,
    rsi_explanation,
    trend_explanation,
)
from app.services.analysis_service import build_stock_analysis


ROOT = Path(__file__).resolve().parents[1]


def make_frame(*, periods: int = 260, direction: str = "up", final_volume_multiplier: float = 1.0) -> pd.DataFrame:
    dates = pd.date_range(end="2026-06-05", periods=periods, freq="B").date
    if direction == "up":
        closes = [10 + index * 0.04 for index in range(periods)]
    elif direction == "down":
        closes = [20 - index * 0.04 for index in range(periods)]
    else:
        closes = [10.0 for _ in range(periods)]
    volumes = [100000.0] * periods
    volumes[-1] *= final_volume_multiplier
    return pd.DataFrame(
        {
            "trade_date": dates,
            "ts_code": ["600000.SH"] * periods,
            "open": [value * 0.995 for value in closes],
            "high": [value * 1.01 for value in closes],
            "low": [value * 0.99 for value in closes],
            "close": closes,
            "pre_close": [closes[0], *closes[:-1]],
            "pct_chg": [0.2] * periods,
            "vol": volumes,
            "amount": [500000.0] * periods,
            "turnover_rate": [2.5] * periods,
            "circulating_mkt_cap": [1000000.0] * periods,
            "adj_factor": [1.0] * periods,
        }
    )


def stock(name: str = "浦发银行") -> Stock:
    return Stock(ts_code="600000.SH", symbol="600000", name=name, industry="银行", list_status="L")


def test_single_and_batch_analysis_share_core_result(monkeypatch) -> None:
    frame = make_frame(final_volume_multiplier=2)
    expected = build_stock_analysis(stock(), frame)
    monkeypatch.setattr(batch_analysis_service, "get_daily_bars_for_codes", lambda db, codes, limit=260: frame)

    row = batch_analysis_service.analyze_stocks_batch(object(), [stock()])[0]

    assert row["score"] == expected["score"]
    assert row["volume_price_label"] == expected["volume_price_label"]
    assert "technical_evidence" not in row
    assert "explanation" not in row

    detailed = batch_analysis_service.analyze_stocks_batch(object(), [stock()], detail=True)[0]
    assert detailed["technical_evidence"]["trend"] == expected["technical_evidence"]["trend"]


def test_batch_service_does_not_import_analysis_service_private_functions() -> None:
    source = (ROOT / "app" / "services" / "batch_analysis_service.py").read_text(encoding="utf-8")

    assert "analysis_service" not in source
    assert "_trend_score" not in source
    assert "build_analysis_result" in source


def test_rising_price_and_expanding_volume_is_confirmed() -> None:
    data = build_factor_frame(make_frame(final_volume_multiplier=2), "600000.SH", "浦发银行")
    result = build_volume_price_observation(data.iloc[-1], len(data))

    assert result["label"] in {"量价配合", "温和放量"}
    assert result["score"] >= 60


def test_high_volume_without_progress_is_divergence() -> None:
    data = build_factor_frame(make_frame(direction="flat", final_volume_multiplier=2), "600000.SH", "浦发银行")
    result = build_volume_price_observation(data.iloc[-1], len(data))

    assert bool(data.iloc[-1]["high_volume_no_progress"]) is True
    assert result["label"] in {"放量分歧", "放量滞涨"}


def test_trend_and_rsi_rule_explanations() -> None:
    up = build_factor_frame(make_frame(direction="up"), "600000.SH", "浦发银行").iloc[-1]
    down = build_factor_frame(make_frame(direction="down"), "600000.SH", "浦发银行").iloc[-1]

    assert trend_explanation(up) == "价格位于主要均线上方，趋势结构相对较好。"
    assert trend_explanation(down) == "价格位于主要均线下方，趋势结构偏弱。"
    assert rsi_explanation(75) == "RSI 处于偏高区间，短期过热风险上升。"


def test_st_stock_has_risk_explanation_and_forced_downgrade() -> None:
    result = build_analysis_result(stock("ST测试"), make_frame())

    assert result["risk_veto"] is True
    assert result["comprehensive_observation_level"] == "风险优先"
    assert "ST 风险标签" in result["explanation"]["risk_explanation"]["risk_tags"]


def test_davis_observation_uses_four_basic_labels() -> None:
    double_click = build_davis_observation(
        SimpleNamespace(revenue_yoy=20, netprofit_yoy=25, eps=1.2, roe=15, pe_ttm=15, pb=2),
        SimpleNamespace(close=12, ma20=10, ma60=9, pct_chg=1.5, volume_ratio_20d=1.2),
    )
    double_kill = build_davis_observation(
        SimpleNamespace(revenue_yoy=-15, netprofit_yoy=-20, eps_yoy=-12, pe_ttm=55, pb=8),
        SimpleNamespace(close=8, ma20=10, ma60=11, pct_chg=-2, volume_ratio_20d=1.5),
    )
    repair = build_davis_observation(
        SimpleNamespace(revenue_yoy=2, netprofit_yoy=1, roe=12, pe_ttm=18, pb=2),
        SimpleNamespace(close=10.1, ma20=10, ma60=10.5, pct_chg=0.3, volume_ratio_20d=1.2),
    )
    no_signal = build_davis_observation(
        SimpleNamespace(revenue_yoy=-2, netprofit_yoy=3, roe=10, pe_ttm=30, pb=3),
        SimpleNamespace(close=9.5, ma20=10, ma60=9, pct_chg=0, volume_ratio_20d=0.9),
    )

    assert double_click["label"] == "戴维斯双击倾向"
    assert double_kill["label"] == "戴维斯双杀风险"
    assert repair["label"] == "估值修复观察"
    assert no_signal["label"] == "暂无明显戴维斯信号"


def test_davis_observation_degrades_with_available_existing_fields() -> None:
    only_market = build_davis_observation(
        SimpleNamespace(),
        SimpleNamespace(close=12, ma20=10, ma60=9, pct_chg=1.5, volume_ratio_20d=1.2),
    )
    pe_missing = build_davis_observation(
        SimpleNamespace(revenue_yoy=12, roe=10, pb=2),
        SimpleNamespace(close=12, ma20=10, ma60=9, pct_chg=1.5, volume_ratio_20d=1.2),
    )
    calculated_growth = build_davis_observation(
        SimpleNamespace(revenue=120, revenue_last_year=100, netprofit=12, netprofit_last_year=10, pb=2),
        SimpleNamespace(close=12, ma20=10, pct_chg=1, volume_ratio_20d=1.1),
    )

    assert only_market["label"] == "暂无明显戴维斯信号"
    assert only_market["summary"] == "当前仅基于价格趋势与成交量生成观察。"
    assert pe_missing["label"] == "戴维斯双击倾向"
    assert pe_missing["fields"]["pe"] is None
    assert calculated_growth["fields"]["revenue_yoy"] == 20
    assert calculated_growth["fields"]["netprofit_yoy"] == 20


def test_davis_observation_reads_existing_financial_and_reference_dicts() -> None:
    source = SimpleNamespace(
        fundamentals={"or_yoy": 15, "netprofit_yoy": 18, "roe": 12},
        reference_data={"pb": 2.2, "total_mv": 500000},
    )
    market = SimpleNamespace(close=12, ma20=10, ma60=9, pct_chg=1.5, volume_ratio_20d=1.2)

    result = build_davis_observation(source, market)

    assert result["label"] == "戴维斯双击倾向"
    assert result["fields"]["revenue_yoy"] == 15
    assert result["fields"]["pb"] == 2.2
    assert result["available_categories"] == ["估值", "业绩", "趋势"]


def test_daily_basic_valuation_fields_reach_davis_observation() -> None:
    frame = make_frame(final_volume_multiplier=1.2)
    frame["pe_ttm"] = 18.0
    frame["pb"] = 2.0
    frame["ps_ttm"] = 3.0
    frame["total_mv"] = 500000.0

    result = build_analysis_result(stock(), frame)

    assert result["davis_version"] == "估值量价版观察"
    assert result["davis_label"] in {"估值修复观察", "暂无明显戴维斯信号"}
    assert result["fundamental_data_completeness"] == 50
    assert "估值" in result["explanation"]["davis_explanation"]["summary"]
    assert result["explanation"]["data_explanation"]["fundamental_summary"] == "估值数据已接入，财务成长数据未同步或暂无记录。"
    assert result["fundamental_debug"]["pe_ttm"] == 18.0
    assert result["fundamental_debug"]["ps_ttm"] == 3.0
    assert result["fundamental_debug"]["total_mv"] == 500000.0
    assert set(result["fundamental_debug"]["available_fundamental_fields"]) == {
        "pe_ttm",
        "pb",
        "ps_ttm",
        "total_mv",
    }
    assert "revenue_yoy" in result["fundamental_debug"]["missing_fundamental_fields"]


def test_fundamental_completeness_combines_valuation_and_financial_growth_fields() -> None:
    frame = make_frame()
    frame["pe_ttm"] = 18.0
    frame["pb"] = 2.0
    financial_stock = stock()
    financial_stock.fundamentals = {"revenue_yoy": 12.0, "roe": 10.0}

    result = build_analysis_result(financial_stock, frame)

    assert 80 <= result["fundamental_data_completeness"] <= 100
    assert result["davis_version"] == "基础戴维斯观察"
    assert result["explanation"]["data_explanation"]["fundamental_summary"] == "估值与财务成长数据已接入，可支持基础戴维斯观察。"
    assert {"pe_ttm", "pb", "revenue_yoy", "roe"}.issubset(
        result["fundamental_debug"]["available_fundamental_fields"]
    )


def test_every_analysis_result_has_structured_explanation() -> None:
    result = build_analysis_result(stock(), make_frame())
    explanation = result["explanation"]

    assert explanation["headline"]
    assert explanation["score_reasoning"]["positive_reasons"]
    assert explanation["score_reasoning"]["negative_reasons"]
    assert explanation["volume_price_explanation"]
    assert explanation["davis_explanation"]
    assert explanation["risk_explanation"]
    assert explanation["data_explanation"]
    assert explanation["watch_points"]
    assert result["explanation_items"]
    assert result["davis_label"] == "暂无明显戴维斯信号"
    assert result["davis_version"] == "量价趋势观察"
    assert explanation["davis_explanation"]["summary"] == "当前仅基于价格趋势与成交量生成观察。"
    assert result["technical_data_completeness"] == result["data_confidence_score"]
    assert result["fundamental_data_completeness"] == 0


def test_light_analysis_result_only_returns_ranking_fields() -> None:
    result = build_analysis_result(stock(), make_frame(), detail=False)

    assert set(result) == {
        "ts_code",
        "name",
        "trade_date",
        "score",
        "rating",
        "suggestion",
        "observation_conclusion",
        "observation_tags",
        "volume_price_label",
        "davis_label",
        "davis_version",
        "risk_health_score",
        "data_confidence_score",
        "limit_up_days",
    }
    assert "explanation" not in result
    assert "technical_evidence" not in result
    assert len(result["observation_conclusion"]) <= 24


def test_davis_observation_uses_full_base_version_with_three_data_categories() -> None:
    frame = make_frame(final_volume_multiplier=1.3)
    frame["pe_ttm"] = 18.0
    frame["pb"] = 2.0
    financial = {
        "end_date": "2026-03-31",
        "revenue_yoy": 15.0,
        "netprofit_yoy": 18.0,
        "eps": 1.2,
        "roe_waa": 12.0,
        "grossprofit_margin": 30.0,
        "netprofit_margin": 12.0,
        "debt_to_assets": 40.0,
    }

    result = build_analysis_result(stock(), frame, financial_metrics=financial)

    assert result["davis_version"] == "基础戴维斯观察"
    assert result["latest_financial_end_date"] == "2026-03-31"
    assert result["davis_data_status"]["valuation"] == "已接入"
    assert result["davis_data_status"]["financial_growth"] == "已接入"
    assert result["davis_data_status"]["market_trend"] == "已接入"
    assert "财务待确认" not in result["observation_tags"]


def test_volume_price_observation_can_generate_all_supported_states() -> None:
    base = {
        "analysis_close": 12.0,
        "ma20": 10.0,
        "ma60": 9.0,
        "price_change_5d": 2.0,
        "price_change_20d": 8.0,
        "volume_ratio_20d": 1.6,
        "volume_ratio_5d": 1.4,
        "high_volume_no_progress": False,
        "breakout_20d_high": False,
        "upper_shadow_ratio": 0.1,
        "turnover_rate": 2.0,
        "amount": 500000.0,
    }

    def label(**changes):
        return build_volume_price_observation(pd.Series({**base, **changes}), 260)["label"]

    assert label() == "量价配合"
    assert label(volume_ratio_20d=1.3, price_change_20d=3.0) == "温和放量"
    assert label(volume_ratio_20d=0.7, price_change_20d=3.0) == "缩量反弹"
    assert label(volume_ratio_20d=1.6, price_change_20d=-2.0) == "放量分歧"
    assert label(high_volume_no_progress=True, price_change_20d=1.0) == "放量滞涨"
    assert label(analysis_close=8.0, ma20=10.0, ma60=11.0, volume_ratio_20d=0.9, price_change_20d=-3.0) == "量价偏弱"


def test_insufficient_sample_degrades_without_error() -> None:
    result = build_analysis_result(stock(), make_frame(periods=30))

    assert result["comprehensive_observation_level"] == "数据不足"
    assert result["explanation"]["volume_price_explanation"]["label"] == "数据不足"
    assert result["explanation"]["data_explanation"]["summary"] == "本地日线样本不足，暂不生成完整分析。"


def test_frontend_hides_technical_errors_and_forbidden_phrases() -> None:
    script = (ROOT / "app" / "web" / "static" / "app.js").read_text(encoding="utf-8")
    app_text = "\n".join(
        path.read_text(encoding="utf-8")
        for path in (ROOT / "app").rglob("*")
        if path.suffix in {".py", ".js", ".html", ".css"}
    )

    assert 'lower.includes("traceback")' in script
    assert 'lower.includes("sqlalchemy")' in script
    assert 'lower.includes("redis")' in script
    for phrase in ("Failed to fetch", "NetworkError", "Internal Server Error", "Not Found"):
        assert phrase not in script
    for phrase in ("买入", "卖出", "推荐", "牛股", "必涨", "稳赚", "收益预测", "荐股", "抄底", "加仓", "持有"):
        assert phrase not in app_text


def test_global_exception_handler_logs_real_error_without_exposing_it() -> None:
    source = (ROOT / "app" / "main.py").read_text(encoding="utf-8")

    assert 'logger.exception(' in source
    assert "request_path=request.url.path" in source
    assert "method=request.method" in source
    assert "exception_class=exc.__class__.__name__" in source
    assert "exception_message=str(exc)" in source
    assert '"数据暂时不可用，请稍后再试"' in source
