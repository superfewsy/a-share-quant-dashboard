from __future__ import annotations

from app.services import usage_limits


def test_free_search_limit_counts_down(monkeypatch) -> None:
    usage_limits._free_search_counts.clear()
    monkeypatch.setattr(usage_limits.settings, "free_daily_search_limit", 2)

    assert usage_limits.consume_free_search(1) == (True, 1)
    assert usage_limits.consume_free_search(1) == (True, 0)
    assert usage_limits.consume_free_search(1) == (False, 0)


def test_free_search_limit_is_per_user(monkeypatch) -> None:
    usage_limits._free_search_counts.clear()
    monkeypatch.setattr(usage_limits.settings, "free_daily_search_limit", 1)

    assert usage_limits.consume_free_search(1) == (True, 0)
    assert usage_limits.consume_free_search(2) == (True, 0)
