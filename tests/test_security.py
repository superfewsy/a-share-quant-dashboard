from __future__ import annotations

from app.core.security import (
    create_access_token,
    decode_access_token,
    hash_password,
    hash_recharge_code,
    normalize_recharge_code,
    verify_password,
)


def test_password_hash_and_verify() -> None:
    hashed = hash_password("strong-password-123")

    assert hashed != "strong-password-123"
    assert verify_password("strong-password-123", hashed)
    assert not verify_password("wrong-password", hashed)


def test_access_token_round_trip() -> None:
    token = create_access_token("123")
    payload = decode_access_token(token)

    assert payload["sub"] == "123"


def test_recharge_code_normalization_and_hash() -> None:
    assert normalize_recharge_code("abcd-1234 ef") == "ABCD1234EF"
    assert hash_recharge_code("abcd-1234") == hash_recharge_code("ABCD1234")


def test_auth_dependency_messages_are_localized() -> None:
    from pathlib import Path

    source = (Path(__file__).resolve().parents[1] / "app" / "api" / "deps.py").read_text(encoding="utf-8")

    assert "请先登录或注册后使用该功能。" in source
    assert "完整功能会员解锁" in source
    assert "Not authenticated" not in source
    assert "Invalid token" not in source
    assert "Subscription required" not in source
