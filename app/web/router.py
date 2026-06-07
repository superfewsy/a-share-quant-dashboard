from __future__ import annotations

from pathlib import Path

from fastapi import APIRouter
from fastapi.responses import HTMLResponse, RedirectResponse


router = APIRouter()
WEB_ROOT = Path(__file__).resolve().parent


@router.get("/", include_in_schema=False)
def root() -> RedirectResponse:
    return RedirectResponse(url="/app")


@router.get("/app", response_class=HTMLResponse, include_in_schema=False)
def app_page() -> HTMLResponse:
    html = (WEB_ROOT / "static" / "index.html").read_text(encoding="utf-8")
    return HTMLResponse(html)


@router.get("/dashboard", response_class=HTMLResponse, include_in_schema=False)
@router.get("/recharge", response_class=HTMLResponse, include_in_schema=False)
@router.get("/admin", response_class=HTMLResponse, include_in_schema=False)
def app_alias_page() -> HTMLResponse:
    return app_page()


@router.get("/terms", response_class=HTMLResponse, include_in_schema=False)
def terms_page() -> HTMLResponse:
    return _legal_page("用户协议", "用户应遵守法律法规和平台规则，仅将本平台数据用于个人研究和参考。")


@router.get("/privacy", response_class=HTMLResponse, include_in_schema=False)
def privacy_page() -> HTMLResponse:
    return _legal_page("隐私政策", "平台仅在提供账号、会员、风控和服务支持所需范围内处理用户信息。")


@router.get("/disclaimer", response_class=HTMLResponse, include_in_schema=False)
def disclaimer_page() -> HTMLResponse:
    return _legal_page("免责声明", "本平台不提供证券投资咨询服务，所有评分、排名和指标仅供研究参考。")


@router.get("/risk-disclosure", response_class=HTMLResponse, include_in_schema=False)
def risk_page() -> HTMLResponse:
    return _legal_page(
        "金融交易风险提示",
        "证券市场存在风险，股票、基金、ETF 等金融产品价格可能因市场、政策、公司经营、宏观经济和流动性变化产生较大波动。用户应独立判断并自行承担投资风险。",
    )


@router.get("/data-sources", response_class=HTMLResponse, include_in_schema=False)
def data_sources_page() -> HTMLResponse:
    return _legal_page(
        "数据源能力说明",
        "当前版本稳定支持本地行情快照、日线行情、daily_basic 估值数据、最近报告期财务成长指标、股票基础信息、可推导涨停状态、连板高度、成交活跃、换手水平、MA 均线、RSI 和长期趋势等数据观察。触板、封板、开板次数、封单强度、盘口资金强度、尾盘资金异动和 Level-2 盘口特征需要盘中或盘口数据支持，当前版本暂不展示。",
    )


@router.get("/score-methodology", response_class=HTMLResponse, include_in_schema=False)
def score_methodology_page() -> HTMLResponse:
    return _legal_page(
        "评分机制说明",
        """
        <h2>量价观察维度</h2>
        <p>系统综合观察趋势位置、价格变化、成交量确认、成交活跃度、K 线分歧和风险行为，生成量价状态。</p>
        <ul>
          <li>趋势位置：价格与 MA20、MA60、近 20 日高点的关系。</li>
          <li>量能确认：上涨、修复或走弱时，成交量是否形成配合。</li>
          <li>活跃与分歧：成交额、换手率、上影线、冲高回落和放量推进不足。</li>
          <li>风险行为：涨跌停、触板回落、流动性与短期过热状态。</li>
        </ul>
        <h2>模型解释边界</h2>
        <ul>
          <li>系统是数据观察工具，不是交易建议。</li>
          <li>评分越高，只表示当前历史数据结构更接近模型观察条件。</li>
          <li>量价状态强，不代表未来一定上涨。</li>
          <li>戴维斯双击倾向只表示估值、财务成长与趋势出现一定共振，不代表确定性机会。</li>
          <li>风险健康较低时，应优先查看风险标签。</li>
          <li>数据不完整时，系统会降低观察版本或明确提示数据状态。</li>
        </ul>
        <p>页面展示观察维度和当前依据，不展示完整算法公式、全部权重和所有精确阈值。</p>
        """,
    )


def _legal_page(title: str, body: str) -> HTMLResponse:
    html = f"""<!doctype html>
<html lang="zh-CN">
  <head>
    <meta charset="utf-8" />
    <meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover" />
    <title>{title}｜AshareScore</title>
    <link rel="stylesheet" href="/static/styles.css" />
  </head>
  <body>
    <main class="legal-page">
      <a href="/app" class="legal-back">返回 AshareScore</a>
      <section class="panel legal-panel">
        <h1>{title}</h1>
        <p>{body}</p>
        <p>本平台仅提供数据展示、指标计算、评分模型和数值参考服务，不构成任何证券投资建议。</p>
        <p>市场有风险，投资需谨慎。</p>
      </section>
    </main>
  </body>
</html>"""
    return HTMLResponse(html)
