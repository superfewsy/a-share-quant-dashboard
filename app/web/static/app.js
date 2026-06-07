const state = {
  token: localStorage.getItem("access_token") || "",
  user: null,
  route: "dashboard",
  suggestTimer: null,
  theme: localStorage.getItem("theme") || "",
  accountTab: "login",
  stockLimit: Number(localStorage.getItem("stock_page_limit")) || 20,
  stockOffset: 0,
  stockLastCount: 0,
  rankingsDirty: false,
};

const titles = {
  dashboard: ["首页总览", "查看账号状态、数据概况和风险提示"],
  stocks: ["股票搜索", "搜索股票并查看模型评分与指标观察"],
  watchlist: ["自选排行", "管理自己的股票池并批量评分"],
  "data-status": ["数据与模型状态", "查看数据源、模型状态和本地快照说明"],
  recharge: ["充值码兑换", "兑换会员使用时间"],
  "local-admin": ["管理后台", "管理用户、充值码和系统状态"],
};
const publicRoutes = new Set(["dashboard", "data-status", "recharge"]);

const $ = (selector) => document.querySelector(selector);
const $$ = (selector) => Array.from(document.querySelectorAll(selector));

function authHeaders() {
  return state.token ? { Authorization: `Bearer ${state.token}` } : {};
}

async function api(path, options = {}) {
  let response;
  try {
    response = await fetch(path, {
      ...options,
      headers: {
        "Content-Type": "application/json",
        ...authHeaders(),
        ...(options.headers || {}),
      },
    });
  } catch (error) {
    throw new Error(normalizeErrorMessage(error, null));
  }
  const text = await response.text();
  let data = null;
  try {
    data = text ? JSON.parse(text) : null;
  } catch {
    data = null;
  }
  if (!response.ok) {
    if (response.status === 401 && state.token) {
      const error = new Error(normalizeErrorMessage(null, data, response.status) || "登录已失效，请重新登录");
      error.silent = true;
      showLoginScreen(error.message, true);
      throw error;
    }
    throw new Error(normalizeErrorMessage(null, data, response.status));
  }
  return data;
}

function normalizeErrorMessage(error, data = null, status = 0) {
  const backendMessage = data?.message || detailToMessage(data?.detail);
  if (backendMessage) {
    if (status === 409 && String(backendMessage).includes("日线数据不足")) {
      return "本地日线数据不足，请先同步该股票日线数据。";
    }
    return sanitizeUserMessage(backendMessage);
  }

  return localizedTechnicalError(error?.message || error, status);
}

function detailToMessage(detail) {
  if (!Array.isArray(detail)) return detail;
  const messages = detail
    .map((item) => item?.msg || item?.message || "")
    .filter(Boolean);
  return messages.join("；") || null;
}

function sanitizeUserMessage(message) {
  const text = String(message || "").trim().replace(/^value error,\s*/i, "");
  const lower = text.toLowerCase();
  if (lower.includes("not authenticated") || lower.includes("invalid token")) return "请先登录或注册后使用该功能。";
  if (lower.includes("subscription required")) return "完整功能会员解锁。输入充值码后可查看模型评分、排行榜和批量分析功能。";
  const localized = localizedTechnicalError(text);
  if (localized !== "数据暂时不可用，请稍后重试。") return localized;
  return text || localized;
}

function localizedTechnicalError(rawValue, status = 0) {
  const lower = String(rawValue || "").toLowerCase();
  if (lower.includes("failed") && lower.includes("fetch")) return "网络连接失败，请确认本地服务已启动。";
  if (lower.includes("networkerror") || lower.includes("network error")) return "网络连接失败，请确认本地服务已启动。";
  if (lower.includes("internal server error")) return "后端服务暂不可用，请检查服务状态。";
  if (lower.includes("redis") || lower.includes("celery")) return "后端服务暂不可用，请检查服务状态。";
  if (lower.includes("sqlalchemy") || lower.includes("traceback")) return "后端服务暂不可用，请检查服务状态。";
  if (lower.includes("tushare") && lower.includes("token")) return "数据源暂不可用，请检查数据源配置。";
  if (status === 404 || lower.includes("not found")) return "请求的资源不存在。";
  if (lower.includes("typeerror")) return "请求失败，请稍后重试。";
  if (status === 409) return "本地日线数据不足，请先同步该股票日线数据。";
  if (status >= 500) return "后端服务暂不可用，请检查服务状态。";
  if (status) return "请求失败，请稍后重试。";
  return "数据暂时不可用，请稍后重试。";
}

function showLoginScreen(message = "", error = false) {
  state.token = "";
  state.user = null;
  state.route = "dashboard";
  localStorage.removeItem("access_token");
  closeAnalysisSheet();
  renderSession();
  window.scrollTo({ top: 0, left: 0, behavior: "smooth" });
  setTimeout(() => $("#login-account")?.focus(), 120);
  if (message) {
    toast(message, error);
  }
}

function toastError(error) {
  if (!error?.silent) {
    toast(normalizeErrorMessage(error), true);
  }
}

function toast(message, error = false) {
  const box = $("#toast");
  box.textContent = message;
  box.classList.toggle("error", error);
  box.classList.remove("hidden");
  setTimeout(() => box.classList.add("hidden"), 3200);
}

function setRoute(route) {
  if (!state.user && !publicRoutes.has(route)) {
    toast("请先登录或注册后使用该功能。", true);
    setAccountTab("login");
    route = "dashboard";
  }
  if (route === "local-admin" && !state.user?.is_admin) {
    toast("管理员权限不足", true);
    route = "dashboard";
  }
  state.route = route;
  const [safeTitle, safeSubtitle] = titles[route] || titles.dashboard;
  $("#page-title").textContent = safeTitle;
  $("#page-subtitle").textContent = safeSubtitle;
  document.title = `AshareScore｜${safeTitle}`;
  $$(".nav-item").forEach((button) => {
    button.classList.toggle("active", button.dataset.route === route);
  });
  $$(".page").forEach((page) => page.classList.remove("active"));
  $(`#${route}-page`)?.classList.add("active");
  if (route === "stocks") {
    loadStocks();
  }
  if (route === "watchlist") {
    loadWatchlistCount();
    loadRankings(state.rankingsDirty);
  }
  if (route === "data-status") {
    loadDataModelStatus();
  }
  if (route === "local-admin") {
    loadAdminDashboard();
  }
}

function initTheme() {
  setTheme(state.theme || "dark");
}

function setTheme(theme) {
  state.theme = theme;
  document.documentElement.dataset.theme = theme;
  localStorage.setItem("theme", theme);
  $("#theme-toggle").textContent = theme === "dark" ? "日" : "月";
  $("#theme-toggle").title = theme === "dark" ? "切换到亮色" : "切换到暗色";
}

function toggleTheme() {
  setTheme(state.theme === "dark" ? "light" : "dark");
}

function formatDateTime(value) {
  if (!value) return "未开通";
  return new Date(value).toLocaleString("zh-CN", { hour12: false });
}

function formatSubscription(value) {
  if (!value) return "未开通";
  const date = new Date(value);
  if (date.getFullYear() >= 2100) return "长期有效";
  return date.toLocaleString("zh-CN", { hour12: false });
}

function isMemberUser() {
  if (!state.user) return false;
  if (state.user.is_admin) return true;
  if (!state.user.subscription_expires_at) return false;
  return new Date(state.user.subscription_expires_at) > new Date();
}

function setAccountTab(tab) {
  state.accountTab = tab;
  $$(".account-tab").forEach((button) => {
    button.classList.toggle("active", button.dataset.accountTab === tab);
  });
  $$(".account-pane").forEach((pane) => {
    pane.classList.toggle("active", pane.dataset.accountPane === tab);
  });
}

function setFormMessage(selector, message = "") {
  const element = $(selector);
  if (element) element.textContent = message;
}

function setRedeemMessage(form, message = "") {
  const element = form?.querySelector("[data-redeem-message]") || $("#redeem-message");
  if (element) element.textContent = message;
}

function renderSession() {
  const loggedIn = Boolean(state.token && state.user);
  $("#auth-view").classList.toggle("hidden", loggedIn);
  $("#workspace").classList.remove("hidden");
  $("#logout-button").classList.toggle("hidden", !loggedIn);
  $("#session-label").textContent = loggedIn ? state.user.username : "未登录";
  $("#account-status").textContent = loggedIn
    ? `${state.user.username} · ${formatSubscription(state.user.subscription_expires_at)}`
    : "未登录";
  $$(".admin-only").forEach((item) => item.classList.toggle("hidden", !state.user?.is_admin));
  $$(".member-only").forEach((item) => item.classList.toggle("hidden", !isMemberUser()));

  if (loggedIn) {
    $("#metric-user").textContent = state.user.username;
    $("#metric-subscription").textContent = formatSubscription(state.user.subscription_expires_at);
    loadWatchlistCount();
    setRoute(state.route);
  } else {
    setAccountTab(state.accountTab || "login");
    if (!publicRoutes.has(state.route)) state.route = "dashboard";
    setRoute(state.route);
  }
}

async function refreshMe() {
  if (!state.token) {
    renderSession();
    return;
  }
  try {
    state.user = await api("/api/v1/auth/me");
  } catch {
    state.token = "";
    state.user = null;
    localStorage.removeItem("access_token");
  }
  renderSession();
}

async function submitLogin(event) {
  event.preventDefault();
  const form = new FormData(event.currentTarget);
  setFormMessage("#login-message");
  try {
    const data = await api("/api/v1/auth/login", {
      method: "POST",
      body: JSON.stringify({
        account: form.get("account"),
        password: form.get("password"),
      }),
    });
    state.token = data.access_token;
    state.user = data.user;
    localStorage.setItem("access_token", state.token);
    toast("登录成功");
    renderSession();
  } catch (error) {
    setFormMessage("#login-message", error.message || "账号或密码错误");
    toastError(error);
  }
}

async function submitRegister(event) {
  event.preventDefault();
  const form = new FormData(event.currentTarget);
  setFormMessage("#register-message");
  try {
    const data = await api("/api/v1/auth/register", {
      method: "POST",
      body: JSON.stringify({
        email: form.get("email"),
        username: form.get("username"),
        password: form.get("password"),
        risk_acknowledged: Boolean(form.get("risk_acknowledged")),
        terms_accepted: Boolean(form.get("risk_acknowledged")),
      }),
    });
    state.token = data.access_token;
    state.user = data.user;
    localStorage.setItem("access_token", state.token);
    toast("账号已创建");
    renderSession();
  } catch (error) {
    setFormMessage("#register-message", error.message || "注册失败，请检查填写内容");
    toastError(error);
  }
}

async function submitRedeem(event) {
  event.preventDefault();
  const formElement = event.currentTarget;
  setRedeemMessage(formElement);
  if (!state.token) {
    const message = "请先登录或注册后兑换充值码";
    setRedeemMessage(formElement, message);
    setAccountTab("login");
    setFormMessage("#login-message", message);
    toast(message, true);
    return;
  }
  const form = new FormData(formElement);
  try {
    const data = await api("/api/v1/recharge/redeem", {
      method: "POST",
      body: JSON.stringify({
        code: form.get("code"),
        risk_acknowledged: Boolean(form.get("risk_acknowledged")),
      }),
    });
    const message = data.message || `兑换成功，有效期至 ${formatDateTime(data.subscription_expires_at)}`;
    setRedeemMessage(formElement, `${message}，有效期至 ${formatDateTime(data.subscription_expires_at)}`);
    toast(message);
    formElement.reset();
    await refreshMe();
  } catch (error) {
    setRedeemMessage(formElement, error.message || "充值码兑换失败");
    toastError(error);
  }
}

async function submitCreateCodes(event) {
  event.preventDefault();
  const form = new FormData(event.currentTarget);
  try {
    const durationDays = Number(form.get("duration_days"));
    const data = await api("/api/v1/admin/recharge-codes", {
      method: "POST",
      body: JSON.stringify({
        duration_days: durationDays,
        count: Number(form.get("count")),
        batch_no: "admin",
        note: form.get("note") || `${durationLabelFromDays(durationDays)} admin generated`,
      }),
    });
    $("#generated-codes").value = data.codes.join("\n");
    toast(`${durationLabelFromDays(data.duration_days || durationDays)}充值码已生成，请及时复制`);
    await loadAdminDashboard();
  } catch (error) {
    toastError(error);
  }
}

async function loadAdminDashboard() {
  if (!state.user?.is_admin) return;
  await Promise.allSettled([loadAdminOverview(), loadAdminCodes(), loadAdminUsers(), loadAdminSyncCenter()]);
}

async function loadDataModelStatus() {
  const box = $("#data-model-status");
  try {
    const data = await api("/api/v1/data-model-status");
    box.innerHTML = `
      <div><span>当前数据源类型</span><strong>${escapeHtml(data.data_source || "-")}</strong></div>
      <div><span>本地快照</span><strong>${data.is_local_snapshot ? "是" : "否"}</strong></div>
      <div><span>非实时数据</span><strong>${data.is_realtime ? "否" : "是"}</strong></div>
      <div><span>最新数据日期</span><strong>${data.latest_data_date || "-"}</strong></div>
      <div><span>数据能力说明</span><strong><a href="${data.data_guidance_url || "/data-sources"}" target="_blank">查看</a></strong></div>
      <div><span>评分说明</span><strong><a href="${data.scoring_guidance_url || "/score-methodology"}" target="_blank">查看</a></strong></div>
    `;
  } catch (error) {
    box.innerHTML = `<div><span>状态</span><strong>${escapeHtml(error.message)}</strong></div>`;
  }

  if (state.user?.is_admin) {
    await loadAdminDataModelStatus();
  }
}

async function loadAdminDataModelStatus() {
  const details = $("#admin-data-model-status");
  const body = $("#admin-data-model-status-body");
  details.classList.remove("hidden");
  body.innerHTML = `<div><span>状态</span><strong>加载中</strong></div>`;
  try {
    const data = await api("/api/v1/admin/data-model-status");
    const snapshots = data.snapshots || {};
    body.innerHTML = `
      <div><span>最新日线数据日期</span><strong>${data.latest_daily_data_date || "-"}</strong></div>
      <div><span>股票基础数据数量</span><strong>${data.stock_basic_count ?? "-"}</strong></div>
      <div><span>日线数据样本数量</span><strong>${data.daily_bar_sample_count ?? "-"}</strong></div>
      <div><span>最近一次单股同步时间</span><strong>${formatDateTime(data.last_single_stock_sync_at)}</strong></div>
      <div><span>最近一次全市场同步时间</span><strong>${formatDateTime(data.last_market_sync_at)}</strong></div>
      <div><span>最近一次排行榜快照时间</span><strong>${formatDateTime(data.last_ranking_snapshot_at)}</strong></div>
      <div><span>个股行情日期</span><strong>${data.latest_daily_data_date || "-"}</strong></div>
      <div><span>排行快照日期</span><strong>${data.ranking_snapshot_latest_date || "-"}</strong></div>
      <div><span>TUSHARE_TOKEN</span><strong>${data.tushare_token_configured ? "已配置" : "未配置"}</strong></div>
      <div><span>快照是否滞后</span><strong>${data.ranking_snapshot_stale ? "是" : "否"}</strong></div>
      <div><span>诊断</span><strong>${escapeHtml(data.diagnostic_message || "-")}</strong></div>
      <div><span>market_state_snapshot</span><strong>${snapshots.market_state_snapshot ? "可用" : "不可用"}</strong></div>
      <div><span>sector_heat_snapshot</span><strong>${snapshots.sector_heat_snapshot ? "可用" : "不可用"}</strong></div>
      <div><span>ranking_snapshot</span><strong>${snapshots.ranking_snapshot ? "可用" : "不可用"}</strong></div>
      <div><span>limit_chain_snapshot</span><strong>${snapshots.limit_chain_snapshot ? "可用" : "不可用"}</strong></div>
      <div><span>快照股票数量</span><strong>${data.snapshot_stock_count ?? 0}</strong></div>
      <div><span>行业热度数量</span><strong>${data.sector_heat_count ?? 0}</strong></div>
      <div><span>最近同步错误摘要</span><strong>${escapeHtml(data.recent_sync_error || "-")}</strong></div>
      <div><span>数据不足股票数量</span><strong>${data.insufficient_data_stock_count ?? "-"}</strong></div>
      <div><span>高风险股票数量</span><strong>${data.high_risk_stock_count ?? "-"}</strong></div>
      <div><span>高情绪股票数量</span><strong>${data.high_emotion_stock_count ?? "-"}</strong></div>
    `;
  } catch (error) {
    body.innerHTML = `<div><span>状态</span><strong>${escapeHtml(error.message)}</strong></div>`;
  }
}

async function loadAdminSyncCenter() {
  const box = $("#data-sync-center-status");
  if (!box) return;
  box.innerHTML = `<div><span>状态</span><strong>加载中</strong></div>`;
  try {
    const data = await api("/api/v1/admin/data-model-status");
    box.innerHTML = renderSyncCenterStatus(data);
  } catch (error) {
    box.innerHTML = `<div><span>状态</span><strong>${escapeHtml(error.message)}</strong></div>`;
  }
}

function renderSyncCenterStatus(data) {
  return `
    <div><span>TUSHARE_TOKEN</span><strong>${data.tushare_token_configured ? "已配置" : "未配置"}</strong></div>
    <div><span>个股行情日期</span><strong>${data.latest_daily_data_date || "-"}</strong></div>
    <div><span>排行快照日期</span><strong>${data.ranking_snapshot_latest_date || "-"}</strong></div>
    <div><span>日期一致</span><strong>${data.ranking_snapshot_stale ? "否" : "是"}</strong></div>
    <div><span>最近一次同步时间</span><strong>${formatDateTime(data.last_single_stock_sync_at)}</strong></div>
    <div><span>最近一次快照时间</span><strong>${formatDateTime(data.last_ranking_snapshot_at)}</strong></div>
    <div><span>最近成功数</span><strong>${data.snapshot_stock_count ?? 0}</strong></div>
    <div><span>最近失败数</span><strong>${data.insufficient_data_stock_count ?? "-"}</strong></div>
    <div><span>诊断</span><strong>${escapeHtml(data.diagnostic_message || "-")}</strong></div>
  `;
}

async function refreshRankingSnapshot() {
  const box = $("#data-sync-center-status");
  if (box) box.innerHTML = `<div><span>状态</span><strong>正在刷新排行快照</strong></div>`;
  try {
    const data = await api("/api/v1/admin/ranking-snapshot/refresh", { method: "POST" });
    toast(data.message || "已刷新当前排行快照。");
    if (box) {
      box.innerHTML = `
        <div><span>刷新前快照日期</span><strong>${data.snapshot_trade_date_before || "-"}</strong></div>
        <div><span>刷新后快照日期</span><strong>${data.snapshot_trade_date_after || "-"}</strong></div>
        <div><span>参与评分股票数</span><strong>${data.stocks_scored ?? 0}</strong></div>
        <div><span>成功数</span><strong>${data.success_count ?? 0}</strong></div>
        <div><span>失败数</span><strong>${data.failed_count ?? 0}</strong></div>
        <div><span>说明</span><strong>${escapeHtml(data.message || "-")}</strong></div>
      `;
    }
    await loadAdminDataModelStatus();
  } catch (error) {
    toastError(error);
    if (box) box.innerHTML = `<div><span>状态</span><strong>${escapeHtml(error.message)}</strong></div>`;
  }
}

async function loadAdminOverview() {
  try {
    const data = await api("/api/v1/admin/overview");
    $("#admin-overview").innerHTML = `
      <div><span>用户总数</span><strong>${data.total_users}</strong></div>
      <div><span>今日新增</span><strong>${data.today_new_users}</strong></div>
      <div><span>会员用户</span><strong>${data.member_users}</strong></div>
      <div><span>未使用码</span><strong>${data.unused_recharge_codes}</strong></div>
    `;
  } catch (error) {
    $("#admin-overview").innerHTML = `<div class="error-text">后台统计暂时不可用</div>`;
  }
}

async function loadAdminCodes() {
  const tbody = $("#admin-codes-body");
  tbody.innerHTML = `<tr><td colspan="6">正在加载</td></tr>`;
  try {
    const rows = await api("/api/v1/admin/recharge-codes?limit=100");
    if (!rows.length) {
      tbody.innerHTML = `<tr><td colspan="6">暂无充值码</td></tr>`;
      return;
    }
    tbody.innerHTML = rows
      .map(
        (row) => `
          <tr>
            <td>${row.code_preview || "-"}</td>
            <td>${rechargeDurationLabel(row)}</td>
            <td><span class="badge">${codeStatus(row.status)}</span></td>
            <td>${row.redeemed_by_username || "-"}</td>
            <td>${formatDateTime(row.created_at)}</td>
            <td>${formatDateTime(row.redeemed_at)}</td>
          </tr>
        `,
      )
      .join("");
  } catch (error) {
    tbody.innerHTML = `<tr><td colspan="6">数据暂时不可用，请稍后再试</td></tr>`;
  }
}

async function loadAdminUsers() {
  const tbody = $("#admin-users-body");
  tbody.innerHTML = `<tr><td colspan="6">正在加载</td></tr>`;
  try {
    const rows = await api("/api/v1/admin/users?limit=100");
    if (!rows.length) {
      tbody.innerHTML = `<tr><td colspan="6">暂无用户</td></tr>`;
      return;
    }
    tbody.innerHTML = rows
      .map(
        (row) => `
          <tr>
            <td>${escapeHtml(row.username)}<br><span class="muted">${escapeHtml(row.email)}</span></td>
            <td><span class="badge">${row.role}</span></td>
            <td>${row.is_member ? "有效" : "未开通"}</td>
            <td>${formatDateTime(row.subscription_expires_at)}</td>
            <td>${row.risk_acknowledged ? "已确认" : "未确认"}</td>
            <td>${formatDateTime(row.last_login_at)}</td>
          </tr>
        `,
      )
      .join("");
  } catch (error) {
    tbody.innerHTML = `<tr><td colspan="6">数据暂时不可用，请稍后再试</td></tr>`;
  }
}

async function copyGeneratedCodes() {
  const value = $("#generated-codes").value.trim();
  if (!value) {
    toast("暂无可复制的充值码", true);
    return;
  }
  try {
    await navigator.clipboard.writeText(value);
    toast("充值码已复制");
  } catch {
    $("#generated-codes").select();
    toast("已选中文本，请手动复制");
  }
}

function durationLabelFromDays(days) {
  const value = Number(days || 0);
  if (!value) return "-";
  if (value % 30 === 0) return `${value / 30} 个月`;
  return `${value} 天`;
}

function rechargeDurationLabel(row) {
  if (row.code_type === "days" && row.code_value) return durationLabelFromDays(row.code_value);
  if (row.duration_months) return `${row.duration_months} 个月`;
  return "-";
}

function codeStatus(status) {
  if (status === "available") return "未使用";
  if (status === "redeemed") return "已使用";
  if (status === "expired") return "已过期";
  return status || "-";
}

async function loadStocks(options = {}) {
  if (options.reset) state.stockOffset = 0;
  const tbody = $("#stocks-body");
  const cards = $("#stocks-cards");
  tbody.innerHTML = `<tr><td colspan="6">加载中</td></tr>`;
  cards.innerHTML = `<div class="mobile-card">加载中</div>`;
  renderStockPagination();
  const q = $("#stock-query").value.trim();
  if (!isMemberUser() && !q) {
    const message = "免费用户请输入股票代码或名称后搜索。";
    tbody.innerHTML = `<tr><td colspan="6">${message}</td></tr>`;
    cards.innerHTML = `<div class="mobile-card">${message}</div>`;
    state.stockLastCount = 0;
    renderStockPagination();
    return;
  }
  const params = new URLSearchParams({ limit: String(state.stockLimit), offset: String(state.stockOffset) });
  if (q) params.set("q", q);
  try {
    const rows = await api(`/api/v1/stocks?${params}`);
    state.stockLastCount = rows.length;
    renderStockPagination();
    if (!rows.length) {
      tbody.innerHTML = `<tr><td colspan="6">没有匹配结果</td></tr>`;
      cards.innerHTML = `<div class="mobile-card">没有匹配结果</div>`;
      return;
    }
    tbody.innerHTML = rows
      .map(
        (row) => `
          <tr>
            <td>${row.ts_code}</td>
            <td>${row.name}</td>
            <td>${row.area || "-"}</td>
            <td>${row.industry || "-"}</td>
            <td>${row.market || "-"}</td>
            <td>
              <div class="row-actions">
                <button class="small" data-analysis-code="${escapeHtml(row.ts_code)}" data-analysis-target="side-panel">分析</button>
                <button class="small ghost" data-add-watchlist="${row.ts_code}">自选</button>
              </div>
            </td>
          </tr>
        `,
      )
      .join("");
    cards.innerHTML = rows.map(stockCard).join("");
    bindAnalysisButtons(tbody);
    Array.from(tbody.querySelectorAll("[data-add-watchlist]")).forEach((button) => {
      button.addEventListener("click", () => addWatchlistByCode(button.dataset.addWatchlist));
    });
    bindMobileCardActions(cards);
  } catch (error) {
    state.stockLastCount = 0;
    renderStockPagination();
    if (isPaywallMessage(error.message)) {
      tbody.innerHTML = `<tr><td colspan="6"><button class="locked-inline" type="button" data-paywall>${escapeHtml(error.message)}</button></td></tr>`;
      cards.innerHTML = paywallCard(error.message);
      bindPaywallActions(tbody);
      bindPaywallActions(cards);
      return;
    }
    tbody.innerHTML = `<tr><td colspan="6">${escapeHtml(error.message)}</td></tr>`;
    cards.innerHTML = `<div class="mobile-card error-text">${escapeHtml(error.message)}</div>`;
  }
}

function renderStockPagination() {
  const page = Math.floor(state.stockOffset / state.stockLimit) + 1;
  const canPrev = state.stockOffset > 0;
  const canNext = state.stockLastCount >= state.stockLimit;
  const html = `
    <div class="pagination-controls">
      <label>每页
        <select class="stock-page-size">
          ${[10, 20, 50].map((value) => `<option value="${value}" ${state.stockLimit === value ? "selected" : ""}>${value}</option>`).join("")}
        </select>
      </label>
      <span>第 ${page} 页</span>
      <button class="small ghost stock-prev" type="button" ${canPrev ? "" : "disabled"}>上一页</button>
      <button class="small ghost stock-next" type="button" ${canNext ? "" : "disabled"}>下一页</button>
    </div>
  `;
  ["#stocks-pagination-top", "#stocks-pagination-bottom"].forEach((selector) => {
    const box = $(selector);
    if (!box) return;
    box.innerHTML = html;
    bindStockPagination(box);
  });
}

function bindStockPagination(container) {
  Array.from(container.querySelectorAll(".stock-page-size")).forEach((select) => {
    select.addEventListener("change", () => {
      state.stockLimit = Number(select.value);
      state.stockOffset = 0;
      localStorage.setItem("stock_page_limit", String(state.stockLimit));
      loadStocks();
    });
  });
  container.querySelector(".stock-prev")?.addEventListener("click", () => {
    state.stockOffset = Math.max(0, state.stockOffset - state.stockLimit);
    loadStocks();
  });
  container.querySelector(".stock-next")?.addEventListener("click", () => {
    state.stockOffset += state.stockLimit;
    loadStocks();
  });
}

async function loadWatchlistCount() {
  try {
    const rows = await api("/api/v1/watchlist");
    $("#metric-watchlist").textContent = rows.length;
  } catch {
    $("#metric-watchlist").textContent = "-";
  }
}

async function submitWatchlist(event) {
  event.preventDefault();
  const form = new FormData(event.currentTarget);
  hideWatchlistSuggestions();
  await addWatchlistByCode(form.get("ts_code"), form.get("note"));
  event.currentTarget.reset();
}

function scheduleWatchlistSuggestions() {
  clearTimeout(state.suggestTimer);
  state.suggestTimer = setTimeout(loadWatchlistSuggestions, 220);
}

async function loadWatchlistSuggestions() {
  const input = $("#watchlist-code");
  const keyword = input.value.trim();
  if (!keyword) {
    hideWatchlistSuggestions();
    return;
  }

  const box = $("#watchlist-suggestions");
  box.innerHTML = `<div class="suggestion-empty">检索中</div>`;
  box.classList.remove("hidden");

  const params = new URLSearchParams({ q: keyword, limit: "8", offset: "0" });
  try {
    const rows = await api(`/api/v1/stocks?${params}`);
    if (input.value.trim() !== keyword) return;
    renderWatchlistSuggestions(rows);
  } catch (error) {
    box.innerHTML = `<div class="suggestion-empty">${escapeHtml(error.message)}</div>`;
  }
}

function renderWatchlistSuggestions(rows) {
  const box = $("#watchlist-suggestions");
  if (!rows.length) {
    box.innerHTML = `<div class="suggestion-empty">没有匹配股票</div>`;
    box.classList.remove("hidden");
    return;
  }

  box.innerHTML = rows
    .map(
      (row) => `
        <button type="button" class="suggestion-item" data-suggest-code="${escapeHtml(row.ts_code)}">
          <span>
            <strong>${escapeHtml(row.name)}</strong>
            <small>${escapeHtml(row.ts_code)} · ${escapeHtml(row.industry || row.market || "-")}</small>
          </span>
        </button>
      `,
    )
    .join("");
  Array.from(box.querySelectorAll("[data-suggest-code]")).forEach((button) => {
    button.addEventListener("mousedown", (event) => {
      event.preventDefault();
      $("#watchlist-code").value = button.dataset.suggestCode;
      hideWatchlistSuggestions();
      $("#watchlist-note").focus();
    });
  });
  box.classList.remove("hidden");
}

function hideWatchlistSuggestions() {
  $("#watchlist-suggestions").classList.add("hidden");
}

async function addWatchlistByCode(tsCode, note = "") {
  try {
    const row = await api("/api/v1/watchlist", {
      method: "POST",
      body: JSON.stringify({ ts_code: tsCode, note: note || null }),
    });
    toast(`${row.name} 已加入自选`);
    state.rankingsDirty = true;
    await loadWatchlistCount();
    if (state.route === "watchlist") {
      await loadRankings(true);
    }
  } catch (error) {
    toastError(error);
  }
}

async function removeWatchlist(tsCode) {
  try {
    await api(`/api/v1/watchlist/${encodeURIComponent(tsCode)}`, { method: "DELETE" });
    toast("已移除自选股");
    state.rankingsDirty = true;
    await loadWatchlistCount();
    if (state.route === "watchlist") {
      await loadRankings(true);
    }
  } catch (error) {
    toastError(error);
  }
}

async function loadRankings(force = true) {
  const tbody = $("#rankings-body");
  const cards = $("#rankings-cards");
  const metaBox = $("#rankings-meta");
  if (!force && tbody.innerHTML.trim()) return;
  tbody.innerHTML = `<tr><td colspan="10">正在读取本地行情快照</td></tr>`;
  cards.innerHTML = `<div class="mobile-card">正在读取本地行情快照</div>`;
  if (metaBox) metaBox.textContent = "正在读取排行日期信息...";
  try {
    const payload = await api("/api/v1/watchlist/rankings?limit=30");
    const rows = Array.isArray(payload) ? payload : payload.items || [];
    const meta = Array.isArray(payload) ? {} : payload.meta || {};
    renderRankingMeta(meta);
    if (!rows.length) {
      tbody.innerHTML = `<tr><td colspan="10">自选池为空，暂无排行。</td></tr>`;
      cards.innerHTML = `<div class="mobile-card">自选池为空，暂无排行。</div>`;
      return;
    }
    tbody.innerHTML = rows.map(rankingRow).join("");
    cards.innerHTML = rows.map(rankingCard).join("");
    bindAnalysisButtons(tbody);
    bindMobileCardActions(cards);
    state.rankingsDirty = false;
    if (force) toast("已刷新本地排行数据。");
  } catch (error) {
    if (metaBox) metaBox.textContent = "";
    const locked = isPaywallMessage(error.message);
    tbody.innerHTML = `<tr><td colspan="10">${escapeHtml(error.message)}</td></tr>`;
    cards.innerHTML = locked
      ? paywallCard(error.message, "输入充值码后可查看完整排行榜。")
      : `<div class="mobile-card error-text">${escapeHtml(error.message)}</div>`;
    bindPaywallActions(cards);
  }
}

function rankingRow(row) {
  return `
    <tr class="${row.needs_sync ? "pending-row" : ""}">
      <td>${escapeHtml(row.rank ?? "-")}</td>
      <td>${escapeHtml(row.ts_code)}</td>
      <td>${escapeHtml(row.name)}</td>
      <td>${formatTradeDate(row.trade_date)}</td>
      <td>${rankingScore(row)}</td>
      <td>${escapeHtml(row.rating || "-")}</td>
      <td>${rankingTagBadges(row)}</td>
      <td>${row.limit_up_days || 0}</td>
      <td class="wide-cell">${escapeHtml(rankingConclusion(row))}</td>
      <td>${rankingActions(row)}</td>
    </tr>
  `;
}

function rankingScore(row) {
  return row.score === null || row.score === undefined ? "<span class=\"muted\">-</span>" : `<strong>${row.score}</strong>`;
}

function rankingConclusion(row) {
  return String(row.observation_conclusion || (row.needs_sync ? "数据不足，先同步" : row.suggestion || "继续观察")).slice(0, 24);
}

function rankingTagBadges(row) {
  const tags = Array.isArray(row.observation_tags) && row.observation_tags.length
    ? row.observation_tags
    : [row.volume_price_label, row.risk_health_score >= 75 ? "风险低" : ""].filter(Boolean);
  return `<div class="ranking-tags">${tags.slice(0, 3).map((tag) => `<span class="badge">${escapeHtml(tag)}</span>`).join("")}</div>`;
}

function rankingActions(row) {
  const code = escapeHtml(row.ts_code);
  return `
    <div class="row-actions">
      <button class="small" data-analysis-code="${code}" data-analysis-target="main-panel">分析</button>
    </div>
  `;
}

function formatTradeDate(value) {
  return value ? escapeHtml(String(value)) : "-";
}

function renderRankingMeta(meta = {}) {
  const box = $("#rankings-meta");
  if (!box) return;
  const rankingDate = meta.watchlist_ranking_date || meta.ranking_snapshot_date || "-";
  const dailyDate = meta.daily_bar_latest_date || "-";
  box.innerHTML = `
    <span>自选排行日期：${escapeHtml(rankingDate)}</span>
    <span>全库个股行情最新日期：${escapeHtml(dailyDate)}</span>
    <span>本地快照：${meta.is_local_snapshot ? "是" : "否"}</span>
    <span>非实时数据：${meta.is_realtime ? "否" : "是"}</span>
    ${meta.warning ? `<strong>${escapeHtml(meta.warning)}</strong>` : ""}
  `;
  box.classList.toggle("warning", Boolean(meta.warning));
}

function isPaywallMessage(message = "") {
  const text = String(message);
  return text.includes("会员解锁") || text.includes("充值码") || text.includes("会员权限") || text.includes("完整功能会员");
}

function paywallCard(message, detail = "输入充值码后可解锁完整模型评分、短线情绪观察、风险排雷和排行榜。") {
  return `
    <button class="locked-card" type="button" data-paywall>
      <strong>${escapeHtml(message || "完整功能会员解锁。")}</strong>
      <span>${escapeHtml(detail)}</span>
    </button>
  `;
}

async function syncWatchlist(triggerButton = null) {
  const button = triggerButton?.currentTarget || triggerButton || null;
  const defaultLabel = button?.dataset.defaultLabel || button?.textContent || "更新自选数据";
  if (button) {
    button.disabled = true;
    button.textContent = "更新中...";
  }
  try {
    const data = await api("/api/v1/watchlist/sync", { method: "POST" });
    toast(data.message || `已更新当前自选池 ${data.stocks} 只股票。`);
    state.rankingsDirty = true;
    if (state.route === "watchlist") await loadRankings(true);
    if (state.user?.is_admin) await loadAdminSyncCenter();
  } catch (error) {
    toastError(error);
  } finally {
    if (button) {
      button.disabled = false;
      button.textContent = defaultLabel;
    }
  }
}

async function syncAnalysisData(tsCode, options = {}) {
  if (typeof options === "string") options = { panelSelector: options };
  tsCode = normalizeTsCodeForAnalysis(tsCode);
  const panelSelector = options.panelSelector || targetToPanelSelector(options.target);
  const panel = $(panelSelector);
  if (panel) {
    panel.innerHTML = `
      <div class="sheet-handle"></div>
      <h2>个股分析</h2>
      <p class="muted">正在更新 ${escapeHtml(tsCode)} 的日线与财务指标...</p>
    `;
    openAnalysisSheet(panel);
  }
  try {
    const data = await api(`/api/v1/analysis/${encodeURIComponent(tsCode)}/sync`, { method: "POST" });
    toast(data.message || "当前股票数据更新完成");
    if (data.synced) {
      await analyzeStock(tsCode, options);
      if (options.reloadRankings) await loadRankings(true);
      return;
    }
    await analyzeStock(tsCode, {
      ...options,
      warning: "该股票历史行情同步失败，当前展示本地已有历史数据分析结果。",
    });
    if (options.reloadRankings) await loadRankings(true);
  } catch (error) {
    toast("该股票历史行情同步失败，当前展示本地已有历史数据分析结果。", true);
    await analyzeStock(tsCode, {
      ...options,
      warning: "该股票历史行情同步失败，当前展示本地已有历史数据分析结果。",
    });
    if (options.reloadRankings) await loadRankings(true);
  }
}

async function analyzeStock(tsCode, options = {}) {
  if (typeof options === "string") options = { panelSelector: options };
  tsCode = normalizeTsCodeForAnalysis(tsCode);
  const panelSelector = options.panelSelector || targetToPanelSelector(options.target);
  const panel = $(panelSelector);
  if (!panel) return;
  const target = options.target || panelTargetFromSelector(panelSelector);
  collapseStockResultsAfterAnalysis(target);
  panel.innerHTML = `
    <div class="sheet-handle"></div>
    <h2>个股分析</h2>
    <p class="muted">分析中...</p>
  `;
  openAnalysisSheet(panel);
  if (shouldScrollAnalysis(target)) {
    panel.scrollIntoView({ block: "nearest", behavior: "smooth" });
  }
  try {
    const result = await api(`/api/v1/analysis/${encodeURIComponent(tsCode)}`);
    if (result.locked) {
      panel.classList.add("has-analysis");
      panel.innerHTML = renderLockedAnalysis(result, options.warning);
      bindPaywallActions(panel);
      return;
    }
    panel.classList.add("has-analysis");
    panel.innerHTML = renderMemberAnalysis(result, options.warning);
  } catch (error) {
    const canSync = error.message.includes("日线数据不足");
    panel.innerHTML = `
      <div class="sheet-handle"></div>
      <h2>个股分析</h2>
      <p class="error-text">${error.message}</p>
      ${
        canSync
          ? `<p class="muted">这说明数据库里还没有这只股票足够的历史行情。可以同步当前股票日线数据，完成后系统会自动重新分析。</p>
             <button class="small" data-sync-analysis="${escapeHtml(tsCode)}">同步该股票日线数据</button>`
          : ""
      }
    `;
    bindAnalysisSyncActions(panel, options);
  }
}

function bindAnalysisSyncActions(container, options = {}) {
  Array.from(container.querySelectorAll("[data-sync-analysis]")).forEach((button) => {
    button.addEventListener("click", () => syncAnalysisData(button.dataset.syncAnalysis, options));
  });
}

function openAnalysisSheet(panel) {
  panel.classList.add("open");
  $("#sheet-backdrop").classList.toggle("hidden", !window.matchMedia("(max-width: 699px)").matches);
}

function closeAnalysisSheet() {
  $$(".analysis-panel").forEach((panel) => panel.classList.remove("open"));
  $("#sheet-backdrop").classList.add("hidden");
}

function collapseStockResultsAfterAnalysis(target) {
  if (target !== "side-panel") return;
  const results = $(".stock-results-panel");
  if (results) results.classList.add("compact-after-analysis");
}

function targetToPanelSelector(target) {
  if (target === "main-panel") return "#watchlist-analysis-panel";
  return "#analysis-panel";
}

function panelTargetFromSelector(panelSelector) {
  return panelSelector === "#watchlist-analysis-panel" ? "main-panel" : "side-panel";
}

function shouldScrollAnalysis(target) {
  return target !== "side-panel" || window.matchMedia("(max-width: 699px)").matches;
}

function normalizeTsCodeForAnalysis(value) {
  const raw = String(value || "").trim().toUpperCase();
  if (/^\d{6}\.(SH|SZ|BJ)$/.test(raw)) return raw;
  const digits = raw.replace(/\D/g, "").padStart(6, "0").slice(-6);
  if (!digits) return raw;
  if (/^(60|68)/.test(digits)) return `${digits}.SH`;
  if (/^(00|30)/.test(digits)) return `${digits}.SZ`;
  if (/^(43|83|87|92)/.test(digits)) return `${digits}.BJ`;
  return digits;
}

function openPaywall() {
  $("#paywall-drawer").classList.remove("hidden");
  $("#sheet-backdrop").classList.remove("hidden");
}

function closePaywall() {
  $("#paywall-drawer").classList.add("hidden");
  const anyAnalysisOpen = $$(".analysis-panel").some((panel) => panel.classList.contains("open"));
  if (!anyAnalysisOpen) {
    $("#sheet-backdrop").classList.add("hidden");
  }
}

function renderLockedAnalysis(result, warning = "") {
  const locks = result.locked_messages || {};
  const summary = result.technical_summary || {};
  const dates = analysisDateInfo(result);
  return `
    <div class="sheet-handle"></div>
    ${warningBanner(warning)}
    ${analysisDateWarning(dates)}
    <div class="analysis-head">
      <div>
        <h2>${escapeHtml(result.name)}</h2>
        <p>${escapeHtml(result.ts_code)} · ${escapeHtml(result.industry || "-")} · 个股行情日期 ${dates.individual}</p>
        ${dates.ranking ? `<p class="muted">排行快照日期 ${dates.ranking}</p>` : ""}
      </div>
      <span class="badge">会员解锁</span>
    </div>
    <section class="panel-soft">
      <h3>基础风险摘要</h3>
      <ul class="explain">
        ${(result.risk_summary || []).map((item) => `<li>${escapeHtml(item)}</li>`).join("")}
      </ul>
    </section>
    <section class="panel-soft">
      <h3>基础指标摘要</h3>
      ${renderFreeTechnicalSummary(summary)}
      <p class="muted">${escapeHtml(summary.message || "完整关键指标依据会员解锁。")}</p>
    </section>
    ${renderAnalysisExplanation(result.basic_explanation, true)}
    <button class="locked-card" type="button" data-paywall>
      <strong>${escapeHtml(locks.score || "模型评分已生成，会员解锁。")}</strong>
      <span>精准综合评分与评分详情会员可见。</span>
    </button>
    <button class="locked-card" type="button" data-paywall>
      <strong>${escapeHtml(locks.short_emotion || "完整短线情绪观察会员解锁。")}</strong>
      <span>短线情绪标签、热度观察和解释会员可见。</span>
    </button>
    <button class="locked-card" type="button" data-paywall>
      <strong>${escapeHtml(locks.risk || "完整风险排雷会员解锁。")}</strong>
      <span>完整风险排雷与数据可信度详情会员可见。</span>
    </button>
    <button class="locked-card" type="button" data-paywall>
      <strong>${escapeHtml(locks.explanation || "完整解释文案会员解锁。")}</strong>
      <span>模型解释仅作为数据观察。</span>
    </button>
    <button class="locked-card" type="button" data-paywall>
      <strong>${escapeHtml(locks.technical_evidence || "关键指标依据会员解锁。")}</strong>
      <span>MA、RSI、成交量、成交额、换手率等指标依据会员可见。</span>
    </button>
    <p class="disclaimer">${escapeHtml(result.compliance_notice || "本平台仅提供数据展示、指标计算和研究辅助服务，不构成任何证券投资建议。")}</p>
  `;
}

function renderMemberAnalysis(result, warning = "") {
  const dates = analysisDateInfo(result);
  const sampleSize = result.stock?.sample_size ?? result.data_points ?? "-";
  const financialDate = result.latest_financial_end_date || result.davis_data_status?.latest_financial_end_date || "-";
  return `
    <div class="sheet-handle"></div>
    ${warningBanner(warning)}
    ${analysisDateWarning(dates)}
    ${(result.data_warnings || []).filter((item) => !String(item).includes("排行快照日期与个股行情日期不一致")).map((item) => warningBanner(item)).join("")}
    <header class="analysis-hero">
      <div>
        <h2>${escapeHtml(result.name)} <span>${escapeHtml(result.ts_code)}</span></h2>
        <p>${escapeHtml(result.industry || "-")} · 行情日期 ${dates.individual} · 收盘 ${result.close} · 最近财报期 ${escapeHtml(financialDate)}</p>
        ${dates.ranking ? `<p class="muted">排行快照日期 ${dates.ranking}</p>` : ""}
      </div>
    </header>
    <div class="primary-conclusion">
      <span>一句话结论</span>
      <strong>${escapeHtml(result.explanation?.headline || result.observation_conclusion || result.suggestion)}</strong>
    </div>
    <div class="analysis-core primary-cards">
      <div><span>综合评分 / 观察</span><strong>${result.score ?? "-"} · ${escapeHtml(result.comprehensive_observation_level || result.rating)}</strong></div>
      <div><span>量价状态</span><strong>${escapeHtml(result.volume_price_label || "-")}</strong></div>
      <div><span>戴维斯观察</span><strong>${escapeHtml(result.davis_label || "暂无明显戴维斯信号")}</strong><small>${escapeHtml(result.davis_version || "量价趋势观察")}</small></div>
      <div><span>风险健康</span><strong>${result.risk_health_score ?? result.risk_score}</strong></div>
    </div>
    ${renderAnalysisExplanation(result.explanation)}
    ${volumePriceLogicBlock()}
    ${scoreMethodologyBlock(result)}
    ${renderDavisDataStatus(result)}
    <div class="analysis-layout">
      <main class="analysis-main">
        ${renderTechnicalEvidence(result.technical_evidence)}
        <details class="evidence-details">
          <summary>查看免责声明</summary>
          <p class="disclaimer">${escapeHtml(result.disclaimer)}</p>
        </details>
      </main>
      <aside class="analysis-summary">
        <details class="evidence-details">
          <summary>查看数据范围与状态</summary>
          <dl class="indicators">
            <div><dt>个股行情日期</dt><dd>${dates.individual}</dd></div>
            <div><dt>排行快照日期</dt><dd>${dates.ranking || "-"}</dd></div>
            <div><dt>样本数量</dt><dd>${sampleSize}</dd></div>
            <div><dt>同步状态</dt><dd>${warning ? "同步失败，本地分析" : "本地数据分析"}</dd></div>
          </dl>
          ${tagSection("数据范围标签", result.data_tags)}
        </details>
      </aside>
    </div>
  `;
}

function scoreMethodologyBlock(result = {}) {
  const riskHealth = result.risk_health_score ?? result.risk_score ?? "-";
  const riskPenalty = Number.isFinite(Number(riskHealth)) ? Math.max(0, 100 - Number(riskHealth)) : "-";
  return `
    <details class="score-method-details">
      <summary>评分构成说明</summary>
      <div class="score-method-grid">
        <div><span>满分</span><strong>100</strong><small>分数越高表示当前历史行情结构越接近模型观察条件。</small></div>
        <div><span>核心构成</span><strong>量价、戴维斯、风险与数据状态</strong><small>系统综合多类历史数据生成观察，不展示完整权重与精确阈值。</small></div>
        <div><span>风险处理</span><strong>风险健康 ${escapeHtml(riskHealth)}</strong><small>风险健康不是风险加分，健康度低会形成扣分和观察等级降级；当前折算风险扣分约 ${escapeHtml(riskPenalty)}。</small></div>
        <div><span>数据完整度</span><strong>技术 ${escapeHtml(result.technical_data_completeness ?? result.data_confidence_score ?? "-")} / 基本面 ${escapeHtml(result.fundamental_data_completeness ?? "-")}</strong><small>技术完整度影响综合观察；基本面完整度用于说明戴维斯观察的数据范围。</small></div>
      </div>
      <p>综合观察不是操作信号。短线情绪强只表示历史行情和可计算指标出现活跃特征，风险健康低或数据可信度低时会优先降级。</p>
    </details>
  `;
}

function volumePriceLogicBlock() {
  return `
    <details class="score-method-details volume-logic-details">
      <summary>量价计算逻辑说明</summary>
      <p>系统综合观察趋势位置、价格变化、成交量确认、成交活跃度、K 线分歧和风险行为，生成量价状态。</p>
      <div class="logic-dimensions">
        <span>趋势位置：MA20、MA60 与近 20 日高点</span>
        <span>价格变化：近 5 日与近 20 日表现</span>
        <span>成交量确认：相对近期均量的放量或缩量</span>
        <span>成交活跃度：成交额、换手率与流动性</span>
        <span>K 线分歧：上影线、冲高回落、放量推进不足</span>
        <span>风险行为：涨跌停、触板回落与短期过热</span>
      </div>
      <p class="muted">页面展示观察维度和当前依据，不展示完整算法公式、全部权重或所有精确阈值。</p>
    </details>
  `;
}

function renderDavisDataStatus(result = {}) {
  const status = result.davis_data_status || result.explanation?.data_explanation?.davis_data_status || {};
  return `
    <details class="score-method-details">
      <summary>查看数据完整度与戴维斯版本</summary>
      <div class="score-method-grid">
        <div><span>估值数据</span><strong>${escapeHtml(status.valuation || "未接入")}</strong></div>
        <div><span>财务成长数据</span><strong>${escapeHtml(status.financial_growth || "暂无记录")}</strong></div>
        <div><span>市场趋势数据</span><strong>${escapeHtml(status.market_trend || "不足")}</strong></div>
        <div><span>最近财报期</span><strong>${escapeHtml(status.latest_financial_end_date || "-")}</strong></div>
        <div><span>当前观察版本</span><strong>${escapeHtml(status.observation_version || result.davis_version || "数据不足")}</strong></div>
        <div><span>基本面数据完整度</span><strong>${escapeHtml(result.fundamental_data_completeness ?? "-")}</strong></div>
      </div>
    </details>
  `;
}

function renderAnalysisExplanation(explanation = {}, compact = false) {
  if (!explanation?.headline) return "";
  const volumePrice = explanation.volume_price_explanation || {};
  const davis = explanation.davis_explanation || {};
  const risk = explanation.risk_explanation || {};
  const keyReasons = explanation.key_reasons || [];
  const watchPoints = explanation.watch_points || [];
  return `
    <section class="why-result ${compact ? "compact" : ""}">
      <div class="why-result-head"><strong>为什么是这个结果？</strong></div>
      ${
        compact
          ? `
            ${explanationCard("量价状态", volumePrice.label, volumePrice.summary)}
          `
          : `
            ${explanationCard("量价状态", volumePrice.label, volumePrice.summary)}
            ${reasonList("关键原因", keyReasons, "key")}
            <details class="evidence-details explanation-details">
              <summary>展开查看戴维斯与风险解释</summary>
              <div class="why-grid">
                ${explanationCard("戴维斯观察", davis.label, davis.summary, davis.evidence)}
                ${explanationCard("风险解释", risk.risk_level, risk.summary, risk.risk_tags)}
              </div>
            </details>
          `
      }
      ${reasonList("后续观察点", watchPoints.slice(0, 2), "watch")}
    </section>
  `;
}

function explanationCard(title, label, summary, evidence = []) {
  return `
    <article class="why-card">
      <div><span>${escapeHtml(title)}</span><strong>${escapeHtml(label || "数据不足")}</strong></div>
      <p>${escapeHtml(summary || "数据不足")}</p>
      ${Array.isArray(evidence) && evidence.length ? `<ul>${evidence.slice(0, 3).map((item) => `<li>${escapeHtml(item)}</li>`).join("")}</ul>` : ""}
    </article>
  `;
}

function reasonList(title, items = [], tone = "") {
  if (!Array.isArray(items) || !items.length) return "";
  return `
    <div class="reason-list ${tone}">
      <strong>${escapeHtml(title)}</strong>
      <ul>${items.map((item) => `<li>${escapeHtml(item)}</li>`).join("")}</ul>
    </div>
  `;
}

function warningBanner(message) {
  if (!message) return "";
  return `<div class="analysis-warning">${escapeHtml(message)}</div>`;
}

function analysisDateInfo(result) {
  const dataDates = result.data_dates || {};
  const stock = result.stock || {};
  return {
    individual: dataDates.individual_latest_trade_date || stock.latest_trade_date || result.trade_date || result.latest_data_date || "-",
    ranking: dataDates.ranking_snapshot_trade_date || null,
    source: dataDates.source_latest_trade_date || null,
  };
}

function analysisDateWarning(dates) {
  if (!dates.ranking || !dates.individual || dates.ranking === dates.individual) return "";
  return warningBanner("排行快照日期与个股行情日期不一致，当前分析以个股行情日期为准。");
}

function tagSection(title, tags) {
  if (!Array.isArray(tags) || !tags.length) return "";
  return `
    <div class="tag-section">
      <span>${escapeHtml(title)}</span>
      <div>${tags.map((tag) => `<span class="badge">${escapeHtml(tag)}</span>`).join("")}</div>
    </div>
  `;
}

function renderFreeTechnicalSummary(summary = {}) {
  const trendRows = [
    ["MA20 位置", summary.ma20_position || "数据不足"],
    ["MA60 位置", summary.ma60_position || "数据不足"],
    ["近20日涨跌幅", evidencePercent(summary.pct_20d)],
  ];
  const momentumRows = [
    ["RSI14", valueOrInsufficient(summary.rsi14)],
    ["说明", "仅展示历史动量特征，不作为买卖信号"],
  ];
  const activityRows = [
    ["20日量比", evidenceRatio(summary.volume_ratio_20)],
    ["成交额", valueOrInsufficient(summary.latest_amount)],
    ["换手率", summary.turnover_rate === null || summary.turnover_rate === undefined ? "数据不足" : `${summary.turnover_rate}%`],
  ];
  const limitRows = [
    ["连板高度", summary.limit_up_days ?? "数据不足"],
    ["近5日次数", summary.limit_up_count_5 ?? "数据不足"],
    ["近10日次数", summary.limit_up_count_10 ?? "数据不足"],
  ];
  return `
    <div class="evidence-summary-grid">
      ${summaryCard("趋势状态", summary.trend_state || "数据不足", trendRows)}
      ${summaryCard("动量状态", summary.rsi_state || "数据不足", momentumRows)}
      ${summaryCard("量能状态", summary.activity_label || "数据不足", activityRows)}
      ${summaryCard("涨停行为", summary.limit_status || "数据不足", limitRows)}
    </div>
    <button class="locked-card" type="button" data-paywall>
      <strong>完整关键指标依据会员解锁。</strong>
      <span>展开完整 MA、RSI、成交量、成交额、换手率和涨停行为指标。</span>
    </button>
  `;
}

function renderTechnicalEvidence(evidence) {
  if (!evidence) return "";
  const trend = evidence.trend || {};
  const momentum = evidence.momentum || {};
  const activity = evidence.activity || {};
  const volumePrice = evidence.volume_price || {};
  const davis = evidence.davis || {};
  const limit = evidence.limit_behavior || {};
  const trendState = trendStateLabel(trend);
  const limitState = limitStateLabel(limit);
  return `
    <section class="evidence-section">
      <details class="evidence-details evidence-all-details">
      <summary>展开查看完整指标</summary>
      <h3>完整技术指标</h3>
      <div class="evidence-summary-grid">
        ${summaryCard("量价状态", volumePrice.label || "数据不足", [
          ["量价确认分", valueOrInsufficient(volumePrice.score)],
          ["20日量比", evidenceRatio(activity.volume_ratio_20)],
        ])}
        ${summaryCard("趋势状态", trendState, [
          ["MA20 位置", evidencePercent(trend.close_vs_ma20)],
          ["MA60 位置", evidencePercent(trend.close_vs_ma60)],
          ["近20日涨跌幅", evidencePercent(trend.pct_20d)],
        ])}
        ${summaryCard("动量状态", momentum.rsi_state || "数据不足", [
          ["RSI14", valueOrInsufficient(momentum.rsi14)],
          ["说明", "仅展示历史动量特征，不作为操作信号"],
        ])}
        ${summaryCard("量能状态", activity.activity_label || "数据不足", [
          ["20日量比", evidenceRatio(activity.volume_ratio_20)],
          ["成交额", valueOrInsufficient(activity.latest_amount)],
          ["换手率", activity.turnover_rate === null || activity.turnover_rate === undefined ? "数据不足" : `${activity.turnover_rate}%`],
        ])}
        ${summaryCard("戴维斯观察", davis.label || "暂无明显戴维斯信号", [
          ["观察分", valueOrInsufficient(davis.score)],
          ["说明", davis.summary || "估值、业绩与市场趋势暂未形成一致方向。"],
        ])}
      </div>
      <div class="evidence-key-list">
        <article>
          <strong>趋势关键依据</strong>
          <p>MA20：${valueOrInsufficient(trend.ma20)}；前20日高点：${valueOrInsufficient(trend.prior_20d_high)}；是否突破：${yesNoOrInsufficient(trend.break_20d_high)}</p>
          <small>突破高点按前 20 个交易日最高价判断，不等同于站上 MA20。</small>
        </article>
        <article>
          <strong>动量关键依据</strong>
          <p>RSI6：${valueOrInsufficient(momentum.rsi6)}；RSI14：${valueOrInsufficient(momentum.rsi14)}；状态：${escapeHtml(momentum.rsi_state || "数据不足")}</p>
        </article>
        <article>
          <strong>量能关键依据</strong>
          <p>5日均量：${valueOrInsufficient(activity.volume_ma5)}；20日均量：${valueOrInsufficient(activity.volume_ma20)}；量能状态：${escapeHtml(activity.activity_label || "数据不足")}</p>
        </article>
        <article>
          <strong>情绪行为依据</strong>
          <p>涨停状态：${limitState}；连板高度：${limit.limit_up_days ?? 0}；规则说明：${escapeHtml(limit.limit_rule || "数据不足")}</p>
        </article>
      </div>
      <div class="evidence-grid">
          <article>
            <strong>趋势类指标</strong>
            <dl class="indicators">
              <div><dt>MA5</dt><dd>${valueOrInsufficient(trend.ma5)}</dd></div>
              <div><dt>MA10</dt><dd>${valueOrInsufficient(trend.ma10)}</dd></div>
              <div><dt>MA20</dt><dd>${valueOrInsufficient(trend.ma20)}</dd></div>
              <div><dt>MA60</dt><dd>${valueOrInsufficient(trend.ma60)}</dd></div>
              <div><dt>MA120</dt><dd>${valueOrInsufficient(trend.ma120)}</dd></div>
              <div><dt>MA250</dt><dd>${valueOrInsufficient(trend.ma250)}</dd></div>
              <div><dt>相对 MA20</dt><dd>${evidencePercent(trend.close_vs_ma20)}</dd></div>
              <div><dt>相对 MA60</dt><dd>${evidencePercent(trend.close_vs_ma60)}</dd></div>
              <div><dt>近 5 日涨跌幅</dt><dd>${evidencePercent(trend.pct_5d)}</dd></div>
              <div><dt>近 20 日涨跌幅</dt><dd>${evidencePercent(trend.pct_20d)}</dd></div>
              <div><dt>前 20 日高点</dt><dd>${valueOrInsufficient(trend.prior_20d_high)}</dd></div>
              <div><dt>突破近 20 日高点</dt><dd>${yesNoOrInsufficient(trend.break_20d_high)}</dd></div>
              <div><dt>跌破 MA20</dt><dd>${yesNoOrInsufficient(trend.below_ma20)}</dd></div>
            </dl>
          </article>
          <article>
            <strong>动量类指标</strong>
            <dl class="indicators">
              <div><dt>RSI6</dt><dd>${valueOrInsufficient(momentum.rsi6)}</dd></div>
              <div><dt>RSI14</dt><dd>${valueOrInsufficient(momentum.rsi14)}</dd></div>
              <div><dt>RSI 状态</dt><dd>${escapeHtml(momentum.rsi_state || "数据不足")}</dd></div>
            </dl>
          </article>
          <article>
            <strong>成交活跃类指标</strong>
            <dl class="indicators">
              <div><dt>最新成交量</dt><dd>${valueOrInsufficient(activity.latest_volume)}</dd></div>
              <div><dt>最新成交额</dt><dd>${valueOrInsufficient(activity.latest_amount)}</dd></div>
              <div><dt>5 日均量</dt><dd>${valueOrInsufficient(activity.volume_ma5)}</dd></div>
              <div><dt>20 日均量</dt><dd>${valueOrInsufficient(activity.volume_ma20)}</dd></div>
              <div><dt>20 日量比</dt><dd>${evidenceRatio(activity.volume_ratio_20)}</dd></div>
              <div><dt>5 日量比</dt><dd>${evidenceRatio(activity.volume_ratio_5d)}</dd></div>
              <div><dt>换手率</dt><dd>${activity.turnover_rate === null || activity.turnover_rate === undefined ? "数据不足" : `${activity.turnover_rate}%`}</dd></div>
              <div><dt>上影线比例</dt><dd>${evidencePercent(activity.upper_shadow_ratio)}</dd></div>
              <div><dt>放量但推进不足</dt><dd>${yesNoOrInsufficient(activity.high_volume_no_progress)}</dd></div>
              <div><dt>活跃标签</dt><dd>${escapeHtml(activity.activity_label || "数据不足")}</dd></div>
            </dl>
          </article>
          <article>
            <strong>涨停行为指标</strong>
            <dl class="indicators">
              <div><dt>是否涨停</dt><dd>${yesNoOrInsufficient(limit.close_limit_up)}</dd></div>
              <div><dt>是否跌停</dt><dd>${yesNoOrInsufficient(limit.is_limit_down)}</dd></div>
              <div><dt>是否一字涨停</dt><dd>${yesNoOrInsufficient(limit.one_word_limit_up)}</dd></div>
              <div><dt>连板高度</dt><dd>${limit.limit_up_days ?? 0}</dd></div>
              <div><dt>近 5 日涨停次数</dt><dd>${limit.limit_up_count_5 ?? 0}</dd></div>
              <div><dt>近 10 日涨停次数</dt><dd>${limit.limit_up_count_10 ?? 0}</dd></div>
            </dl>
          </article>
      </div>
      <p class="disclaimer">${escapeHtml(evidence.notice || "以上指标仅用于展示历史行情特征和模型计算依据，不构成任何证券投资建议。")}</p>
      </details>
    </section>
  `;
}

function summaryCard(title, conclusion, rows) {
  return `
    <article class="evidence-card">
      <span>${escapeHtml(title)}</span>
      <strong>${escapeHtml(conclusion || "数据不足")}</strong>
      <dl>
        ${rows.map(([label, value]) => `<div><dt>${escapeHtml(label)}</dt><dd>${escapeHtml(value)}</dd></div>`).join("")}
      </dl>
    </article>
  `;
}

function trendStateLabel(trend) {
  const ma20 = toFiniteNumber(trend.close_vs_ma20);
  const ma60 = toFiniteNumber(trend.close_vs_ma60);
  const pct20 = toFiniteNumber(trend.pct_20d);
  if (ma20 === null || ma60 === null || pct20 === null) return "数据不足";
  if (trend.below_ma20 || ma20 < -0.02 || pct20 < -0.05) return "偏弱";
  if (ma20 > 0 && ma60 > 0 && pct20 > 0) return "偏强";
  return "中性";
}

function limitStateLabel(limit) {
  if (limit.one_word_limit_up) return "一字涨停";
  if (limit.close_limit_up) return "涨停";
  if (limit.is_limit_down) return "跌停";
  return "无涨停";
}

function yesNoOrInsufficient(value) {
  if (value === null || value === undefined) return "数据不足";
  return value ? "是" : "否";
}

function valueOrInsufficient(value) {
  if (value === null || value === undefined || Number.isNaN(Number(value))) return "数据不足";
  return value;
}

function evidencePercent(value) {
  if (value === null || value === undefined || Number.isNaN(Number(value))) return "数据不足";
  return percent(value);
}

function evidenceRatio(value) {
  if (value === null || value === undefined || Number.isNaN(Number(value))) return "数据不足";
  return ratio(value);
}

function toFiniteNumber(value) {
  const number = Number(value);
  return Number.isFinite(number) ? number : null;
}

function stockCard(row) {
  return `
    <article class="mobile-card">
      <div class="card-main">
        <div>
          <strong>${escapeHtml(row.name)}</strong>
          <span>${escapeHtml(row.ts_code)} · ${escapeHtml(row.industry || row.market || "-")}</span>
        </div>
      </div>
      <div class="card-actions">
        <button class="small" data-analysis-code="${escapeHtml(row.ts_code)}" data-analysis-target="side-panel">分析</button>
        <button class="small ghost" data-add-watchlist="${escapeHtml(row.ts_code)}">自选</button>
      </div>
    </article>
  `;
}

function rankingCard(row) {
  const status = limitStatus(row);
  const directionClass = row.is_limit_down ? "down" : row.score >= 50 ? "up" : "";
  return `
    <article class="mobile-card ${row.needs_sync ? "pending-row" : ""}">
      <div class="card-main">
        <div>
          <strong>${escapeHtml(row.name)}</strong>
          <span>${escapeHtml(row.ts_code)} · 第 ${row.rank} 名 · 行情日期 ${formatTradeDate(row.trade_date)}</span>
        </div>
        <div class="card-score ${directionClass}">
          <strong>${row.score ?? "-"}</strong>
          <span>${escapeHtml(row.needs_sync ? "待同步" : status)} · ${row.limit_up_days || 0}板</span>
        </div>
      </div>
      <p>${escapeHtml(rankingConclusion(row))}</p>
      ${rankingTagBadges(row)}
      <div class="card-actions">
        <button class="small" data-analysis-code="${escapeHtml(row.ts_code)}" data-analysis-target="main-panel">分析</button>
      </div>
    </article>
  `;
}

function bindMobileCardActions(container) {
  bindAnalysisButtons(container);
  Array.from(container.querySelectorAll("[data-add-watchlist]")).forEach((button) => {
    button.addEventListener("click", () => addWatchlistByCode(button.dataset.addWatchlist));
  });
  Array.from(container.querySelectorAll("[data-remove-watchlist]")).forEach((button) => {
    button.addEventListener("click", () => removeWatchlist(button.dataset.removeWatchlist));
  });
}

function bindAnalysisButtons(container = document) {
  Array.from(container.querySelectorAll("[data-analysis-code]")).forEach((button) => {
    button.addEventListener("click", () => {
      const code = normalizeTsCodeForAnalysis(button.dataset.analysisCode);
      analyzeStock(code, {
        target: button.dataset.analysisTarget || panelTargetFromSelector(button.dataset.analysisPanel || "#analysis-panel"),
        panelSelector: button.dataset.analysisPanel,
      });
    });
  });
}

function bindPaywallActions(container = document) {
  Array.from(container.querySelectorAll("[data-paywall]")).forEach((button) => {
    button.addEventListener("click", openPaywall);
  });
}

function percent(value) {
  if (value === null || value === undefined) return "-";
  return `${(Number(value) * 100).toFixed(2)}%`;
}

function ratio(value) {
  if (value === null || value === undefined) return "-";
  return `${Number(value).toFixed(2)}x`;
}

function escapeHtml(value) {
  return String(value ?? "")
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;")
    .replaceAll("'", "&#039;");
}

function limitStatus(result) {
  if (result.is_limit_down) return "跌停";
  if (result.close_limit_up) return "涨停";
  return "无涨停";
}

async function logout() {
  if (state.token) {
    try {
      await api("/api/v1/auth/logout", { method: "POST" });
    } catch {
      // Token may already be invalidated by another login; local cleanup still matters.
    }
  }
  state.token = "";
  state.user = null;
  localStorage.removeItem("access_token");
  renderSession();
  toast("已退出");
}

function bindEvents() {
  $("#login-form").addEventListener("submit", submitLogin);
  $("#register-form").addEventListener("submit", submitRegister);
  $("#redeem-form").addEventListener("submit", submitRedeem);
  $("#account-redeem-form").addEventListener("submit", submitRedeem);
  $("#paywall-redeem-form").addEventListener("submit", submitRedeem);
  $("#create-codes-form").addEventListener("submit", submitCreateCodes);
  $("#copy-generated-codes").addEventListener("click", copyGeneratedCodes);
  $("#refresh-admin-codes").addEventListener("click", loadAdminCodes);
  $("#refresh-admin-users").addEventListener("click", loadAdminUsers);
  $("#watchlist-form").addEventListener("submit", submitWatchlist);
  $("#theme-toggle").addEventListener("click", toggleTheme);
  $("#sheet-backdrop").addEventListener("click", () => {
    closeAnalysisSheet();
    closePaywall();
  });
  $("#close-paywall").addEventListener("click", closePaywall);
  $("#watchlist-code").addEventListener("input", scheduleWatchlistSuggestions);
  $("#watchlist-code").addEventListener("focus", scheduleWatchlistSuggestions);
  $("#watchlist-code").addEventListener("blur", () => setTimeout(hideWatchlistSuggestions, 160));
  $("#sync-watchlist-data")?.addEventListener("click", syncWatchlist);
  $("#admin-sync-watchlist")?.addEventListener("click", syncWatchlist);
  $("#refresh-ranking-snapshot")?.addEventListener("click", refreshRankingSnapshot);
  $("#refresh-data-diagnostics")?.addEventListener("click", loadAdminSyncCenter);
  $("#refresh-rankings").addEventListener("click", () => loadRankings(true));
  $("#logout-button").addEventListener("click", logout);
  $("#search-stocks").addEventListener("click", () => loadStocks({ reset: true }));
  $("#stock-query").addEventListener("keydown", (event) => {
    if (event.key === "Enter") loadStocks({ reset: true });
  });
  $$("[data-route]").forEach((button) => {
    button.addEventListener("click", () => setRoute(button.dataset.route));
  });
  $$("[data-account-tab]").forEach((button) => {
    button.addEventListener("click", () => setAccountTab(button.dataset.accountTab));
  });
  bindPaywallActions();
}

function initRouteFromPath() {
  const path = window.location.pathname;
  if (path === "/dashboard") state.route = "dashboard";
  if (path === "/recharge") state.route = "recharge";
  if (path === "/admin") state.route = "local-admin";
}

initTheme();
initRouteFromPath();
bindEvents();
refreshMe();
