from __future__ import annotations

from datetime import date

from pydantic import BaseModel, Field


class StockAnalysisRead(BaseModel):
    ts_code: str
    name: str
    industry: str | None = None
    trade_date: date | None
    close: float | None
    score: int
    rating: str
    suggestion: str
    observation_conclusion: str | None = None
    observation_tags: list[str] = Field(default_factory=list)
    trend_score: int
    momentum_score: int
    risk_score: int
    liquidity_score: int
    emotion_score: int
    ma20: float | None
    ma60: float | None
    momentum_20d: float | None
    volatility_20d: float | None
    pct_chg: float | None
    turnover_rate: float | None
    turnover_ma5: float | None = None
    amount_ratio_5: float | None = None
    circulating_mkt_cap: float | None
    limit_price_up: float | None
    limit_price_down: float | None
    touch_limit_up: bool
    close_limit_up: bool
    open_limit_up: bool
    one_word_limit_up: bool = False
    is_limit_down: bool
    broke_limit_up: bool
    limit_up_days: int
    data_points: int
    short_emotion_score: int | None = None
    risk_health_score: int | None = None
    data_confidence_score: int | None = None
    technical_data_completeness: int | None = None
    fundamental_data_completeness: int | None = None
    fundamental_debug: dict | None = None
    comprehensive_observation_level: str | None = None
    emotion_tags: list[str] = Field(default_factory=list)
    risk_tags: list[str] = Field(default_factory=list)
    data_tags: list[str] = Field(default_factory=list)
    emotion_boost: float | None = None
    risk_veto: bool | None = None
    technical_evidence: dict | None = None
    data_warnings: list[str] = Field(default_factory=list)
    volume_price_confirm_score: int | None = None
    volume_price_label: str | None = None
    davis_score: int | None = None
    davis_label: str | None = None
    davis_version: str | None = None
    davis_data_status: dict | None = None
    latest_financial_end_date: date | None = None
    explanation: dict
    explanation_items: list[str] = Field(default_factory=list)
    compliance_notice: str | None = None
    disclaimer: str
