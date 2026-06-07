from __future__ import annotations

from datetime import date

import pandas as pd

from app.models.financial_metric import StockFinancialMetric
from app.repositories.financial_metrics import (
    FINANCIAL_METRIC_COLUMNS,
    get_latest_financial_metrics,
    normalize_financial_metrics_frame,
    upsert_financial_metrics,
)
from app.services import financial_metrics_sync
from app.services.tushare_client import FINA_INDICATOR_FIELDS


def financial_frame() -> pd.DataFrame:
    periods = list(pd.date_range(end="2026-03-31", periods=14, freq="QE").date)
    return pd.DataFrame(
        {
            "ts_code": ["002409.SZ"] * len(periods),
            "ann_date": [value.strftime("%Y%m%d") for value in periods],
            "end_date": [value.strftime("%Y%m%d") for value in periods],
            "eps": [1.2] * len(periods),
            "roe": [10.0] * len(periods),
            "roe_waa": [11.0] * len(periods),
            "grossprofit_margin": [30.0] * len(periods),
            "netprofit_margin": [12.0] * len(periods),
            "debt_to_assets": [40.0] * len(periods),
            "or_yoy": [15.0] * len(periods),
            "tr_yoy": [14.0] * len(periods),
            "netprofit_yoy": [18.0] * len(periods),
            "dt_netprofit_yoy": [16.0] * len(periods),
            "basic_eps_yoy": [12.0] * len(periods),
        }
    )


def test_fina_indicator_fields_normalize_for_storage() -> None:
    normalized = normalize_financial_metrics_frame(financial_frame())

    assert list(normalized.columns) == FINANCIAL_METRIC_COLUMNS
    assert len(normalized) == 12
    assert normalized.iloc[0]["end_date"] == date(2026, 3, 31)
    assert normalized.iloc[0]["revenue_yoy"] == 15.0
    assert normalized.iloc[0]["eps_yoy"] == 12.0


def test_financial_metrics_upsert_accepts_nullable_fields() -> None:
    frame = financial_frame().head(1)
    frame["netprofit_margin"] = None

    class Db:
        def __init__(self) -> None:
            self.statements = []

        def execute(self, statement):
            self.statements.append(statement)

    db = Db()
    rows = upsert_financial_metrics(db, frame)

    assert rows == 1
    assert len(db.statements) == 1


def test_get_latest_financial_metrics_returns_latest_record() -> None:
    metric = StockFinancialMetric(
        ts_code="002409.SZ",
        ann_date=date(2026, 4, 20),
        end_date=date(2026, 3, 31),
        eps=1.2,
        roe=10,
        roe_waa=11,
        revenue_yoy=15,
        netprofit_yoy=18,
    )

    class Db:
        def scalar(self, statement):
            return metric

    result = get_latest_financial_metrics(Db(), "002409.SZ")

    assert result["end_date"] == date(2026, 3, 31)
    assert result["roe_waa"] == 11.0
    assert result["revenue_yoy"] == 15.0


def test_single_stock_financial_sync_writes_recent_periods(monkeypatch) -> None:
    class Client:
        def fetch_fina_indicator(self, ts_code: str, start_date: str, end_date: str) -> pd.DataFrame:
            assert ts_code == "002409.SZ"
            return financial_frame()

    class Db:
        def __init__(self) -> None:
            self.commits = 0
            self.rollbacks = 0

        def commit(self) -> None:
            self.commits += 1

        def rollback(self) -> None:
            self.rollbacks += 1

    written = {}
    monkeypatch.setattr(financial_metrics_sync, "TushareClient", Client)
    monkeypatch.setattr(
        financial_metrics_sync,
        "upsert_financial_metrics",
        lambda db, frame: written.setdefault("rows", len(frame)),
    )
    monkeypatch.setattr(financial_metrics_sync, "prune_financial_metrics", lambda db, codes, keep=12: None)

    db = Db()
    result = financial_metrics_sync.sync_single_stock_financial_metrics_in_session(db, "002409.SZ")

    assert result["synced"] is True
    assert result["rows"] == 12
    assert result["latest_end_date"] == "2026-03-31"
    assert db.commits == 1
    assert db.rollbacks == 0
    assert all(
        field in FINA_INDICATOR_FIELDS.split(",")
        for field in ("eps", "roe", "roe_waa", "or_yoy", "tr_yoy", "netprofit_yoy", "basic_eps_yoy")
    )
