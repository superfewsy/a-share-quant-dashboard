from __future__ import annotations

from app.services.stock_code import normalize_a_share_code


def test_normalize_a_share_code_by_prefix() -> None:
    assert normalize_a_share_code("600519") == "600519.SH"
    assert normalize_a_share_code("688981") == "688981.SH"
    assert normalize_a_share_code("000001") == "000001.SZ"
    assert normalize_a_share_code("300750") == "300750.SZ"
    assert normalize_a_share_code("430047") == "430047.BJ"


def test_normalize_a_share_code_keeps_known_suffixes() -> None:
    assert normalize_a_share_code("600519.sh") == "600519.SH"
    assert normalize_a_share_code("000001.SZSE") == "000001.SZ"

