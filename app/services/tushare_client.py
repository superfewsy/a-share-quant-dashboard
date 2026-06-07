from __future__ import annotations

import pandas as pd
from tenacity import retry, stop_after_attempt, wait_exponential

from app.core.config import settings


STOCK_BASIC_FIELDS = ",".join(
    [
        "ts_code",
        "symbol",
        "name",
        "area",
        "industry",
        "fullname",
        "enname",
        "cnspell",
        "market",
        "exchange",
        "curr_type",
        "list_status",
        "list_date",
        "delist_date",
        "is_hs",
    ]
)

DAILY_FIELDS = ",".join(
    [
        "ts_code",
        "trade_date",
        "open",
        "high",
        "low",
        "close",
        "pre_close",
        "change",
        "pct_chg",
        "vol",
        "amount",
    ]
)

DAILY_BASIC_FIELDS = ",".join(
    [
        "ts_code",
        "trade_date",
        "turnover_rate",
        "volume_ratio",
        "pe",
        "pe_ttm",
        "pb",
        "ps",
        "ps_ttm",
        "total_mv",
        "circ_mv",
    ]
)
ADJ_FACTOR_FIELDS = "ts_code,trade_date,adj_factor"
FINA_INDICATOR_FIELDS = ",".join(
    [
        "ts_code",
        "ann_date",
        "end_date",
        "eps",
        "roe",
        "roe_waa",
        "grossprofit_margin",
        "netprofit_margin",
        "debt_to_assets",
        "or_yoy",
        "tr_yoy",
        "netprofit_yoy",
        "dt_netprofit_yoy",
        "basic_eps_yoy",
    ]
)


class TushareTokenMissingError(RuntimeError):
    pass


class TushareClient:
    def __init__(self, token: str | None = None) -> None:
        self.token = token or settings.tushare_token
        if not self.token:
            raise TushareTokenMissingError("TUSHARE_TOKEN is required.")

        import tushare as ts

        ts.set_token(self.token)
        self.pro = ts.pro_api(self.token)

    @retry(stop=stop_after_attempt(3), wait=wait_exponential(multiplier=1, min=1, max=8))
    def fetch_stock_basic(self, list_status: str = "L") -> pd.DataFrame:
        frame = self.pro.stock_basic(
            exchange="",
            list_status=list_status,
            fields=STOCK_BASIC_FIELDS,
        )
        if frame is None:
            return pd.DataFrame()
        return frame

    @retry(stop=stop_after_attempt(3), wait=wait_exponential(multiplier=1, min=1, max=8))
    def fetch_daily(self, ts_code: str, start_date: str, end_date: str) -> pd.DataFrame:
        frame = self.pro.daily(
            ts_code=ts_code,
            start_date=start_date,
            end_date=end_date,
            fields=DAILY_FIELDS,
        )
        if frame is None:
            return pd.DataFrame()
        return frame

    @retry(stop=stop_after_attempt(3), wait=wait_exponential(multiplier=1, min=1, max=8))
    def fetch_daily_by_trade_date(self, trade_date: str) -> pd.DataFrame:
        frame = self.pro.daily(trade_date=trade_date, fields=DAILY_FIELDS)
        if frame is None:
            return pd.DataFrame()
        return frame

    @retry(stop=stop_after_attempt(3), wait=wait_exponential(multiplier=1, min=1, max=8))
    def fetch_daily_basic(self, ts_code: str, start_date: str, end_date: str) -> pd.DataFrame:
        frame = self.pro.daily_basic(
            ts_code=ts_code,
            start_date=start_date,
            end_date=end_date,
            fields=DAILY_BASIC_FIELDS,
        )
        if frame is None:
            return pd.DataFrame()
        return frame

    @retry(stop=stop_after_attempt(3), wait=wait_exponential(multiplier=1, min=1, max=8))
    def fetch_daily_basic_by_trade_date(self, trade_date: str) -> pd.DataFrame:
        frame = self.pro.daily_basic(trade_date=trade_date, fields=DAILY_BASIC_FIELDS)
        if frame is None:
            return pd.DataFrame()
        return frame

    @retry(stop=stop_after_attempt(3), wait=wait_exponential(multiplier=1, min=1, max=8))
    def fetch_adj_factor(self, ts_code: str, start_date: str, end_date: str) -> pd.DataFrame:
        frame = self.pro.adj_factor(
            ts_code=ts_code,
            start_date=start_date,
            end_date=end_date,
            fields=ADJ_FACTOR_FIELDS,
        )
        if frame is None:
            return pd.DataFrame()
        return frame

    @retry(stop=stop_after_attempt(3), wait=wait_exponential(multiplier=1, min=1, max=8))
    def fetch_adj_factor_by_trade_date(self, trade_date: str) -> pd.DataFrame:
        frame = self.pro.adj_factor(trade_date=trade_date, fields=ADJ_FACTOR_FIELDS)
        if frame is None:
            return pd.DataFrame()
        return frame

    @retry(stop=stop_after_attempt(3), wait=wait_exponential(multiplier=1, min=1, max=8))
    def fetch_fina_indicator(self, ts_code: str, start_date: str, end_date: str) -> pd.DataFrame:
        frame = self.pro.fina_indicator(
            ts_code=ts_code,
            start_date=start_date,
            end_date=end_date,
            fields=FINA_INDICATOR_FIELDS,
        )
        if frame is None:
            return pd.DataFrame()
        return frame
