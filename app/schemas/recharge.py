from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, Field, model_validator


class RechargeRedeemRequest(BaseModel):
    code: str = Field(min_length=8, max_length=64)
    risk_acknowledged: bool = False


class RechargeRedeemResponse(BaseModel):
    duration_months: int = 0
    duration_days: int = 0
    subscription_expires_at: datetime
    message: str = "兑换成功"


class RechargeCodeCreateRequest(BaseModel):
    duration_months: int | None = Field(default=None, ge=1, le=24)
    duration_days: int | None = Field(default=None, ge=1, le=730)
    count: int = Field(default=1, ge=1, le=1000)
    batch_no: str | None = Field(default=None, max_length=64)
    note: str | None = Field(default=None, max_length=500)
    expires_at: datetime | None = None

    @model_validator(mode="after")
    def validate_duration(self) -> "RechargeCodeCreateRequest":
        if self.duration_days is None and self.duration_months is None:
            raise ValueError("请选择充值码时长")
        return self


class RechargeCodeCreateResponse(BaseModel):
    duration_months: int = 0
    duration_days: int = 0
    count: int
    codes: list[str]


class RechargeCodeAdminRead(BaseModel):
    id: int
    code_preview: str | None
    code_type: str
    code_value: int | None
    duration_months: int
    status: str
    batch_no: str | None
    note: str | None
    created_by_user_id: int | None
    created_by_username: str | None = None
    redeemed_by_user_id: int | None
    redeemed_by_username: str | None = None
    created_at: datetime
    expires_at: datetime | None
    redeemed_at: datetime | None
