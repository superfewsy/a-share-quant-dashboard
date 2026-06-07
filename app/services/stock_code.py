from __future__ import annotations


def normalize_a_share_code(value: str) -> str:
    code = value.strip().upper()
    if "." in code:
        symbol, exchange = code.split(".", 1)
        if exchange in {"SH", "SSE"}:
            return f"{symbol.zfill(6)}.SH"
        if exchange in {"SZ", "SZSE"}:
            return f"{symbol.zfill(6)}.SZ"
        if exchange in {"BJ", "BSE"}:
            return f"{symbol.zfill(6)}.BJ"
        return code

    digits = "".join(char for char in code if char.isdigit())
    if not digits:
        return code

    symbol = digits.zfill(6)
    if symbol.startswith(("60", "68")):
        return f"{symbol}.SH"
    if symbol.startswith(("00", "30")):
        return f"{symbol}.SZ"
    if symbol.startswith(("43", "83", "87", "92")):
        return f"{symbol}.BJ"
    return symbol
