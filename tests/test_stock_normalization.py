from __future__ import annotations

import pandas as pd

from app.repositories.stocks import _normalize


def test_normalize_stock_basic_dates_and_codes() -> None:
    frame = pd.DataFrame(
        [
            {
                "ts_code": "000001.SZ",
                "symbol": "000001",
                "name": "平安银行",
                "list_date": "19910403",
                "delist_date": "",
            }
        ]
    )

    normalized = _normalize(frame)

    assert normalized.iloc[0]["ts_code"] == "000001.SZ"
    assert normalized.iloc[0]["symbol"] == "000001"
    assert normalized.iloc[0]["list_date"].isoformat() == "1991-04-03"
    assert normalized.iloc[0]["delist_date"] is None

