from __future__ import annotations

from datetime import datetime, timezone
from types import SimpleNamespace

import pytest
from fastapi import HTTPException

from app.schemas.recharge import RechargeCodeCreateRequest
from app.services.recharge_risk import RechargeRiskGuard
from app.services.recharge_service import create_recharge_codes, redeem_recharge_code


class FakeCreateDb:
    def __init__(self) -> None:
        self.added = []
        self.commits = 0

    def add(self, item) -> None:
        self.added.append(item)

    def flush(self) -> None:
        return None

    def commit(self) -> None:
        self.commits += 1


def test_admin_can_create_three_day_trial_code() -> None:
    payload = RechargeCodeCreateRequest(duration_days=3, count=1)
    db = FakeCreateDb()

    codes = create_recharge_codes(db, duration_days=payload.duration_days, count=payload.count)

    assert len(codes) == 1
    assert db.commits == 1
    assert db.added[0].code_type == "days"
    assert db.added[0].code_value == 3
    assert db.added[0].duration_months == 0


class FakeRedeemDb:
    def __init__(self, recharge_code) -> None:
        self.recharge_code = recharge_code
        self.added = []
        self.commits = 0

    def scalar(self, statement):
        return self.recharge_code

    def add(self, item) -> None:
        self.added.append(item)

    def commit(self) -> None:
        self.commits += 1

    def refresh(self, item) -> None:
        return None


def test_three_day_trial_code_redeems_for_three_days() -> None:
    now = datetime.now(timezone.utc)
    recharge_code = SimpleNamespace(
        id=1,
        code_type="days",
        code_value=3,
        duration_months=0,
        status="available",
        expires_at=None,
        redeemed_by_user_id=None,
        redeemed_at=None,
    )
    user = SimpleNamespace(id=10, subscription_expires_at=None)
    db = FakeRedeemDb(recharge_code)

    expires_at, months, days = redeem_recharge_code(db, user, "TEST-CODE", risk_acknowledged=True)

    assert months == 0
    assert days == 3
    assert 2.9 <= (expires_at - now).total_seconds() / 86400 <= 3.1
    assert recharge_code.status == "redeemed"
    assert recharge_code.redeemed_by_user_id == user.id
    assert db.commits == 1


def test_redeem_reused_or_invalid_code_returns_clear_message() -> None:
    used_code = SimpleNamespace(status="redeemed", expires_at=None)

    with pytest.raises(HTTPException) as reused:
        redeem_recharge_code(FakeRedeemDb(used_code), SimpleNamespace(id=1), "USED", risk_acknowledged=True)
    assert reused.value.status_code == 409
    assert reused.value.detail == "充值码已使用或不可用"

    with pytest.raises(HTTPException) as missing:
        redeem_recharge_code(FakeRedeemDb(None), SimpleNamespace(id=1), "MISSING", risk_acknowledged=True)
    assert missing.value.status_code == 404
    assert missing.value.detail == "充值码不存在"


def test_recharge_risk_guard_falls_back_when_redis_breaks() -> None:
    class BrokenRedis:
        def incr(self, key):
            raise RuntimeError("redis down")

    guard = RechargeRiskGuard()
    guard._redis = BrokenRedis()

    guard.record_failure(123, "127.0.0.1")

    assert guard._redis is False
