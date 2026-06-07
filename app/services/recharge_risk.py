from __future__ import annotations

from datetime import datetime, timedelta, timezone

from fastapi import HTTPException, status

from app.core.config import settings


_memory_failures: dict[str, tuple[int, datetime]] = {}
_memory_locks: dict[str, datetime] = {}


class RechargeRiskGuard:
    def __init__(self) -> None:
        self._redis = None

    @property
    def redis(self):
        if self._redis is not None:
            return self._redis
        try:
            from redis import Redis

            client = Redis.from_url(settings.redis_url, decode_responses=True, socket_timeout=2)
            client.ping()
            self._redis = client
        except Exception:
            self._redis = False
        return self._redis

    def assert_allowed(self, user_id: int, ip: str) -> None:
        locked_until = self._locked_until(user_id, ip)
        if locked_until is None:
            return
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail=f"兑换尝试次数过多，已锁定至 {locked_until.astimezone(timezone.utc).isoformat()}",
        )

    def record_failure(self, user_id: int, ip: str) -> None:
        ttl_seconds = settings.redeem_lock_hours * 3600
        keys = [self._failure_key("user", str(user_id)), self._failure_key("ip", ip)]
        redis = self.redis
        if redis:
            try:
                for key in keys:
                    count = redis.incr(key)
                    redis.expire(key, ttl_seconds)
                    if count >= settings.redeem_max_failures:
                        lock_key = key.replace("fail", "lock", 1)
                        redis.setex(lock_key, ttl_seconds, self._lock_until().isoformat())
                return
            except Exception:
                self._redis = False

        now = datetime.now(timezone.utc)
        for key in keys:
            count, expires_at = _memory_failures.get(key, (0, now + timedelta(seconds=ttl_seconds)))
            if expires_at <= now:
                count = 0
                expires_at = now + timedelta(seconds=ttl_seconds)
            count += 1
            _memory_failures[key] = (count, expires_at)
            if count >= settings.redeem_max_failures:
                _memory_locks[key.replace("fail", "lock", 1)] = self._lock_until()

    def clear_failures(self, user_id: int, ip: str) -> None:
        keys = [self._failure_key("user", str(user_id)), self._failure_key("ip", ip)]
        redis = self.redis
        if redis:
            try:
                redis.delete(*keys)
                return
            except Exception:
                self._redis = False
        for key in keys:
            _memory_failures.pop(key, None)

    def _locked_until(self, user_id: int, ip: str) -> datetime | None:
        keys = [self._lock_key("user", str(user_id)), self._lock_key("ip", ip)]
        redis = self.redis
        if redis:
            try:
                values = [redis.get(key) for key in keys]
                dates = [datetime.fromisoformat(value) for value in values if value]
                return max(dates) if dates else None
            except Exception:
                self._redis = False

        now = datetime.now(timezone.utc)
        dates = []
        for key in keys:
            value = _memory_locks.get(key)
            if value and value > now:
                dates.append(value)
            elif value:
                _memory_locks.pop(key, None)
        return max(dates) if dates else None

    def _lock_until(self) -> datetime:
        return datetime.now(timezone.utc) + timedelta(hours=settings.redeem_lock_hours)

    def _failure_key(self, kind: str, value: str) -> str:
        return f"recharge:fail:{kind}:{value}"

    def _lock_key(self, kind: str, value: str) -> str:
        return f"recharge:lock:{kind}:{value}"


recharge_risk_guard = RechargeRiskGuard()
