from __future__ import annotations

from pathlib import Path

import pandas as pd

from app.api.v1 import analysis
from app.models.stock import Stock


ROOT = Path(__file__).resolve().parents[1]


def test_free_analysis_locks_full_technical_evidence(monkeypatch) -> None:
    frame = pd.DataFrame(
        {
            "trade_date": pd.date_range(end="2026-05-29", periods=260, freq="B").date,
            "close": [10.0 + index * 0.01 for index in range(260)],
            "turnover_rate": [2.5] * 260,
        }
    )
    monkeypatch.setattr(analysis, "get_daily_bars", lambda db, code, limit=260: frame)
    stock = Stock(ts_code="600000.SH", symbol="600000", name="浦发银行", industry="银行")

    result = analysis._free_stock_analysis(None, stock, remaining=2)

    assert result["locked"] is True
    assert result["technical_summary"]["ma20"] is not None
    assert result["locked_messages"]["technical_evidence"] == "关键指标依据会员解锁。"


def test_frontend_sync_failure_falls_back_to_local_analysis() -> None:
    script = (ROOT / "app" / "web" / "static" / "app.js").read_text(encoding="utf-8")

    assert "该股票历史行情同步失败，当前展示本地已有历史数据分析结果。" in script
    assert "await analyzeStock(tsCode, {" in script


def test_frontend_error_messages_are_localized() -> None:
    script = (ROOT / "app" / "web" / "static" / "app.js").read_text(encoding="utf-8")

    assert "data?.message || detailToMessage(data?.detail)" in script
    assert "subscription required" in script
    assert "完整功能会员解锁" in script
    assert "function isPaywallMessage" in script
    assert "function paywallCard" in script
    assert "网络连接失败，请确认本地服务已启动。" in script
    assert "后端服务暂不可用，请检查服务状态。" in script
    assert "本地日线数据不足，请先同步该股票日线数据。" in script
    assert "数据源暂不可用，请检查数据源配置。" in script
    assert 'lower.includes("traceback")' in script
    assert 'lower.includes("sqlalchemy")' in script
    assert 'lower.includes("redis")' in script

    english_messages = [
        "Failed " + "to " + "fetch",
        "Network" + "Error",
        "Type" + "Error",
        "Internal " + "Server " + "Error",
        "Not " + "Found",
    ]
    for message in english_messages:
        assert message not in script


def test_analysis_buttons_share_single_handler_and_standard_code_path() -> None:
    script = (ROOT / "app" / "web" / "static" / "app.js").read_text(encoding="utf-8")

    assert "function bindAnalysisButtons" in script
    assert "function normalizeTsCodeForAnalysis" in script
    assert "async function analyzeStock(tsCode, options = {})" in script
    assert 'api(`/api/v1/analysis/${encodeURIComponent(tsCode)}`)' in script
    assert "normalizeTsCodeForAnalysis(button.dataset.analysisCode)" in script
    assert 'data-analysis-target="side-panel"' in script
    assert 'data-analysis-target="main-panel"' in script
    assert "data-rank-analyze" not in script
    assert "data-analyze" not in script


def test_watchlist_large_panel_removed_without_removing_add_form_or_api() -> None:
    markup = (ROOT / "app" / "web" / "static" / "index.html").read_text(encoding="utf-8")
    script = (ROOT / "app" / "web" / "static" / "app.js").read_text(encoding="utf-8")

    assert "<summary>添加自选股</summary>" in markup
    assert 'id="watchlist-form"' in markup
    assert 'id="rankings-body"' in markup
    assert 'id="watchlist-analysis-panel"' in markup
    assert 'id="watchlist-body"' not in markup
    assert 'id="watchlist-cards"' not in markup
    assert 'api("/api/v1/watchlist")' in script
    assert 'api("/api/v1/watchlist", {' in script
    assert "后台同步" not in markup


def test_auth_card_is_unified_and_public_routes_remain_visible() -> None:
    markup = (ROOT / "app" / "web" / "static" / "index.html").read_text(encoding="utf-8")
    script = (ROOT / "app" / "web" / "static" / "app.js").read_text(encoding="utf-8")

    assert 'class="panel account-card"' in markup
    assert 'data-account-tab="login"' in markup
    assert 'data-account-tab="register"' in markup
    assert 'data-account-tab="redeem"' in markup
    assert markup.count('class="panel account-card"') == 1
    assert 'const publicRoutes = new Set(["dashboard", "data-status", "recharge"])' in script
    assert '$("#workspace").classList.remove("hidden")' in script
    assert "请先登录或注册后使用该功能。" in script


def test_recharge_page_has_clear_feedback_and_three_day_trial_code() -> None:
    markup = (ROOT / "app" / "web" / "static" / "index.html").read_text(encoding="utf-8")
    script = (ROOT / "app" / "web" / "static" / "app.js").read_text(encoding="utf-8")

    assert '<option value="3">3 天试用</option>' in markup
    assert 'name="duration_days"' in markup
    assert markup.count("data-redeem-message") == 3
    assert "setRedeemMessage(formElement" in script
    assert "duration_days: durationDays" in script
    assert "function detailToMessage" in script
    assert "value error" in script.lower()
    assert "function rechargeDurationLabel" in script
    assert "充值码已使用或不可用" not in script
    assert "兑换成功，有效期至" in script


def test_stock_search_has_top_pagination_and_analysis_focus() -> None:
    markup = (ROOT / "app" / "web" / "static" / "index.html").read_text(encoding="utf-8")
    script = (ROOT / "app" / "web" / "static" / "app.js").read_text(encoding="utf-8")

    assert 'id="stocks-pagination-top"' in markup
    assert 'id="stocks-pagination-bottom"' in markup
    assert "stock_page_limit" in script
    assert "state.stockOffset" in script
    assert "collapseStockResultsAfterAnalysis(target)" in script
    assert "targetToPanelSelector" in script
    assert "shouldScrollAnalysis(target)" in script
    assert 'api(`/api/v1/analysis/${encodeURIComponent(tsCode)}`)' in script
    assert "function singleStockSyncButton" not in script


def test_stock_search_pc_analysis_stays_in_right_side_panel() -> None:
    styles = (ROOT / "app" / "web" / "static" / "styles.css").read_text(encoding="utf-8")
    markup = (ROOT / "app" / "web" / "static" / "index.html").read_text(encoding="utf-8")

    assert 'id="analysis-panel"' in markup
    assert "grid-template-columns: minmax(0, 62fr) minmax(340px, 38fr);" in styles
    assert "#stocks-page .analysis-panel.has-analysis" in styles
    stocks_rule = styles.split("#stocks-page .analysis-panel.has-analysis", 1)[1].split("}", 1)[0]
    assert "position: sticky" in stocks_rule
    assert "grid-column: 1 / -1" not in stocks_rule


def test_watchlist_workspace_has_side_analysis_and_unified_pool_sync() -> None:
    styles = (ROOT / "app" / "web" / "static" / "styles.css").read_text(encoding="utf-8")
    markup = (ROOT / "app" / "web" / "static" / "index.html").read_text(encoding="utf-8")
    script = (ROOT / "app" / "web" / "static" / "app.js").read_text(encoding="utf-8")

    assert 'id="sync-watchlist-data"' in markup
    assert "盘中读取本地数据" in markup
    assert 'id="admin-sync-watchlist"' in markup
    assert "#watchlist-page .analysis-panel.has-analysis" in styles
    watchlist_rule = styles.split("#watchlist-page .analysis-panel.has-analysis", 1)[1].split("}", 1)[0]
    assert "position: sticky" in watchlist_rule
    assert "grid-column: auto" in watchlist_rule
    assert "grid-column: 1 / -1" not in watchlist_rule
    assert 'api("/api/v1/watchlist/sync", { method: "POST" })' in script
    assert '$("#sync-watchlist-data")?.addEventListener("click", syncWatchlist)' in script
    assert "member-only" in script


def test_frontend_uses_analysis_response_dates() -> None:
    script = (ROOT / "app" / "web" / "static" / "app.js").read_text(encoding="utf-8")

    assert "function analysisDateInfo" in script
    assert "dataDates.individual_latest_trade_date" in script
    assert "stock.latest_trade_date" in script
    assert "排行快照日期与个股行情日期不一致，当前分析以个股行情日期为准。" in script


def test_rankings_show_each_stock_trade_date_without_row_sync_actions() -> None:
    markup = (ROOT / "app" / "web" / "static" / "index.html").read_text(encoding="utf-8")
    script = (ROOT / "app" / "web" / "static" / "app.js").read_text(encoding="utf-8")

    assert "行情日期" in markup
    assert "function rankingRow" in script
    assert "pending-row" in script
    assert "needs_sync" in script
    assert "formatTradeDate(row.trade_date)" in script
    assert '<td>${formatTradeDate(row.trade_date)}</td>' in script
    assert "data-sync-analysis" in script
    assert "bindAnalysisSyncActions(panel, options)" in script
    assert "function renderSingleStockSyncAction" not in script
    assert "function singleStockSyncButton" not in script
    assert "更新当前股票数据" not in script


def test_single_stock_sync_is_only_exposed_when_analysis_data_is_insufficient() -> None:
    script = (ROOT / "app" / "web" / "static" / "app.js").read_text(encoding="utf-8")

    assert "${renderSingleStockSyncAction(result)}" not in script
    assert "同步该股票日线数据" in script
    assert 'const canSync = error.message.includes("日线数据不足")' in script
    assert 'api(`/api/v1/analysis/${encodeURIComponent(tsCode)}/sync`, { method: "POST" })' in script
    assert "function singleStockSyncButton" not in script


def test_data_status_uses_registered_system_endpoint() -> None:
    script = (ROOT / "app" / "web" / "static" / "app.js").read_text(encoding="utf-8")

    assert 'api("/api/v1/data-model-status")' in script
    assert "/api/v1/system/data-model-status" not in script


def test_analysis_cards_use_responsive_columns() -> None:
    styles = (ROOT / "app" / "web" / "static" / "styles.css").read_text(encoding="utf-8")

    assert "grid-template-columns: repeat(auto-fit, minmax(128px, 1fr));" in styles
    assert "grid-template-columns: repeat(auto-fit, minmax(170px, 1fr));" in styles


def test_score_methodology_explains_full_score_and_risk_penalty() -> None:
    script = (ROOT / "app" / "web" / "static" / "app.js").read_text(encoding="utf-8")
    styles = (ROOT / "app" / "web" / "static" / "styles.css").read_text(encoding="utf-8")

    assert "function scoreMethodologyBlock" in script
    assert "量价计算逻辑说明" in script
    assert "风险健康不是风险加分" in script
    assert "完整算法公式" in script
    assert "全部权重" in script
    assert "量价 40%" not in script
    assert "close_ma20 *" not in script
    assert "score-method-details" in styles


def test_admin_sync_center_and_snapshot_refresh_are_admin_only_surfaces() -> None:
    markup = (ROOT / "app" / "web" / "static" / "index.html").read_text(encoding="utf-8")
    script = (ROOT / "app" / "web" / "static" / "app.js").read_text(encoding="utf-8")

    assert "数据同步中心" in markup
    assert 'id="refresh-ranking-snapshot"' in markup
    assert 'id="admin-sync-watchlist"' in markup
    assert 'data-route="local-admin"' in markup
    assert "api(\"/api/v1/admin/ranking-snapshot/refresh\", { method: \"POST\" })" in script
    assert "renderRankingMeta(meta)" in script


def test_technical_evidence_uses_summary_cards_and_collapsed_full_metrics() -> None:
    script = (ROOT / "app" / "web" / "static" / "app.js").read_text(encoding="utf-8")

    assert "function renderTechnicalEvidence" in script
    assert "evidence-summary-grid" in script
    assert "趋势状态" in script
    assert "动量状态" in script
    assert "量能状态" in script
    assert "量价状态" in script
    assert "戴维斯观察" in script
    assert "前20日高点" in script
    assert "不等同于站上 MA20" in script
    assert '<details class="evidence-details evidence-all-details">' in script
    assert "<summary>展开查看完整指标</summary>" in script
    assert "完整关键指标依据会员解锁。" in script
    assert "function renderFreeTechnicalSummary" in script


def test_structured_explanation_renderer_is_present() -> None:
    script = (ROOT / "app" / "web" / "static" / "app.js").read_text(encoding="utf-8")
    styles = (ROOT / "app" / "web" / "static" / "styles.css").read_text(encoding="utf-8")

    assert "function renderAnalysisExplanation" in script
    assert "为什么是这个结果？" in script
    assert "volume_price_explanation" in script
    assert "davis_explanation" in script
    assert "risk_explanation" in script
    assert "watch_points" in script
    assert ".why-result" in styles


def test_davis_frontend_uses_simplified_neutral_fallback() -> None:
    script = (ROOT / "app" / "web" / "static" / "app.js").read_text(encoding="utf-8")

    assert "暂无明显戴维斯信号" in script
    assert "当前基本面数据不足，暂不生成戴维斯观察。" not in script


def test_analysis_default_view_is_reduced_and_splits_data_completeness() -> None:
    script = (ROOT / "app" / "web" / "static" / "app.js").read_text(encoding="utf-8")

    assert "查看数据完整度与戴维斯版本" in script
    assert "基本面数据完整度" in script
    assert '${explanationCard("数据可信度"' not in script
    assert '${reasonList("加分项"' not in script
    assert '${reasonList("扣分项"' not in script
    assert "<summary>查看数据范围与状态</summary>" in script
    assert "一句话结论" in script
    assert "primary-cards" in script
    assert "keyReasons" in script


def test_watchlist_ranking_uses_short_conclusion_and_tags() -> None:
    markup = (ROOT / "app" / "web" / "static" / "index.html").read_text(encoding="utf-8")
    script = (ROOT / "app" / "web" / "static" / "app.js").read_text(encoding="utf-8")

    assert "<th>观察结论</th>" in markup
    assert "<th>建议</th>" not in markup
    assert "function rankingConclusion" in script
    assert ".slice(0, 24)" in script
    assert "function rankingTagBadges" in script


def test_forbidden_marketing_words_absent_from_app_output() -> None:
    forbidden = ["\u4e70\u5165", "\u5356\u51fa", "\u63a8\u8350", "\u725b\u80a1", "\u5fc5\u6da8", "\u6536\u76ca\u9884\u6d4b"]
    paths = [
        ROOT / "app" / "services" / "analysis_service.py",
        ROOT / "app" / "api" / "v1" / "analysis.py",
        ROOT / "app" / "web" / "static" / "app.js",
        ROOT / "app" / "web" / "static" / "index.html",
    ]
    text = "\n".join(path.read_text(encoding="utf-8") for path in paths)

    for word in forbidden:
        assert word not in text


def test_mobile_analysis_layout_is_compact() -> None:
    styles = (ROOT / "app" / "web" / "static" / "styles.css").read_text(encoding="utf-8")

    assert ".analysis-core {\n    grid-template-columns: repeat(2, minmax(0, 1fr));" in styles
    assert ".evidence-summary-grid {\n    grid-template-columns: repeat(2, minmax(0, 1fr));" in styles
    assert "max-height: min(88vh, 760px);" in styles
    assert "grid-template-columns: minmax(58px, 0.82fr) minmax(0, 1.18fr);" in styles
