from __future__ import annotations

from datetime import date

from app.core.config import settings


_free_search_counts: dict[str, int] = {}


def consume_free_search(user_id: int) -> tuple[bool, int]:
    limit = max(0, settings.free_daily_search_limit)
    if limit == 0:
        return False, 0

    key = f"{date.today().isoformat()}:{user_id}"
    used = _free_search_counts.get(key, 0)
    if used >= limit:
        return False, 0
    used += 1
    _free_search_counts[key] = used
    return True, max(limit - used, 0)
