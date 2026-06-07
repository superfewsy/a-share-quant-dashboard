from __future__ import annotations

from datetime import date
from typing import Any

import pandas as pd


MIN_REQUIRED_BARS = 60
ST_MAIN_BOARD_RULE_CHANGE = date(2026, 7, 6)
COMPLIANCE_NOTICE = "本平台仅提供数据展示、指标计算和研究辅助服务，不构成任何证券投资建议。"
FUNDAMENTAL_DEBUG_FIELDS = (
    "pe",
    "pe_ttm",
    "pb",
    "ps",
    "ps_ttm",
    "total_mv",
    "revenue_yoy",
    "netprofit_yoy",
    "roe",
    "eps",
    "eps_yoy",
    "grossprofit_margin",
    "netprofit_margin",
    "debt_to_assets",
)
VALUATION_COMPLETENESS_FIELDS = ("pe_ttm", "pb", "ps_ttm", "total_mv")
FINANCIAL_GROWTH_FIELDS = ("revenue_yoy", "netprofit_yoy", "roe", "eps")


def build_analysis_result(
    stock: Any,
    bars: pd.DataFrame,
    financial_metrics: dict | None = None,
    *,
    detail: bool = True,
) -> dict:
    data = build_factor_frame(bars, stock.ts_code, stock.name)
    if data.empty:
        return _empty_analysis_result(stock, financial_metrics=financial_metrics, detail=detail)

    latest = data.iloc[-1]
    data_points = len(data)
    sample_sufficient = data_points >= MIN_REQUIRED_BARS

    volume_price = build_volume_price_observation(latest, data_points)
    davis = build_davis_observation(stock, latest, financial_metrics=financial_metrics)
    fundamental_debug = build_fundamental_debug(davis)
    risk_health_score, risk_tags, risk_veto = build_risk_health(stock, latest, data_points)
    technical_data_completeness, technical_data_tags = build_technical_data_completeness(latest, data_points)
    fundamental_data_completeness, fundamental_data_tags = build_fundamental_data_completeness(davis)
    data_confidence_score = technical_data_completeness
    data_tags = unique(technical_data_tags + fundamental_data_tags)

    score = round(
        volume_price["score"] * 0.4
        + davis["score"] * 0.3
        + risk_health_score * 0.2
        + data_confidence_score * 0.1
    )
    score = int(max(0, min(score, 100))) if sample_sufficient else 0
    level = observation_level(score, risk_health_score, data_confidence_score, risk_veto, latest)
    observation_conclusion = build_observation_conclusion(
        level,
        volume_price,
        davis,
        risk_health_score,
        sample_sufficient,
    )
    observation_tags = build_observation_tags(
        latest,
        volume_price,
        davis,
        risk_health_score,
        sample_sufficient,
    )
    light_result = {
        "ts_code": stock.ts_code,
        "name": stock.name,
        "trade_date": latest.get("trade_date"),
        "score": score,
        "rating": level,
        "suggestion": observation_text(level),
        "observation_conclusion": observation_conclusion,
        "observation_tags": observation_tags,
        "volume_price_label": volume_price["label"],
        "davis_label": davis["label"],
        "davis_version": davis["version"],
        "risk_health_score": risk_health_score,
        "data_confidence_score": data_confidence_score,
        "limit_up_days": int(latest.get("limit_up_days", 0)),
    }
    if not detail:
        return light_result

    trend_component, _ = trend_score(latest)
    momentum_component, _ = momentum_score(latest)
    risk_component, _ = volatility_score(latest)
    liquidity_component, _ = liquidity_score_for_row(latest)
    emotion_component, _ = emotion_score_for_row(latest)
    legacy_score = int(
        round(trend_component + momentum_component + risk_component + liquidity_component + emotion_component)
    )
    explanation = build_explanation(
        stock,
        latest,
        data_points,
        level,
        volume_price,
        davis,
        risk_health_score,
        risk_tags,
        data_confidence_score,
        technical_data_completeness,
        fundamental_data_completeness,
        data_tags,
    )

    return {
        **light_result,
        "industry": getattr(stock, "industry", None),
        "close": round_or_none(latest.get("close")),
        "legacy_score": max(0, min(legacy_score, 100)),
        "trend_score": int(round(trend_component)),
        "momentum_score": int(round(momentum_component)),
        "risk_score": int(round(risk_component)),
        "liquidity_score": int(round(liquidity_component)),
        "emotion_score": int(round(emotion_component)),
        "ma20": round_or_none(latest.get("ma20")),
        "ma60": round_or_none(latest.get("ma60")),
        "momentum_20d": round_or_none(latest.get("momentum_20d"), 4),
        "volatility_20d": round_or_none(latest.get("volatility_20d"), 4),
        "pct_chg": round_or_none(latest.get("pct_chg"), 4),
        "turnover_rate": round_or_none(latest.get("turnover_rate"), 4),
        "turnover_ma5": round_or_none(latest.get("turnover_ma5"), 4),
        "amount_ratio_5": round_or_none(latest.get("amount_ratio_5"), 4),
        "circulating_mkt_cap": round_or_none(latest.get("circulating_mkt_cap"), 4),
        "limit_price_up": round_or_none(latest.get("limit_price_up")),
        "limit_price_down": round_or_none(latest.get("limit_price_down")),
        "touch_limit_up": bool(latest.get("touch_limit_up", False)),
        "close_limit_up": bool(latest.get("close_limit_up", False)),
        "open_limit_up": bool(latest.get("open_limit_up", False)),
        "one_word_limit_up": bool(latest.get("one_word_limit_up", False)),
        "is_limit_down": bool(latest.get("is_limit_down", False)),
        "broke_limit_up": bool(latest.get("broke_limit_up", False)),
        "limit_up_count_5": int(latest.get("limit_up_count_5", 0)),
        "limit_up_count_10": int(latest.get("limit_up_count_10", 0)),
        "data_points": data_points,
        "short_emotion_score": volume_price["score"],
        "volume_price_confirm_score": volume_price["score"],
        "davis_score": davis["score"],
        "technical_data_completeness": technical_data_completeness,
        "fundamental_data_completeness": fundamental_data_completeness,
        "fundamental_debug": fundamental_debug,
        "davis_data_status": build_davis_data_status(davis),
        "latest_financial_end_date": davis.get("latest_financial_end_date"),
        "comprehensive_observation_level": level,
        "emotion_tags": volume_price["tags"],
        "risk_tags": risk_tags,
        "data_tags": data_tags,
        "emotion_boost": 1.0,
        "risk_veto": risk_veto,
        "technical_evidence": build_technical_evidence(latest, volume_price, davis),
        "data_warnings": date_warnings(latest.get("trade_date")),
        "explanation": explanation,
        "explanation_items": explanation["explanation_items"],
        "compliance_notice": COMPLIANCE_NOTICE,
        "disclaimer": COMPLIANCE_NOTICE,
    }


def build_factor_frame(bars: pd.DataFrame, ts_code: str, stock_name: str) -> pd.DataFrame:
    data = bars.copy()
    if data.empty:
        return data

    numeric_columns = [
        "open",
        "high",
        "low",
        "close",
        "pre_close",
        "vol",
        "amount",
        "pct_chg",
        "turnover_rate",
        "circulating_mkt_cap",
        "pe",
        "pe_ttm",
        "pb",
        "ps",
        "ps_ttm",
        "total_mv",
        "volume_ratio",
        "adj_open",
        "adj_high",
        "adj_low",
        "adj_close",
    ]
    for column in numeric_columns:
        if column not in data.columns:
            data[column] = pd.NA
        data[column] = pd.to_numeric(data[column], errors="coerce")

    data["close"] = data["close"].replace(0, pd.NA)
    data = data.dropna(subset=["close"]).reset_index(drop=True)
    if data.empty:
        return data

    for column in ["open", "high", "low"]:
        data[column] = data[column].fillna(data["close"])
    data["pre_close"] = data["pre_close"].fillna(data["close"].shift(1)).fillna(data["close"])
    data["vol"] = data["vol"].fillna(0)
    data["amount"] = data["amount"].fillna(0)
    data["turnover_rate"] = data["turnover_rate"].fillna(0)
    data["analysis_close"] = data["adj_close"].where(data["adj_close"].notna(), data["close"])

    for period in (5, 10, 20, 60, 120, 250):
        data[f"ma{period}"] = data["analysis_close"].rolling(period).mean()
    data["pct_5d"] = data["analysis_close"].pct_change(5)
    data["momentum_20d"] = data["analysis_close"].pct_change(20)
    data["price_change_5d"] = data["pct_5d"] * 100
    data["price_change_20d"] = data["momentum_20d"] * 100
    data["volatility_20d"] = data["analysis_close"].pct_change().rolling(20).std()
    data["high_20"] = data["high"].rolling(20).max().shift(1)
    data["breakout_20d_high"] = data["close"] > data["high_20"]
    data["break_20d_high"] = data["breakout_20d_high"]
    data["rsi6"] = rsi(data["analysis_close"], 6)
    data["rsi14"] = rsi(data["analysis_close"], 14)
    data["vol_ma5"] = data["vol"].rolling(5).mean().shift(1)
    data["vol_ma20"] = data["vol"].rolling(20).mean().shift(1)
    data["volume_ratio_5d"] = data["vol"] / data["vol_ma5"].replace(0, pd.NA)
    data["volume_ratio_20d"] = data["vol"] / data["vol_ma20"].replace(0, pd.NA)
    data["vol_ratio_20"] = data["volume_ratio_20d"]
    data["amount_ma5"] = data["amount"].rolling(5).mean().shift(1)
    data["amount_ma20"] = data["amount"].rolling(20).mean().shift(1)
    data["amount_ratio_5"] = data["amount"] / data["amount_ma5"].replace(0, pd.NA)
    data["turnover_ma5"] = data["turnover_rate"].rolling(5).mean().shift(1)
    data["close_vs_ma20"] = data["analysis_close"] / data["ma20"] - 1
    data["close_vs_ma60"] = data["analysis_close"] / data["ma60"] - 1
    data["breakdown_ma20"] = data["analysis_close"] < data["ma20"]
    candle_range = (data["high"] - data["low"]).replace(0, pd.NA)
    upper_body = data[["open", "close"]].max(axis=1)
    data["upper_shadow_ratio"] = ((data["high"] - upper_body) / candle_range).clip(lower=0, upper=1).fillna(0)
    data["high_volume_no_progress"] = (
        (data["volume_ratio_20d"] >= 1.5) & (data["price_change_20d"] <= 2)
    )
    return add_limit_features(data, ts_code, stock_name)


def add_limit_features(data: pd.DataFrame, ts_code: str, stock_name: str) -> pd.DataFrame:
    frame = data.copy()
    if frame.empty:
        return frame
    ratios = frame["trade_date"].apply(lambda value: limit_ratio(ts_code, stock_name, value))
    frame["limit_price_up"] = (frame["pre_close"] * (1 + ratios)).round(2)
    frame["limit_price_down"] = (frame["pre_close"] * (1 - ratios)).round(2)
    tolerance = 0.001
    frame["touch_limit_up"] = frame["high"] >= frame["limit_price_up"] - tolerance
    frame["close_limit_up"] = frame["close"] >= frame["limit_price_up"] - tolerance
    frame["open_limit_up"] = frame["open"] >= frame["limit_price_up"] - tolerance
    frame["one_word_limit_up"] = (
        frame["open_limit_up"]
        & frame["close_limit_up"]
        & (frame["low"] >= frame["limit_price_up"] - tolerance)
    )
    frame["is_limit_down"] = frame["close"] <= frame["limit_price_down"] + tolerance
    frame["broke_limit_up"] = frame["touch_limit_up"] & (~frame["close_limit_up"])
    frame["limit_up_days"] = streak(frame["close_limit_up"])
    frame["limit_up_count_5"] = frame["close_limit_up"].rolling(5, min_periods=1).sum()
    frame["limit_up_count_10"] = frame["close_limit_up"].rolling(10, min_periods=1).sum()
    return frame


def limit_ratio(ts_code: str, stock_name: str, trade_date: Any) -> float:
    trade_dt = pd.to_datetime(trade_date).date()
    symbol, _, exchange = ts_code.partition(".")
    is_st = "ST" in stock_name.upper() or "退" in stock_name
    if exchange == "BJ" or symbol.startswith(("43", "83", "87", "92")):
        return 0.30
    if symbol.startswith(("30", "68")):
        return 0.20
    if is_st and trade_dt < ST_MAIN_BOARD_RULE_CHANGE:
        return 0.05
    return 0.10


def rsi(series: pd.Series, period: int) -> pd.Series:
    delta = series.diff()
    gain = delta.clip(lower=0).rolling(period).mean()
    loss = (-delta.clip(upper=0)).rolling(period).mean()
    rs = gain / loss.replace(0, pd.NA)
    values = 100 - (100 / (1 + rs))
    values = values.mask((loss == 0) & (gain > 0), 100)
    return values.mask((gain == 0) & (loss > 0), 0)


def trend_score(row: pd.Series) -> tuple[float, str]:
    close = number_or_none(row.get("analysis_close"))
    ma20 = number_or_none(row.get("ma20"))
    ma60 = number_or_none(row.get("ma60"))
    if close is None or ma20 is None or ma60 is None:
        return 6, "当前样本不足，暂不生成趋势解释。"
    score = 6 + (8 if close > ma20 else 0) + (8 if close > ma60 else 0) + (6 if ma20 > ma60 else 0)
    return min(score, 28), trend_explanation(row)


def momentum_score(row: pd.Series) -> tuple[float, str]:
    momentum = number_or_none(row.get("momentum_20d"))
    if momentum is None:
        return 6, "当前样本不足，暂不生成动量解释。"
    score = 8 + max(min(momentum, 0.2), -0.2) / 0.2 * 8
    return max(0, min(score, 20)), rsi_explanation(number_or_none(row.get("rsi14")))


def volatility_score(row: pd.Series) -> tuple[float, str]:
    value = number_or_none(row.get("volatility_20d"))
    if value is None:
        return 8, "波动数据不足。"
    if value <= 0.018:
        return 15, "近 20 日波动相对较低。"
    if value <= 0.03:
        return 11, "近 20 日波动处于中等区间。"
    return 5, "近 20 日波动偏高，风险观察优先。"


def liquidity_score_for_row(row: pd.Series) -> tuple[float, str]:
    amount = number_or_none(row.get("amount")) or 0
    turnover = number_or_none(row.get("turnover_rate")) or 0
    amount_yuan = amount * 1000
    score = 4
    score += 6 if amount_yuan >= 1_000_000_000 else 3 if amount_yuan >= 200_000_000 else 0
    score += 6 if turnover >= 5 else 3 if turnover >= 2 else 0
    text = "成交活跃度较高。" if score >= 13 else "成交活跃度尚可。" if score >= 8 else "成交活跃度偏低。"
    return min(score, 16), text


def emotion_score_for_row(row: pd.Series) -> tuple[float, str]:
    score = 4.0
    notes: list[str] = []
    if bool(row.get("is_limit_down", False)):
        score -= 4
        notes.append("收盘触及跌停")
    elif bool(row.get("close_limit_up", False)):
        score += 8
        notes.append("收盘触及涨停")
    elif bool(row.get("touch_limit_up", False)):
        score += 2
        notes.append("盘中触及涨停价附近")
    if bool(row.get("broke_limit_up", False)):
        score -= 5
        notes.append("触及涨停后回落")
    if bool(row.get("high_volume_no_progress", False)):
        score -= 4
        notes.append("放量但价格推进不足")
    turnover = number_or_none(row.get("turnover_rate"))
    if turnover is not None and 2 <= turnover <= 8:
        score += 4
        notes.append("换手处于活跃区间")
    return max(0, min(score, 21)), "；".join(notes) if notes else "短线行为暂无明显异动。"


def build_volume_price_observation(row: pd.Series, data_points: int) -> dict:
    close = number_or_none(row.get("analysis_close"))
    ma20 = number_or_none(row.get("ma20"))
    ma60 = number_or_none(row.get("ma60"))
    price_5d = number_or_none(row.get("price_change_5d"))
    price_20d = number_or_none(row.get("price_change_20d"))
    volume_ratio = number_or_none(row.get("volume_ratio_20d"))
    volume_ratio_5d = number_or_none(row.get("volume_ratio_5d"))
    high_volume_no_progress = bool(row.get("high_volume_no_progress", False))

    if data_points < 20 or None in (close, ma20, ma60, price_20d, volume_ratio):
        return {
            "label": "数据不足",
            "summary": "当前样本不足，暂不生成完整量价解释。",
            "score": 0,
            "evidence": ["需要同步该股票日线数据。"],
            "tags": ["量价数据不足"],
        }

    evidence: list[str] = [trend_explanation(row)]
    score = 50.0
    if close > ma20:
        score += 8
    if close > ma60:
        score += 8
    if price_20d > 0:
        score += min(price_20d, 20) * 0.7
    else:
        score += max(price_20d, -20) * 0.7
    if 1.2 <= volume_ratio < 1.5 and price_20d > 0:
        score += 8
    if volume_ratio >= 1.5 and price_20d > 5:
        score += 12
        evidence.append("成交量明显放大，价格同步上行，量价配合度较高。")
    if high_volume_no_progress:
        score -= 22
        evidence.append("成交量明显放大但价格推进不足，存在放量分歧特征。")
    if volume_ratio < 0.8 and price_20d > 0:
        score -= 8
        evidence.append("价格有所反弹，但成交量低于20日均量，反弹确认度不足。")
    elif volume_ratio < 0.8 and price_20d < 0:
        score -= 12
        evidence.append("价格偏弱且成交量收缩，短期关注度不足。")
    if bool(row.get("breakout_20d_high", False)) and volume_ratio < 1.2:
        score -= 6
        evidence.append("价格突破近20日高点，但成交量确认度不足。")
    if number_or_none(row.get("upper_shadow_ratio")) is not None and float(row["upper_shadow_ratio"]) >= 0.45:
        score -= 6
        evidence.append("最新交易日上影线比例较高，盘中分歧有所增加。")

    if high_volume_no_progress:
        label = "放量滞涨" if price_20d > 0 and close >= ma20 else "放量分歧"
    elif volume_ratio >= 1.5 and price_20d > 5:
        label = "量价配合"
    elif volume_ratio >= 1.2 and price_20d <= 0:
        label = "放量分歧"
    elif volume_ratio >= 1.2 and (price_5d or 0) > 0:
        label = "温和放量"
    elif volume_ratio < 0.8 and price_20d > 0:
        label = "缩量反弹"
    elif close < ma20 and close < ma60:
        label = "量价偏弱"
    else:
        label = "温和放量" if volume_ratio >= 1 else "量价偏弱"

    summary = volume_price_summary(label)

    return {
        "label": label,
        "summary": summary,
        "score": int(max(0, min(round(score), 100))),
        "evidence": unique(evidence)[:4],
        "tags": unique([label, activity_label(volume_ratio, number_or_none(row.get("turnover_rate")), number_or_none(row.get("amount")))]),
    }


def volume_price_summary(label: str) -> str:
    summaries = {
        "量价配合": "价格位于主要均线上方，成交量较近期均量放大，价格上涨得到一定量能确认。",
        "温和放量": "成交量有所放大，但尚未达到极端水平，价格趋势仍需继续确认。",
        "缩量反弹": "价格有所修复，但成交量低于近期均量，反弹确认度不足。",
        "放量分歧": "成交量明显放大，但价格趋势没有同步走强，说明资金分歧较大。",
        "放量滞涨": "成交量明显放大，但价格推进不足，需关注短期抛压或资金分歧。",
        "量价偏弱": "价格趋势或成交量确认不足，当前量价结构偏弱。",
        "数据不足": "当前样本不足，暂不生成完整量价解释。",
    }
    return summaries.get(label, "当前量价信号暂未形成明确方向。")


def build_davis_observation(
    source: Any,
    market_row: Any | None = None,
    *,
    financial_metrics: dict | None = None,
) -> dict:
    sources = (financial_metrics, source, market_row)
    fields = {
        "pe": source_first_value(sources, ("pe",)),
        "pe_ttm": source_first_value(sources, ("pe_ttm",)),
        "pb": source_first_value(sources, ("pb",)),
        "ps": source_first_value(sources, ("ps",)),
        "ps_ttm": source_first_value(sources, ("ps_ttm",)),
        "total_mv": source_first_value(sources, ("total_mv", "total_market_value", "market_value")),
        "revenue_yoy": source_first_value(sources, ("revenue_yoy", "or_yoy", "营收同比")),
        "netprofit_yoy": source_first_value(sources, ("netprofit_yoy", "net_profit_yoy", "净利润同比")),
        "eps": source_first_value(sources, ("eps", "basic_eps")),
        "eps_yoy": source_first_value(sources, ("eps_yoy", "basic_eps_yoy")),
        "roe": source_first_value(sources, ("roe_waa", "roe")),
        "grossprofit_margin": source_first_value(sources, ("grossprofit_margin", "gross_margin")),
        "netprofit_margin": source_first_value(sources, ("netprofit_margin", "net_margin")),
        "debt_to_assets": source_first_value(sources, ("debt_to_assets",)),
        "roe_change": source_first_value(sources, ("roe_change", "roe_yoy")),
        "grossprofit_margin_change": source_first_value(
            sources, ("grossprofit_margin_change", "gross_margin_change")
        ),
        "netprofit_margin_change": source_first_value(
            sources, ("netprofit_margin_change", "net_margin_change")
        ),
        "eps_change": source_first_value(sources, ("eps_change", "eps_yoy")),
        "close": source_first_value((market_row, source), ("analysis_close", "close")),
        "pct_chg": source_first_value((market_row, source), ("pct_chg",)),
        "vol": source_first_value((market_row, source), ("vol",)),
        "amount": source_first_value((market_row, source), ("amount",)),
        "ma20": source_first_value((market_row, source), ("ma20",)),
        "ma60": source_first_value((market_row, source), ("ma60",)),
        "turnover_rate": source_first_value((market_row, source), ("turnover_rate",)),
        "upper_shadow_ratio": source_first_value((market_row, source), ("upper_shadow_ratio",)),
        "circulating_mkt_cap": source_first_value((market_row, source), ("circulating_mkt_cap",)),
        "volume_ratio_20d": source_first_value(
            (market_row, source), ("volume_ratio_20d", "vol_ratio_20", "volume_ratio")
        ),
    }
    if fields["revenue_yoy"] is None:
        fields["revenue_yoy"] = calculated_yoy(
            sources,
            ("revenue", "total_revenue", "operating_revenue", "营业收入"),
            ("revenue_last_year", "prior_revenue", "last_year_revenue", "上年同期营业收入"),
        )
    if fields["netprofit_yoy"] is None:
        fields["netprofit_yoy"] = calculated_yoy(
            sources,
            ("netprofit", "net_profit", "n_income_attr_p", "n_income", "净利润"),
            ("netprofit_last_year", "prior_netprofit", "last_year_netprofit", "上年同期净利润"),
        )

    valuation_values = [
        fields[name]
        for name in ("pe", "pe_ttm", "pb", "ps", "ps_ttm", "total_mv")
        if fields[name] is not None
    ]
    performance_values = [
        fields[name]
        for name in ("revenue_yoy", "netprofit_yoy", "eps", "roe", "grossprofit_margin", "netprofit_margin")
        if fields[name] is not None
    ]
    trend_values = [
        fields[name]
        for name in ("close", "pct_chg", "vol", "amount", "ma20", "ma60", "turnover_rate", "volume_ratio_20d")
        if fields[name] is not None
    ]
    available_categories = [
        name
        for name, values in (("估值", valuation_values), ("业绩", performance_values), ("趋势", trend_values))
        if values
    ]

    pe = fields["pe_ttm"] if fields["pe_ttm"] is not None else fields["pe"]
    pb = fields["pb"]
    ps = fields["ps_ttm"] if fields["ps_ttm"] is not None else fields["ps"]
    valuation_high = any(
        value is not None and value > threshold
        for value, threshold in ((pe, 45), (pb, 6), (ps, 10))
    )
    valuation_not_high = any(
        value is not None and value > 0 and value <= threshold
        for value, threshold in ((pe, 35), (pb, 4), (ps, 6))
    )

    growth = [fields[name] for name in ("revenue_yoy", "netprofit_yoy") if fields[name] is not None]
    quality_changes = [
        fields[name]
        for name in ("roe_change", "grossprofit_margin_change", "netprofit_margin_change", "eps_change")
        if fields[name] is not None
    ]
    quality_levels = [
        fields[name]
        for name in ("eps", "roe", "grossprofit_margin", "netprofit_margin")
        if fields[name] is not None
    ]
    performance_improving = any(value >= 5 for value in growth)
    performance_weakening = any(value <= -10 for value in growth)
    debt_to_assets = fields["debt_to_assets"]
    quality_declining = (
        any(value <= -5 for value in quality_changes)
        or any(value < 0 for value in quality_levels)
        or (debt_to_assets is not None and debt_to_assets >= 75)
    )
    quality_not_worse = not quality_declining
    performance_not_bad = not performance_weakening and quality_not_worse

    close = fields["close"]
    ma20 = fields["ma20"]
    ma60 = fields["ma60"]
    pct_chg = fields["pct_chg"]
    volume_ratio = fields["volume_ratio_20d"]
    above_ma = close is not None and any(ma is not None and close >= ma for ma in (ma20, ma60))
    below_ma = close is not None and any(ma is not None and close < ma for ma in (ma20, ma60))
    volume_supportive = volume_ratio is not None and volume_ratio >= 1
    mild_volume = volume_ratio is not None and 1 <= volume_ratio <= 1.8
    volume_down = pct_chg is not None and pct_chg < 0 and volume_ratio is not None and volume_ratio >= 1.2
    weak_rebound = pct_chg is not None and pct_chg > 0 and volume_ratio is not None and volume_ratio < 0.8
    trend_positive = above_ma and volume_supportive
    trend_negative = below_ma and (volume_down or weak_rebound or (pct_chg is not None and pct_chg < 0))
    close_to_ma20 = close is not None and ma20 is not None and abs(close / ma20 - 1) <= 0.03
    stabilizing = (above_ma or close_to_ma20) and (pct_chg is None or pct_chg >= -1) and mild_volume

    categories = set(available_categories)
    if "趋势" not in categories:
        version = "数据不足"
        label, score = "数据不足", 0
        summary = "当前行情样本不足，暂不生成戴维斯观察。"
    elif categories == {"趋势"}:
        version = "量价趋势观察"
        label, score = "暂无明显戴维斯信号", 50
        summary = "当前仅基于价格趋势与成交量生成观察。"
    elif categories == {"估值", "趋势"}:
        version = "估值量价版观察"
        if valuation_not_high and (trend_positive or stabilizing):
            label = "估值修复观察"
            score = 60
            summary = "当前基于估值与量价趋势生成观察，估值未见明显偏高，价格趋势出现一定配合。"
        elif valuation_high and trend_negative:
            label = "暂无明显戴维斯信号"
            score = 38
            summary = "当前基于估值与量价趋势生成观察，估值偏高且价格趋势偏弱。"
        else:
            label = "暂无明显戴维斯信号"
            score = 50
            summary = "当前基于估值与量价趋势生成观察，两类信号暂未形成一致方向。"
    elif categories == {"业绩", "趋势"}:
        version = "量价趋势观察"
        label, score = "暂无明显戴维斯信号", 52
        summary = "财务成长与市场趋势已有数据，估值字段暂未形成完整观察。"
    elif performance_improving and not performance_weakening and quality_not_worse and not valuation_high and trend_positive:
        version = "基础戴维斯观察"
        label, score = "戴维斯双击倾向", 75
        summary = "财务成长改善，估值未见明显偏高，价格趋势与成交量形成一定配合。"
    elif performance_weakening and quality_declining and valuation_high and trend_negative:
        version = "基础戴维斯观察"
        label, score = "戴维斯双杀风险", 25
        summary = "财务成长与盈利质量走弱，估值偏高，价格和成交量趋势也偏弱。"
    elif valuation_not_high and not valuation_high and performance_not_bad and stabilizing:
        version = "基础戴维斯观察"
        label, score = "估值修复观察", 62
        summary = "估值未见明显偏高，财务成长没有明显恶化，价格与成交量出现初步企稳特征。"
    else:
        version = "基础戴维斯观察"
        label, score = "暂无明显戴维斯信号", 50
        summary = "估值、财务成长与市场趋势暂未形成一致方向。"

    evidence = davis_evidence(fields, available_categories)
    return {
        "version": version,
        "label": label,
        "summary": summary,
        "score": score,
        "evidence": evidence,
        "fields": fields,
        "available_categories": available_categories,
        "latest_financial_end_date": date_text(source_first_raw_value((financial_metrics,), ("end_date",))),
        "valuation_high": valuation_high,
        "valuation_not_high": valuation_not_high,
        "performance_improving": performance_improving,
        "performance_weakening": performance_weakening,
        "trend_positive": trend_positive,
        "trend_negative": trend_negative,
    }


def build_risk_health(stock: Any, row: pd.Series, data_points: int) -> tuple[int, list[str], bool]:
    score = 100
    tags: list[str] = []
    veto = False
    name = str(getattr(stock, "name", "") or "")
    upper_name = name.upper()
    if "ST" in upper_name:
        score -= 45
        veto = True
        tags.append("ST 风险标签")
    if "退" in name or getattr(stock, "delist_date", None):
        score -= 55
        veto = True
        tags.append("退市相关风险")
    if getattr(stock, "list_status", None) not in (None, "", "L"):
        score -= 40
        veto = True
        tags.append("停牌或交易状态异常")
    if data_points < MIN_REQUIRED_BARS:
        score -= 55
        veto = True
        tags.append("数据严重不足")
    elif data_points < 120:
        score -= 16
        tags.append("历史样本偏少")

    volatility = number_or_none(row.get("volatility_20d"))
    pct_5d = number_or_none(row.get("price_change_5d"))
    turnover = number_or_none(row.get("turnover_rate"))
    amount = number_or_none(row.get("amount"))
    if bool(row.get("is_limit_down", False)) or bool(row.get("one_word_limit_up", False)):
        score -= 24
        tags.append("涨跌停异常影响交易连续性")
    if volatility is not None and volatility >= 0.045:
        score -= 18
        tags.append("短期波动偏高")
    if pct_5d is not None and pct_5d >= 28 and volatility is not None and volatility >= 0.035:
        score -= 24
        veto = True
        tags.append("短期严重过热")
    elif pct_5d is not None and pct_5d >= 18:
        score -= 12
        tags.append("短期过热")
    if turnover is not None and turnover < 0.5:
        score -= 15
        tags.append("极低换手")
    if amount is not None and amount * 1000 < 20_000_000:
        score -= 18
        tags.append("极低流动性")
    if bool(row.get("high_volume_no_progress", False)):
        score -= 22
        veto = True
        tags.append("放量滞涨且价格推进不足")
    if not tags:
        tags.append("未见突出风险扣分项")
    return int(max(0, min(round(score), 100))), tags, veto


def build_technical_data_completeness(row: pd.Series, data_points: int) -> tuple[int, list[str]]:
    score = 100
    tags: list[str] = []
    if data_points < 60:
        score -= 60
        tags.append("日线数据不足")
    elif data_points < 250:
        score -= 18
        tags.append("长期指标可信度较低")
    else:
        tags.append("日线样本充足")
    trade_date = row.get("trade_date")
    if trade_date is None or pd.isna(trade_date):
        score -= 30
        tags.append("缺少最新数据日期")
    elif (date.today() - pd.to_datetime(trade_date).date()).days > 10:
        score -= 18
        tags.append("本地行情日期可能延迟")
    for column, label in (("amount", "成交额"), ("turnover_rate", "换手率")):
        value = number_or_none(row.get(column))
        if value is None or value == 0:
            score -= 8
            tags.append(f"缺少{label}数据")
    tags.extend(["基于本地快照", "非实时数据"])
    return int(max(0, min(round(score), 100))), unique(tags)


def build_fundamental_data_completeness(davis: dict) -> tuple[int, list[str]]:
    fields = davis.get("fields", {})
    valuation_count = sum(fields.get(name) is not None for name in VALUATION_COMPLETENESS_FIELDS)
    financial_count = sum(fields.get(name) is not None for name in FINANCIAL_GROWTH_FIELDS)
    has_valuation = valuation_count > 0
    has_financial_growth = financial_count > 0
    if has_valuation and has_financial_growth:
        score = 80 + round(10 * valuation_count / len(VALUATION_COMPLETENESS_FIELDS)) + round(
            10 * financial_count / len(FINANCIAL_GROWTH_FIELDS)
        )
    elif has_valuation:
        score = 50
    elif has_financial_growth:
        score = 45
    else:
        score = 0
    if has_valuation and has_financial_growth:
        tags = ["估值数据与财务成长数据已接入"]
    elif has_valuation:
        tags = ["估值数据已接入，财务成长数据未接入"]
    elif has_financial_growth:
        tags = ["财务成长数据已接入，估值数据未接入"]
    else:
        tags = ["估值与财务成长数据均未接入"]
    return score, tags


def build_fundamental_debug(davis: dict) -> dict:
    fields = davis.get("fields", {})
    available = [name for name in FUNDAMENTAL_DEBUG_FIELDS if fields.get(name) is not None]
    return {
        **{name: round_or_none(fields.get(name), 4) for name in FUNDAMENTAL_DEBUG_FIELDS},
        "latest_financial_end_date": davis.get("latest_financial_end_date"),
        "davis_version": davis.get("version"),
        "available_fundamental_fields": available,
        "missing_fundamental_fields": [name for name in FUNDAMENTAL_DEBUG_FIELDS if name not in available],
    }


def build_davis_data_status(davis: dict) -> dict:
    categories = set(davis.get("available_categories", []))
    latest_end_date = davis.get("latest_financial_end_date")
    return {
        "valuation": "已接入" if "估值" in categories else "未接入",
        "financial_growth": "已接入" if "业绩" in categories else ("未同步" if latest_end_date else "暂无记录"),
        "market_trend": "已接入" if "趋势" in categories else "不足",
        "latest_financial_end_date": latest_end_date,
        "observation_version": davis.get("version", "数据不足"),
    }


def build_explanation(
    stock: Any,
    row: pd.Series,
    data_points: int,
    level: str,
    volume_price: dict,
    davis: dict,
    risk_health_score: int,
    risk_tags: list[str],
    data_confidence_score: int,
    technical_data_completeness: int,
    fundamental_data_completeness: int,
    data_tags: list[str],
) -> dict:
    trend_text = trend_explanation(row)
    rsi_text = rsi_explanation(number_or_none(row.get("rsi14")))
    positives: list[str] = []
    negatives: list[str] = []
    close = number_or_none(row.get("analysis_close"))
    ma20 = number_or_none(row.get("ma20"))
    ma60 = number_or_none(row.get("ma60"))
    volume_ratio = number_or_none(row.get("volume_ratio_20d"))
    if close is not None and ma20 is not None and close > ma20:
        positives.append("价格位于 MA20 上方。")
    if close is not None and ma60 is not None and close > ma60:
        positives.append("价格位于 MA60 上方。")
    if volume_ratio is not None and volume_ratio >= 1.2 and not bool(row.get("high_volume_no_progress", False)):
        positives.append("成交量高于 20 日均量，量价活跃度有所提升。")
    if bool(row.get("breakout_20d_high", False)):
        positives.append("价格突破近 20 日高点。")
    if close is not None and ma20 is not None and close < ma20:
        negatives.append("价格位于 MA20 下方。")
    if number_or_none(row.get("rsi14")) is not None and float(row["rsi14"]) >= 75:
        negatives.append("RSI 处于偏高区间，短期过热风险上升。")
    if bool(row.get("high_volume_no_progress", False)):
        negatives.append("成交量明显放大但价格推进不足。")
    negatives.extend(tag for tag in risk_tags if tag != "未见突出风险扣分项")
    if not positives:
        positives.append("当前未形成明确加分项。")
    if not negatives:
        negatives.append("当前未见突出扣分项。")

    risk_level = "数据不足" if data_points < 60 else "高" if risk_health_score < 45 else "中" if risk_health_score < 70 else "低"
    risk_summary = risk_explanation(risk_tags, risk_level)
    data_summary = data_explanation(data_points)
    watch_points = build_watch_points(row, davis, data_points)
    headline = build_headline(level, volume_price, davis, risk_health_score, data_points)
    key_reasons = unique(davis["evidence"] + volume_price["evidence"] + negatives + positives)[:3]
    explanation_items = unique(
        [trend_text, rsi_text, volume_price["summary"], davis["summary"], risk_summary, data_summary]
    )
    return {
        "headline": headline,
        "key_reasons": key_reasons,
        "score_reasoning": {"positive_reasons": unique(positives)[:5], "negative_reasons": unique(negatives)[:5]},
        "volume_price_explanation": {
            "label": volume_price["label"],
            "summary": volume_price["summary"],
            "evidence": volume_price["evidence"],
        },
        "davis_explanation": {
            "version": davis["version"],
            "label": davis["label"],
            "summary": davis["summary"],
            "evidence": davis["evidence"],
        },
        "risk_explanation": {"risk_level": risk_level, "summary": risk_summary, "risk_tags": risk_tags},
        "data_explanation": {
            "summary": data_summary,
            "technical_summary": data_summary,
            "fundamental_summary": fundamental_data_explanation(davis),
            "sample_size": data_points,
            "latest_trade_date": date_text(row.get("trade_date")),
            "warnings": data_tags,
            "confidence_score": data_confidence_score,
            "technical_completeness": technical_data_completeness,
            "fundamental_completeness": fundamental_data_completeness,
            "davis_data_status": build_davis_data_status(davis),
        },
        "watch_points": watch_points,
        "explanation_items": explanation_items,
    }


def build_headline(level: str, volume_price: dict, davis: dict, risk_health_score: int, data_points: int) -> str:
    if data_points < MIN_REQUIRED_BARS:
        return "当前数据不足，系统仅展示有限历史特征。"
    if level == "风险优先" or davis["label"] == "戴维斯双杀风险" or risk_health_score < 45:
        return "财务成长或趋势偏弱，当前应优先查看风险。"
    if davis["label"] == "戴维斯双击倾向":
        return "财务成长改善且趋势配合较好，出现基础戴维斯双击倾向。"
    if davis["label"] == "估值修复观察":
        return "估值未见明显偏高，趋势开始修复，量能确认仍需观察。"
    if davis.get("valuation_high") and volume_price["label"] in {"量价偏弱", "放量分歧", "放量滞涨"}:
        return "估值偏高且量价确认不足，当前暂无明确戴维斯共振。"
    return "量价与基本面信号尚未形成一致方向，当前以跟踪为主。"


def build_observation_conclusion(
    level: str,
    volume_price: dict,
    davis: dict,
    risk_health_score: int,
    sample_sufficient: bool,
) -> str:
    if not sample_sufficient:
        return "数据不足，先同步"
    if davis["label"] == "戴维斯双杀风险":
        return "双杀风险，谨慎观察"
    if davis["label"] == "戴维斯双击倾向":
        return "双击倾向，继续跟踪"
    if davis.get("performance_improving") and davis.get("trend_positive"):
        return "财务改善，趋势配合"
    if davis.get("valuation_high") and volume_price["label"] not in {"量价配合", "温和放量"}:
        return "估值偏高，量价需确认"
    if "业绩" not in davis.get("available_categories", []):
        return "趋势尚可，财务待确认" if davis.get("trend_positive") else "估值量价偏弱"
    if risk_health_score >= 75:
        return "风险较低，继续观察"
    return "信号未共振，继续跟踪"


def build_observation_tags(
    row: pd.Series,
    volume_price: dict,
    davis: dict,
    risk_health_score: int,
    sample_sufficient: bool,
) -> list[str]:
    if not sample_sufficient:
        return ["数据不足"]
    tags = [
        "估值偏高" if davis.get("valuation_high") else "估值合理" if davis.get("valuation_not_high") else "",
        volume_price["label"],
        (
            "财务改善"
            if davis.get("performance_improving")
            else ("财务分化" if "业绩" in davis.get("available_categories", []) else "财务待确认")
        ),
        "风险低" if risk_health_score >= 75 else "风险偏高" if risk_health_score < 55 else "",
        "趋势偏强" if davis.get("trend_positive") else "",
    ]
    return unique(tags)[:5]


def build_technical_evidence(row: pd.Series, volume_price: dict, davis: dict) -> dict:
    return {
        "trend": {
            "ma5": round_or_none(row.get("ma5")),
            "ma10": round_or_none(row.get("ma10")),
            "ma20": round_or_none(row.get("ma20")),
            "ma60": round_or_none(row.get("ma60")),
            "ma120": round_or_none(row.get("ma120")),
            "ma250": round_or_none(row.get("ma250")),
            "close_vs_ma20": round_or_none(row.get("close_vs_ma20"), 4),
            "close_vs_ma60": round_or_none(row.get("close_vs_ma60"), 4),
            "pct_5d": round_or_none(row.get("pct_5d"), 4),
            "pct_20d": round_or_none(row.get("momentum_20d"), 4),
            "price_change_5d": round_or_none(row.get("price_change_5d"), 2),
            "price_change_20d": round_or_none(row.get("price_change_20d"), 2),
            "prior_20d_high": round_or_none(row.get("high_20")),
            "break_20d_high": bool(row.get("breakout_20d_high", False)),
            "breakout_20d_high": bool(row.get("breakout_20d_high", False)),
            "below_ma20": bool(row.get("breakdown_ma20", False)),
            "breakdown_ma20": bool(row.get("breakdown_ma20", False)),
            "trend_explanation": trend_explanation(row),
        },
        "momentum": {
            "rsi6": round_or_none(row.get("rsi6"), 2),
            "rsi14": round_or_none(row.get("rsi14"), 2),
            "rsi_state": rsi_state(number_or_none(row.get("rsi14"))),
            "rsi_explanation": rsi_explanation(number_or_none(row.get("rsi14"))),
        },
        "activity": {
            "latest_volume": round_or_none(row.get("vol"), 2),
            "latest_amount": round_or_none(row.get("amount"), 2),
            "volume_ma5": round_or_none(row.get("vol_ma5"), 2),
            "volume_ma20": round_or_none(row.get("vol_ma20"), 2),
            "volume_ratio_5d": round_or_none(row.get("volume_ratio_5d"), 4),
            "volume_ratio_20": round_or_none(row.get("volume_ratio_20d"), 4),
            "volume_ratio_20d": round_or_none(row.get("volume_ratio_20d"), 4),
            "amount_ma5": round_or_none(row.get("amount_ma5"), 2),
            "turnover_rate": round_or_none(row.get("turnover_rate"), 4),
            "upper_shadow_ratio": round_or_none(row.get("upper_shadow_ratio"), 4),
            "high_volume_no_progress": bool(row.get("high_volume_no_progress", False)),
            "activity_label": activity_label(
                number_or_none(row.get("volume_ratio_20d")),
                number_or_none(row.get("turnover_rate")),
                number_or_none(row.get("amount")),
            ),
        },
        "volume_price": {
            "label": volume_price["label"],
            "score": volume_price["score"],
            "summary": volume_price["summary"],
            "evidence": volume_price["evidence"],
        },
        "davis": {
            "version": davis["version"],
            "label": davis["label"],
            "score": davis["score"],
            "summary": davis["summary"],
            "latest_financial_end_date": davis.get("latest_financial_end_date"),
        },
        "limit_behavior": {
            "close_limit_up": bool(row.get("close_limit_up", False)),
            "is_limit_down": bool(row.get("is_limit_down", False)),
            "one_word_limit_up": bool(row.get("one_word_limit_up", False)),
            "limit_up_days": int(row.get("limit_up_days", 0)),
            "limit_up_count_5": int(row.get("limit_up_count_5", 0)),
            "limit_up_count_10": int(row.get("limit_up_count_10", 0)),
            "limit_rule": "涨跌停价格按交易所板块和特殊风险标记推导，需以交易所正式规则为准。",
        },
        "notice": COMPLIANCE_NOTICE,
    }


def trend_explanation(row: pd.Series) -> str:
    close = number_or_none(row.get("analysis_close"))
    ma20 = number_or_none(row.get("ma20"))
    ma60 = number_or_none(row.get("ma60"))
    if None in (close, ma20, ma60):
        return "当前样本不足，暂不生成趋势解释。"
    if close > ma20 and close > ma60:
        return "价格位于主要均线上方，趋势结构相对较好。"
    if close > ma20 and close < ma60:
        return "价格短期有所修复，但中期趋势仍需确认。"
    if close < ma20 and close < ma60:
        return "价格位于主要均线下方，趋势结构偏弱。"
    return "价格处于主要均线之间，趋势方向仍需确认。"


def rsi_explanation(value: float | None) -> str:
    if value is None:
        return "当前样本不足，暂不生成 RSI 解释。"
    if value >= 75:
        return "RSI 处于偏高区间，短期过热风险上升。"
    if value >= 55:
        return "RSI 显示动量相对偏强，但尚未进入极端过热区。"
    if value >= 40:
        return "RSI 处于中性区间，动量方向暂不极端。"
    return "RSI 偏弱，短期动量不足。"


def risk_explanation(tags: list[str], level: str) -> str:
    mapping = {
        "ST 风险标签": "存在 ST 风险标签，系统将其列为重点风险对象。",
        "退市相关风险": "存在退市相关风险，系统强制降低观察等级。",
        "停牌或交易状态异常": "当前存在停牌或交易状态异常，短期流动性和交易连续性不足。",
        "放量滞涨且价格推进不足": "成交量明显放大但价格推进不足，短期资金分歧较大。",
        "极低流动性": "成交活跃度较低，可能影响价格连续性和数据有效性。",
    }
    reasons = [mapping[tag] for tag in tags if tag in mapping]
    if reasons:
        return "；".join(reasons)
    if level == "数据不足":
        return "风险样本数据不足，暂不生成完整风险解释。"
    return f"当前风险等级为{level}，未见需要强制降级的突出风险标签。"


def data_explanation(sample_size: int) -> str:
    if sample_size >= 250:
        return "本地日线样本充足，MA、RSI、成交量等指标可正常计算。"
    if sample_size >= 60:
        return "本地日线样本可支持基础分析，但长期均线和部分指标可信度较低。"
    return "本地日线样本不足，暂不生成完整分析。"


def fundamental_data_explanation(davis: dict) -> str:
    fields = davis.get("fields", {})
    has_valuation = any(fields.get(name) is not None for name in VALUATION_COMPLETENESS_FIELDS)
    has_financial_growth = any(fields.get(name) is not None for name in FINANCIAL_GROWTH_FIELDS)
    if has_valuation and has_financial_growth:
        return "估值与财务成长数据已接入，可支持基础戴维斯观察。"
    if has_valuation:
        return "估值数据已接入，财务成长数据未同步或暂无记录。"
    if has_financial_growth:
        return "财务成长数据已接入，估值数据未接入。"
    return "当前未读取到可用基本面字段，戴维斯观察仅使用价格趋势与成交量。"


def build_watch_points(row: pd.Series, davis: dict, data_points: int) -> list[str]:
    points: list[str] = []
    close_vs_ma20 = number_or_none(row.get("close_vs_ma20"))
    if close_vs_ma20 is not None and abs(close_vs_ma20) <= 0.03:
        points.append("观察价格能否维持在 MA20 附近。")
    if (number_or_none(row.get("volume_ratio_20d")) or 0) > 1.5:
        points.append("观察放量后价格是否继续推进。")
    if (number_or_none(row.get("rsi14")) or 0) > 70:
        points.append("观察 RSI 是否继续处于过热区。")
    if bool(row.get("high_volume_no_progress", False)):
        points.append("观察是否继续出现放量但价格推进不足。")
    if "业绩" not in davis.get("available_categories", []):
        points.append("观察后续财务数据补充后是否形成基本面支撑。")
    if data_points < 60:
        points.append("同步该股票日线数据后再查看完整分析。")
    if not points:
        points.extend(["观察量价状态是否发生变化。", "观察风险标签与数据日期是否及时更新。"])
    return unique(points)[:5]


def observation_level(score: int, risk_health: int, data_confidence: int, risk_veto: bool, row: pd.Series) -> str:
    if data_confidence < 50:
        return "数据不足"
    if risk_veto or risk_health < 45:
        return "风险优先"
    if bool(row.get("high_volume_no_progress", False)) or bool(row.get("is_limit_down", False)):
        return "谨慎观察"
    if score >= 72 and risk_health >= 60:
        return "积极观察"
    if score >= 55:
        return "中性观察"
    return "谨慎观察"


def observation_text(level: str) -> str:
    texts = {
        "积极观察": "综合观察偏积极，但仍需结合风险健康、数据可信度和自身研究框架。",
        "中性观察": "综合观察中性，量价、基本面或数据完整性仍需继续跟踪。",
        "风险优先": "当前存在强制降级风险，系统优先展示风险与数据限制。",
        "数据不足": "本地数据不足，当前仅展示有限历史特征，请先同步该股票日线数据。",
    }
    return texts.get(level, "综合观察偏谨慎，应优先查看风险标签和数据可信度。")


def activity_label(volume_ratio: float | None, turnover: float | None, amount: float | None) -> str:
    if amount is None or amount <= 0 or volume_ratio is None:
        return "数据不足"
    if amount * 1000 < 20_000_000:
        return "低流动性"
    if turnover is not None and turnover >= 8:
        return "高换手"
    if volume_ratio >= 2:
        return "明显放量"
    if volume_ratio >= 1.2:
        return "温和放量"
    if volume_ratio <= 0.75:
        return "缩量"
    return "量能平稳"


def rsi_state(value: float | None) -> str:
    if value is None:
        return "数据不足"
    if value < 40:
        return "偏弱"
    if value < 55:
        return "中性"
    if value < 75:
        return "偏强"
    return "过热"


def date_warnings(value: Any) -> list[str]:
    if value is None or pd.isna(value):
        return []
    trade_dt = pd.to_datetime(value).date()
    if (date.today() - trade_dt).days >= 3:
        return [f"当前本地最新行情日期为 {trade_dt.isoformat()}，可能与实时行情存在延迟。"]
    return []


def date_text(value: Any) -> str | None:
    if value is None or pd.isna(value):
        return None
    return pd.to_datetime(value).date().isoformat()


def round_or_none(value: Any, digits: int = 3) -> float | None:
    number = number_or_none(value)
    return None if number is None else round(number, digits)


def number_or_none(value: Any) -> float | None:
    if value is None or pd.isna(value):
        return None
    return float(value)


def source_value(source: Any, name: str) -> float | None:
    if source is None:
        return None
    if isinstance(source, (dict, pd.Series)):
        value = source.get(name)
    else:
        value = getattr(source, name, None)
    if value is not None:
        return safe_number_or_none(value)
    for container_name in ("fundamentals", "financials", "financial_data", "reference_data", "daily_basic"):
        container = source.get(container_name) if isinstance(source, dict) else getattr(source, container_name, None)
        if isinstance(container, (dict, pd.Series)):
            nested_value = container.get(name)
        else:
            nested_value = getattr(container, name, None) if container is not None else None
        if nested_value is not None:
            return safe_number_or_none(nested_value)
    return None


def source_first_value(sources: tuple[Any, ...], names: tuple[str, ...]) -> float | None:
    for source in sources:
        for name in names:
            value = source_value(source, name)
            if value is not None:
                return value
    return None


def source_first_raw_value(sources: tuple[Any, ...], names: tuple[str, ...]) -> Any:
    for source in sources:
        if source is None:
            continue
        for name in names:
            if isinstance(source, (dict, pd.Series)):
                value = source.get(name)
            else:
                value = getattr(source, name, None)
            if value is not None and not pd.isna(value):
                return value
    return None


def calculated_yoy(
    sources: tuple[Any, ...],
    current_names: tuple[str, ...],
    prior_names: tuple[str, ...],
) -> float | None:
    current = source_first_value(sources, current_names)
    prior = source_first_value(sources, prior_names)
    if current is None or prior in (None, 0):
        return None
    return round((current / prior - 1) * 100, 4)


def davis_evidence(fields: dict[str, float | None], available_categories: list[str]) -> list[str]:
    evidence: list[str] = []
    if "估值" in available_categories:
        pe = fields["pe_ttm"] if fields["pe_ttm"] is not None else fields["pe"]
        if pe is not None:
            evidence.append(f"PE 约 {pe:.1f}")
        if fields["pb"] is not None:
            evidence.append(f"PB 约 {fields['pb']:.1f}")
        elif fields["ps"] is not None:
            evidence.append(f"PS 约 {fields['ps']:.1f}")
        elif fields["ps_ttm"] is not None:
            evidence.append(f"PS TTM 约 {fields['ps_ttm']:.1f}")
        elif fields["total_mv"] is not None:
            evidence.append(f"总市值参考值约 {fields['total_mv']:.1f}")
    if "业绩" in available_categories:
        if fields["revenue_yoy"] is not None:
            evidence.append(f"营收同比约 {fields['revenue_yoy']:.1f}%")
        if fields["netprofit_yoy"] is not None:
            evidence.append(f"净利润同比约 {fields['netprofit_yoy']:.1f}%")
        elif fields["roe"] is not None:
            evidence.append(f"ROE 约 {fields['roe']:.1f}%")
        if fields["debt_to_assets"] is not None:
            evidence.append(f"资产负债率约 {fields['debt_to_assets']:.1f}%")
    if "趋势" in available_categories:
        close = fields["close"]
        ma20 = fields["ma20"]
        ma60 = fields["ma60"]
        if close is not None and (ma20 is not None or ma60 is not None):
            positions = []
            if ma20 is not None:
                positions.append("MA20上方" if close >= ma20 else "MA20下方")
            if ma60 is not None:
                positions.append("MA60上方" if close >= ma60 else "MA60下方")
            evidence.append(f"价格位于{'、'.join(positions)}")
        if fields["volume_ratio_20d"] is not None:
            evidence.append(f"20日量比约 {fields['volume_ratio_20d']:.2f}")
    return unique(evidence)[:4]


def safe_number_or_none(value: Any) -> float | None:
    try:
        return number_or_none(value)
    except (TypeError, ValueError):
        return None


def streak(values: pd.Series) -> list[int]:
    result: list[int] = []
    current = 0
    for value in values.fillna(False):
        current = current + 1 if bool(value) else 0
        result.append(current)
    return result


def unique(items: list[str]) -> list[str]:
    return list(dict.fromkeys(item for item in items if item))


def _empty_analysis_result(
    stock: Any,
    *,
    financial_metrics: dict | None = None,
    detail: bool = True,
) -> dict:
    latest_financial_end_date = date_text((financial_metrics or {}).get("end_date"))
    light_result = {
        "ts_code": stock.ts_code,
        "name": stock.name,
        "trade_date": None,
        "score": 0,
        "rating": "数据不足",
        "suggestion": observation_text("数据不足"),
        "observation_conclusion": "数据不足，先同步",
        "observation_tags": ["数据不足"],
        "volume_price_label": "数据不足",
        "davis_label": "数据不足",
        "davis_version": "数据不足",
        "risk_health_score": 0,
        "data_confidence_score": 0,
        "limit_up_days": 0,
    }
    if not detail:
        return light_result

    explanation = {
        "headline": "当前数据不足，系统仅展示有限历史特征。",
        "score_reasoning": {"positive_reasons": ["当前未形成明确加分项。"], "negative_reasons": ["本地日线数据不足。"]},
        "volume_price_explanation": {
            "label": "数据不足",
            "summary": "当前样本不足，暂不生成完整量价解释。",
            "evidence": ["需要同步该股票日线数据。"],
        },
        "davis_explanation": {
            "label": "暂无明显戴维斯信号",
            "summary": "当前可用字段不足，暂无明显戴维斯信号。",
            "evidence": [],
        },
        "risk_explanation": {"risk_level": "数据不足", "summary": "风险样本数据不足，暂不生成完整风险解释。", "risk_tags": ["数据严重不足"]},
        "data_explanation": {
            "summary": "本地日线样本不足，暂不生成完整分析。",
            "technical_summary": "本地日线样本不足，暂不生成完整分析。",
            "fundamental_summary": "当前未读取到可用基本面字段，戴维斯观察仅使用价格趋势与成交量。",
            "sample_size": 0,
            "latest_trade_date": None,
            "warnings": ["日线数据不足"],
            "confidence_score": 0,
            "technical_completeness": 0,
            "fundamental_completeness": 0,
        },
        "watch_points": ["同步该股票日线数据后再查看完整分析。"],
    }
    explanation["explanation_items"] = [
        explanation["volume_price_explanation"]["summary"],
        explanation["davis_explanation"]["summary"],
        explanation["data_explanation"]["summary"],
    ]
    return {
        **light_result,
        "industry": getattr(stock, "industry", None),
        "close": None,
        "legacy_score": 0,
        "trend_score": 0,
        "momentum_score": 0,
        "risk_score": 0,
        "liquidity_score": 0,
        "emotion_score": 0,
        "ma20": None,
        "ma60": None,
        "momentum_20d": None,
        "volatility_20d": None,
        "pct_chg": None,
        "turnover_rate": None,
        "turnover_ma5": None,
        "amount_ratio_5": None,
        "circulating_mkt_cap": None,
        "limit_price_up": None,
        "limit_price_down": None,
        "touch_limit_up": False,
        "close_limit_up": False,
        "open_limit_up": False,
        "one_word_limit_up": False,
        "is_limit_down": False,
        "broke_limit_up": False,
        "limit_up_count_5": 0,
        "limit_up_count_10": 0,
        "data_points": 0,
        "short_emotion_score": 0,
        "volume_price_confirm_score": 0,
        "davis_score": 50,
        "technical_data_completeness": 0,
        "fundamental_data_completeness": 0,
        "fundamental_debug": {
            **{name: None for name in FUNDAMENTAL_DEBUG_FIELDS},
            "latest_financial_end_date": latest_financial_end_date,
            "davis_version": "数据不足",
            "available_fundamental_fields": [],
            "missing_fundamental_fields": list(FUNDAMENTAL_DEBUG_FIELDS),
        },
        "davis_data_status": {
            "valuation": "未接入",
            "financial_growth": "暂无记录" if not latest_financial_end_date else "未同步",
            "market_trend": "不足",
            "latest_financial_end_date": latest_financial_end_date,
            "observation_version": "数据不足",
        },
        "latest_financial_end_date": latest_financial_end_date,
        "comprehensive_observation_level": "数据不足",
        "emotion_tags": ["量价数据不足"],
        "risk_tags": ["数据严重不足"],
        "data_tags": ["日线数据不足"],
        "emotion_boost": 1.0,
        "risk_veto": True,
        "technical_evidence": None,
        "data_warnings": ["本地日线数据不足，请同步该股票日线数据。"],
        "explanation": explanation,
        "explanation_items": explanation["explanation_items"],
        "compliance_notice": COMPLIANCE_NOTICE,
        "disclaimer": COMPLIANCE_NOTICE,
    }
